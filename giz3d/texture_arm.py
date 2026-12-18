"""ARMv4T code generation for mutable coverage maps and shared RGB565 pages."""
def coverage_read(address,index,scratch,value):
 return f''' mov {scratch},{index},lsr #1
 ldrb {value},[{address},{scratch}]
 and {scratch},{index},#1
 cmp {scratch},#0
 movne {value},{value},lsr #4
 andeq {value},{value},#15'''
def coverage_write(address,index,scratch,old,new):
 return f''' mov {scratch},{index},lsr #1
 ldrb {old},[{address},{scratch}]
 and {scratch},{index},#1
 cmp {scratch},#0
 andne {old},{old},#15
 andeq {old},{old},#240
 addne {old},{old},{new},lsl #4
 addeq {old},{old},{new}
 mov {scratch},{index},lsr #1
 strb {old},[{address},{scratch}]'''
def bind_shared(emit,base,offset,reg='r1'):
 # A zero map entry refers to the immutable common texture.
 emit(f''' sub r2,{reg},#{base}
 add r3,r8,#{offset}
 add r3,r3,r2,lsl #2
 ldr {reg},[r3]
 cmp {reg},#0
 moveq {reg},#{base}''')

def claim(emit,base,count,warm,offset,cursor,bind,define):
 """r1 logical texture in, physical out. Before reset clear all mappings and set cursor=base.
 A new page outside the warm pool jumps to define. Last writer inherits the initial texture."""
 assert 0<=warm<count and count>0
 emit(f''' sub r2,r1,#{base}
 add r3,r8,#{offset}
 add r3,r3,r2,lsl #2
 ldr r1,[r3]
 cmp r1,#0
 bne {bind}
 ldr r1,[r8,#{cursor}]
 add r1,r1,#1
 cmp r1,#{base+count-1}
 movgt r1,#{base}
 str r1,[r3]
 str r1,[r8,#{cursor}]
 ldr r2, ={base+warm}
 cmp r1,r2
 bgt {define}''')

# Pack a rectangle from a single RGB565 image for glTexSubImage2D on ARMv4T.
# Inputs r0 source at row start, r1 scratch, r3/r12 local x bounds, r11 height.
# Stack 32 bytes. Result x/width at sp+24/+28 across the following texture bind.
def pack_tile(emit,pitch=1024,label='dirty'):
 assert pitch%16==0
 emit(f''' mov r3,r3,lsr #3
 mov r3,r3,lsl #3
 add r12,r12,#7
 mov r12,r12,lsr #3
 mov r12,r12,lsl #3
 sub r12,r12,r3
 str r3,[sp,#24]
 str r12,[sp,#28]
 add r0,r0,r3,lsl #1
 stmia sp,{{r4-r7}}
 mov r2,r11
 mov lr,#{pitch}
 sub lr,lr,r12,lsl #1
{label}Row:
 mov r3,r12
{label}Block:
 ldmia r0!,{{r4-r7}}
 stmia r1!,{{r4-r7}}
 subs r3,r3,#8
 bne {label}Block
 add r0,r0,lr
 subs r2,r2,#1
 bne {label}Row
 ldmia sp,{{r4-r7}}''')


