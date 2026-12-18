"""Compiled WART3.00 directory and ARMv4T RefPack decoder.

One directory per emitter. The client supplies its file-open and read wrappers,
a "fail" label, and the number of bytes read at [r8, count_offset].
"""
import struct
from .wart3 import CHUNK,require

def reader(emit,call,add,pool,path,fopen,read,filename,hogNames,hogData,*,count_offset,on_seek_error=None):
    """Return descriptor lookup, handle opener, directory and scratch addresses.

    The opener returns an independently seeked handle in r0. Close it in client
    code. Keep the table in the same order used by pack(). On a failed seek
    the optional emitter receives the retry label after the file is closed.
    Fall through on a genuine I/O error or branch there after reacquiring
    the medium. Keep the active descriptor and saved lr in hogState intact.
    """
    require(hogData[:8]==b'WART3.00' and len(hogData)>=24)
    count,table,names,dirs=struct.unpack_from('<4I',hogData,8)
    require(count==len(hogNames) and 24+24*count<=table and table+dirs+names==len(hogData))
    for i,name in enumerate(hogNames):
        key=struct.unpack_from('<I',hogData,24+24*i+16)[0]
        require(key<names and hogData.startswith(name.lower().encode('ascii')+bytes(1),table+dirs+key))
    hogHead=hogData[:24+24*len(hogNames)]
    hogWant=add(hogHead);hogTable=add(bytes(len(hogHead)))
    hogFile=path(filename)
    hogState=add(bytes(40))
    def asset(n):return hogTable+24+24*hogNames.index(n)
    def hogOpen(pointer):
     emit(f' ldr r1, ={hogState}\n '+('mov r0,r0' if pointer=='r0' else f'ldr r0, ={pointer}')+'\n str r0,[r1]\n mov lr,pc\n b openHog')
    emit(' b initHog\nopenHog:\n str lr,[r1,#4]\nretryHog:')
    fopen(hogFile)
    emit(f''' cmn r0,#1
 beq fail
 ldr r2, ={hogState}
 str r0,[r2,#8]
 ldr r1,[r2]
 ldr r1,[r1]''')
    call('SetFilePointer','r0','r1',0,0)
    emit(f''' ldr r2, ={hogState}
 ldr r1,[r2]
 ldr r1,[r1]
 cmp r0,r1
 bne badHog
 ldr r0,[r2,#8]
 ldr lr,[r2,#4]
 bx lr
badHog:
 ldr r0,[r2,#8]''')
    call('CloseHandle','r0')
    if on_seek_error is not None:on_seek_error('retryHog')
    emit(' b fail\ninitHog:')
    fopen(hogFile)
    emit(' cmn r0,#1\n beq fail\n mov r9,r0')
    read('r9',hogTable,len(hogHead))
    call('CloseHandle','r9')
    n=len(hogHead)
    compact=n<=1020 or n%16==0 and n<=4080
    compare=f' cmp r0,#{n}' if compact else f' ldr r2, ={n}\n cmp r0,r2'
    move=f' mov r2,#{n}' if compact else f' ldr r2, ={n}'
    emit(f''' ldr r0,[r8,#{count_offset}]
{compare}
 bne fail
 ldr r0, ={hogWant}
 ldr r1, ={hogTable}
{move}
checkHog:
 sub r2,r2,#4
 ldr r3,[r0,r2]
 ldr r12,[r1,r2]
 cmp r3,r12
 bne fail
 cmp r2,#0
 bne checkHog''')
    pool()
    return asset,hogOpen,hogTable,hogState

def block_plan(data,descriptor,scratch,steps):
    """12 bytes per block: read length, decoded size and progress flag."""
    at,n,size=struct.unpack_from('<III',data,descriptor)
    require(n>0 and at+n<=len(data) and 1<=steps<=(size+CHUNK-1)//CHUNK)
    ends=[]
    pos=at
    while pos<at+n:
        require(pos+4<=at+n)
        length=struct.unpack_from('<I',data,pos)[0]
        require(0<length and length+4<=scratch)
        pos+=4+length
        ends.append(length)
    require(pos==at+n and len(ends)==(size+CHUNK-1)//CHUNK)
    ticks={len(ends)*k//steps for k in range(1,steps+1)}
    plan=b''.join(struct.pack('<III',length+4,min(CHUNK,size-i*CHUNK),int(i+1 in ticks))
                  for i,length in enumerate(ends))
    return size,plan

def decoder(failure):
    """Emit the bounded block routine. Arguments r0/r1 input begin/end,
    r2/r3 output begin/end. Clobbers r0, r2, r4-r7 and r12. Entry unpack.
    """
    return ''' @ r0..r3 input, input limit, output, output limit. r4 start of dictionary.
 @ r5 literal count, r6 match length, r7 distance. Refuse truncated input.
unpack:
 mov r4,r2
commandH:
 cmp r0,r1
 bge stageError
 ldrb r12,[r0]
 add r0,r0,#1
 cmp r12,#224
 bge literalH
 and r5,r12,#192
 cmp r5,#192
 addge r5,r0,#4
 addlt r5,r0,#2
 cmp r5,r1
 bgt stageError
 cmp r12,#192
 bge longH
 cmp r12,#128
 bge mediumH
 and r5,r12,#3
 and r6,r12,#28
 mov r6,r6,lsr #2
 add r6,r6,#3
 and r7,r12,#96
 ldrb r12,[r0]
 add r7,r12,r7,lsl #3
 add r0,r0,#1
 b copyH
mediumH:
 and r6,r12,#63
 add r6,r6,#4
 ldrb r5,[r0]
 and r7,r5,#63
 mov r5,r5,lsr #6
 ldrb r12,[r0,#1]
 add r7,r12,r7,lsl #8
 add r0,r0,#2
 b copyH
longH:
 and r5,r12,#3
 and r6,r12,#12
 and r7,r12,#16
 ldrb r12,[r0]
 add r7,r12,r7,lsl #4
 ldrb r12,[r0,#1]
 add r7,r12,r7,lsl #8
 ldrb r12,[r0,#2]
 add r6,r12,r6,lsl #6
 add r6,r6,#5
 add r0,r0,#3
 b copyH
literalH:
 cmp r12,#252
 andge r5,r12,#3
 movge r6,#0
 sublt r5,r12,#223
 movlt r5,r5,lsl #2
 movlt r6,#1
copyH:
 add r12,r0,r5
 cmp r12,r1
 bgt stageError
 add r12,r2,r5
 cmp r12,r3
 bgt stageError
 cmp r5,#0
 beq afterLitH
litLoopH:
 ldrb r12,[r0],#1
 strb r12,[r2],#1
 subs r5,r5,#1
 bne litLoopH
afterLitH:
 cmp r6,#1
 beq commandH
 blt doneH
 add r12,r2,r6
 cmp r12,r3
 bgt stageError
 sub r7,r2,r7
 sub r7,r7,#1
 cmp r7,r4
 blt stageError
 @ Eight sequential pairs preserve overlapping RefPack matches, even distance 1.
 cmp r6,#8
 blt matchLoopH
matchBulkH:
 .rept 8
 ldrb r12,[r7],#1
 strb r12,[r2],#1
 .endr
 sub r6,r6,#8
 cmp r6,#8
 bge matchBulkH
 cmp r6,#0
 beq commandH
matchLoopH:
 ldrb r12,[r7],#1
 strb r12,[r2],#1
 subs r6,r6,#1
 bne matchLoopH
 b commandH
doneH:
 cmp r0,r1
 bne stageError
 cmp r2,r3
 bne stageError
 bx lr
'''.replace('stageError',failure)