def tiled_upload(emit,call,*,descriptors,first,side,width,source,scratch,bank,
                 disabled,reset,dirty_x,dirty_y,flags,scratch_ptr,backup):
 """ARMv4T patch transfer from a square RGB565 source to padded tiles.

 Each descriptor is seven 32-bit words from texture_pages.tiled_quads.
 Byte offsets in r8 select flags and dirty ranges (upper bounds excluded).
 Source and scratch are offsets in the bank. Emit once per program.
 """
 if (width<side or width & (width-1) or side<16 or side>256 or side & (side-1)):
  raise ValueError('incompatible RGB565 row width or tile size')
 emit(f''' str r11,[r8,#{backup}]
 ldr r0,[r8,#{disabled}]
 cmp r0,#0
 bne uploadDone
 ldr r2,[r8,#{reset}]
 cmp r2,#0
 bne initTiles17
 ldr r0,[r8,#{dirty_y}]
 ldr r1,[r8,#{dirty_y+4}]
 cmp r0,r1
 bge uploadDone
initTiles17:
 ldr r9, ={descriptors}
tileLoop:
 ldr r1,[r9]
 cmp r1,#0
 beq cleanTiles
 ldr r2,[r8,#{dirty_y+4}]
 ldr r0,[r8,#{dirty_x}]
 ldr r1,[r9,#16]
 cmp r0,r1
 bge outsideTile17
 ldr r0,[r8,#{dirty_x+4}]
 ldr r1,[r9,#12]
 cmp r0,r1
 ble outsideTile17
 ldr r0,[r8,#{dirty_y}]
 ldr r1,[r9,#24]
 cmp r0,r1
 bge outsideTile17
 ldr r1,[r9,#20]
 cmp r2,r1
 ble outsideTile17
 ldr r1,[r9]
 sub r1,r1,#{first}
 add r3,r8,#{flags}
 mov lr,#1
 strb lr,[r3,r1]
 ldr r3,[r8,#{reset}]
 cmp r3,#0
 bne initialTile17
 ldr r3,[r9,#8]
 sub r10,r0,r3
 cmp r10,#0
 movlt r10,#0
 sub r11,r2,r3
 cmp r11,#{side}
 movgt r11,#{side}
 sub r11,r11,r10
 b tileCopy
outsideTile17:
 ldr r3,[r8,#{reset}]
 cmp r3,#0
 beq skipTile
initialTile17:
 mov r10,#0
 mov r11,#{side}
tileCopy:
 ldr r0,[r8,#{bank}]
 ldr r1, ={scratch}
 add r1,r0,r1
 str r1,[r8,#{scratch_ptr}]
 ldr r2, ={source}
 add r0,r0,r2
 ldr r2,[r9,#4]
 ldr r3,[r9,#8]
 add r0,r0,r2,lsl #1
 add r3,r3,r10
 add r0,r0,r3,lsl #{width.bit_length()}
 ldr r2,[r8,#{reset}]
 cmp r2,#0
 beq partial9
 mov r2,r11
 stmia sp,{{r4-r7,r9-r11}}
tileLine:''')
 for _ in range(side//16):emit(' ldmia r0!,{r3-r7,r9-r11}\n stmia r1!,{r3-r7,r9-r11}')
 emit(f''' add r0,r0,#{2*(width-side)}
 subs r2,r2,#1
 bne tileLine
 ldmia sp,{{r4-r7,r9-r11}}
 b packed9
partial9:
 ldr r2,[r9,#4]
 ldr r3,[r8,#{dirty_x}]
 subs r3,r3,r2
 movlt r3,#0
 ldr r12,[r8,#{dirty_x+4}]
 sub r12,r12,r2
 cmp r12,#{side}
 movgt r12,#{side}''')
 pack_tile(emit,width*2)
 emit('packed9:\n ldr r1,[r9]')
 call('glBindTexture',3553,'r1')
 emit(f' ldr r0,[r8,#{reset}]\n cmp r0,#0\n beq updateTile')
 for par in (10241,10240):call('glTexParameterx',3553,par,9729)
 emit(f' ldr r10,[r8,#{scratch_ptr}]')
 call('glTexImage2D',3553,0,6407,side,side,0,6407,33635,'r10')
 emit(f' b skipTile\nupdateTile:\n ldr r0,[r8,#{scratch_ptr}]\n str r0,[sp,#16]\n ldr r2,[sp,#24]\n ldr r12,[sp,#28]')
 call('glTexSubImage2D',3553,0,'r2','r10','r12','r11',6407,33635)
 emit(f'''skipTile:
 add r9,r9,#28
 b tileLoop
cleanTiles:
 mov r0,#{width}
 str r0,[r8,#{dirty_y}]
 str r0,[r8,#{dirty_x}]
 mov r0,#0
 str r0,[r8,#{dirty_y+4}]
 str r0,[r8,#{dirty_x+4}]
uploadDone:
 ldr r11,[r8,#{backup}]''')


def coverage_upload(emit,call,*,pages,descriptors,pattern_id,period,phase,width,height,
                    pattern,template,coverage,scratch,bank,disabled,reset,dirty_x,dirty_y,
                    owners,cursor,scratch_ptr,backup):
 """Transfer the dirty rectangle of a packed four-bit layer to private pages.

 The LUT contains period x period RGB565 tiles ordered by coverage value.
 The original pattern gets an immutable slot. Each page descriptor is
 [logical id, X origin, Y origin] in 32-bit words. End with a zero id.
 Byte offsets are relative to r8 or the data bank. Emit once per program.
 """
 if (not 0<=phase<period<=pages.side<=256 or period&(period-1) or
     pages.side&(pages.side-1) or width<pages.side or width&(width-1) or height<pages.side
     or pages.ready!=1 or pages.first<=pattern_id<pages.first+pages.count):
  raise ValueError('invalid pattern, page dimensions or ownership')
 row_shift=width.bit_length()-1
 mask_shift=period.bit_length()-1
 emit(f''' ldr r0,[r8,#{disabled}]
 cmp r0,#0
 bne fieldUploaded
 ldr r0,[r8,#{reset}]
 cmp r0,#0
 bne fieldNew
 ldr r0,[r8,#{dirty_x+4}]
 cmp r0,#0
 beq fieldUploaded
fieldNew:
 ldr r0,[r8,#{reset}]
 cmp r0,#0
 @ The first writer receives a prefilled slot.
 ldrne r2, ={pages.first-1}
 strne r2,[r8,#{cursor}]
 str r11,[r8,#{backup}]
 ldr r9, ={descriptors}
fieldPage:
 ldr r1,[r9]
 cmp r1,#0
 beq fieldClean
 ldr r0,[r8,#{reset}]
 cmp r0,#0
 beq fieldPatch
''')
 pages.clear(emit,owners,'fieldSkip')
 assert pages.ready==1
 # Upload the untouched pattern only on reset. It is never modified.
 call('glBindTexture',3553,pattern_id)
 for par in (10241,10240):call('glTexParameterx',3553,par,9729)
 emit(f''' ldr r10,[r8,#{bank}]
 ldr r0, ={pattern}
 add r10,r10,r0''')
 call('glTexImage2D',3553,0,6407,period,period,0,6407,33635,'r10')
 emit(' ldr r1,[r9]')
 emit('''fieldDefine:''')
 call('glBindTexture',3553,'r1')
 for par in (10241,10240):call('glTexParameterx',3553,par,9729)
 emit(f''' ldr r10,[r8,#{bank}]
 ldr r0, ={template}
 add r10,r10,r0''')
 call('glTexImage2D',3553,0,6407,pages.side,pages.side,0,6407,33635,'r10')
 emit(f''' ldr r0,[r8,#{reset}]
 cmp r0,#0
 bne fieldSkip
 b fieldBound
fieldPatch:''')
 for a,b,off,slot in [(2,3,dirty_x,4),(10,11,dirty_y,8)]:
  emit(f''' ldr r0,[r9,#{slot}]
 ldr r{a},[r8,#{off}]
 ldr r{b},[r8,#{off+4}]
 sub r{a},r{a},r0
 sub r{b},r{b},r0
 cmp r{a},#0
 movlt r{a},#0
 cmp r{b},#{pages.side}
 movgt r{b},#{pages.side}
 cmp r{a},r{b}
 bge fieldSkip''')
 emit(f''' mov r2,r2,lsr #1
 mov r2,r2,lsl #1
 add r3,r3,#1
 mov r3,r3,lsr #1
 mov r3,r3,lsl #1
 sub r3,r3,r2
 sub r11,r11,r10
 str r2,[sp,#24]
 str r3,[sp,#28]
 stmia sp,{{r4-r7,r9,r11}}
 ldr r0,[r9,#4]
 ldr r1,[r9,#8]
 add r0,r0,r2
 add r1,r1,r10
 add r0,r0,r1,lsl #{row_shift}
 ldr r4,[r8,#{bank}]
 ldr r5, ={coverage}
 add r5,r5,r4
 ldr r6, ={pattern}
 add r6,r6,r4
 ldr r7, ={scratch}
 add r7,r7,r4
 str r7,[r8,#{scratch_ptr}]
fieldRow:
 mov r12,r3
 mov r4,r0,lsr #{row_shift}
 add r4,r4,#{phase}
 and r4,r4,#{period-1}
 add r4,r6,r4,lsl #{mask_shift+1}
fieldPixel:
{coverage_read('r5','r0','r1','r2')}
 add r1,r0,#{phase}
 and r1,r1,#{period-1}
 add r1,r4,r1,lsl #1
 add r1,r1,r2,lsl #{2*mask_shift+1}
 ldrh r1,[r1]
 strh r1,[r7],#2
 add r0,r0,#1
 subs r12,r12,#1
 bne fieldPixel
 add r0,r0,#{width}
 sub r0,r0,r3
 subs r11,r11,#1
 bne fieldRow
 ldmia sp,{{r4-r7,r9,r11}}
 str r10,[sp,#20]
 ldr r1,[r9]''')
 pages.acquire(emit,owners,cursor,'fieldBind','fieldDefine')
 emit('fieldBind:')
 call('glBindTexture',3553,'r1')
 emit(f'fieldBound:\n ldr r10,[sp,#20]\n ldr r0,[r8,#{scratch_ptr}]\n str r0,[sp,#16]\n ldr r2,[sp,#24]\n ldr r12,[sp,#28]')
 call('glTexSubImage2D',3553,0,'r2','r10','r12','r11',6407,33635)
 emit(f'''fieldSkip:
 add r9,r9,#12
 b fieldPage
fieldClean:
 mov r0,#0
 str r0,[r8,#{reset}]
 str r0,[r8,#{dirty_x+4}]
 str r0,[r8,#{dirty_y+4}]
 mov r0,#{width}
 str r0,[r8,#{dirty_x}]
 mov r0,#{height}
 str r0,[r8,#{dirty_y}]
 ldr r11,[r8,#{backup}]
fieldUploaded:''')
