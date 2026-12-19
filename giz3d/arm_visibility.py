"""ARMv4T generator. Input r0 cache key, r2 axes (0 full, 1 overhead), r8 state,
r10 buffer base, [r8+state+8] plan offset. Output r9 commands and second stream.
Supply a camera snippet returning signed X,Z in r0,r1 without touching r2 or r4-r7.
32 bytes of stack workspace. Emit once. Radius table parameters are (origin_x, origin_z, cell_log2, cols_log2, rows, outside_radius)."""
def emit_filter(emit,work,camera,*,state=0,key=0,page=4,stream2=40,pad=616,top_x=3072,top_z=2432,shift=8,mask_slot=None,directions=None,details=False,free_slot=None,free_pad=32,tagged=False,pressure=None,invalidate=None,top_ranges=None,grid=None,cache_bits=8,header_bytes=1024,detail_guard=1664):
 # Top mode alone uses the radius table. Other games keep axis bounds.
 setup=" moveq r6,r0\n moveq r7,r1\n moveq r5,#1"
 reject_flat=f""" subs r3,r3,r6
 rsblt r3,r3,#0
 subs r11,r11,r7
 rsblt r11,r11,#0
 mov lr,r12,lsr #12
 add r12,lr,#{top_x}
 cmp r3,r12
 bgt flatRun9
 add r12,lr,#{top_z}
 cmp r11,r12
 bgt flatRun9"""
 if top_ranges is not None:
  if shift or grid is None or not 1<=cache_bits<=15:raise ValueError("Radius mode needs an exact camera and a grid")
  x0,z0,bits,cols,rows,outer=grid
  if bits<cache_bits or min(rows,cols,outer)<=0:raise ValueError("Invalid sector grid")
  def offset(r,x):
   return f"{'add' if x<=0 else 'sub'} r{r},r{r},#{abs(x)}"
  setup=f""" bne flatSet18
  mov r6,r0,asr #{cache_bits}
  mov r7,r1,asr #{cache_bits}
  mov r6,r6,lsl #{cache_bits}
  mov r7,r7,lsl #{cache_bits}
  add r6,r6,#{1<<(cache_bits-1)}
  add r7,r7,#{1<<(cache_bits-1)}
  {offset(0,x0)}
  {offset(1,z0)}
  mov r0,r0,lsr #{bits}
  mov r1,r1,lsr #{bits}
  cmp r0,#{1<<cols}
  cmplt r1,#{rows}
  movge r5,#{outer}
  bge flatSet18
  add r0,r0,r1,lsl #{cols}
  ldr r1, ={top_ranges}
  ldrb r5,[r1,r0]
  mov r5,r5,lsl #5
flatSet18:"""
  reject_flat=""" sub r3,r3,r6
 sub r11,r11,r7
 add lr,r5,r12,lsr #12
 mul r12,r3,r3
 mla r12,r11,r11,r12
 mul r3,lr,lr
 cmp r12,r3
 bhi flatRun9"""
 # Discard any secondary index stream before overwriting the first one.
 reset="" if invalidate is None else f" ldr r1, ={invalidate}\n mov r3,#0\n str r3,[r1]"
 address="add r2,r10,r2,lsl #2" if tagged else "add r2,r2,r10"
 flat_skip="tst r2,#0xc0000000\n bne flatRun9" if tagged else "blt flatRun9"
 from .arm_detail import choose
 if details:assert directions is not None
 marker='' if mask_slot is None else f'''
skipNode:
 beq finishMaterial
 ldr r3,[r8,#{mask_slot}]
 tst r3,r2
 and r2,r2,#4128768
 addeq r0,r0,r2,lsr #14
 b run9'''
 # A translated cone is contained when both old inward distances are
 # nonnegative at the new origin. Reject cache reuse on reverse/lateral motion.
 reuse=' beq useCones'
 center=''
 if shift:
  center=f''' mov r0,r0,asr #{shift}
 mov r0,r0,lsl #{shift}
 add r0,r0,#{1<<(shift-1)}
 mov r1,r1,asr #{shift}
 mov r1,r1,lsl #{shift}
 add r1,r1,#{1<<(shift-1)}'''
 else:
  reuse=f''' bne fresh9
 cmp r2,#1
 ble useCones
 mov lr,r0
{camera}'''
  for offset in (0,4):
   reuse+=f'''
 ldr r3,[r8,#{state+16+offset}]
 ldr r12,[r8,#{state+24+offset*2}]
 mla r3,r0,r12,r3
 ldr r12,[r8,#{state+28+offset*2}]
 mla r3,r1,r12,r3
 cmp r3,#{pad*4096}
 blt stale9'''
  reuse+='''
 b useCones
stale9:
 mov r0,lr
fresh9:'''
 def bound(j):
  if directions is None:return f' ldr lr,[r8,#{state+16+j*4}]\n add lr,lr,r12'
  return f''' ldr lr,[r8,#{directions+j*4}]
 ldrb lr,[r2,lr]
 sub lr,r12,lr,lsl #14
 {f'ldr r12,[r8,#{state+20}]' if j else ''}
 add lr,lr,{'r12' if j else 'r9'}'''
 emit(f'''planLoaded:
 ldr r9, ={work}
 add r9,r9,r10
 ldr r1,[r8,#{key}]
 cmp r1,r0
{reuse}
{reset}
 str r0,[r8,#{key}]
 stmia sp,{{r4-r7,r11}}
 mov r4,#0
 mov r5,#0
 mov r6,#0
 mov r7,#0
 cmp r2,#1
 ble neutralAxes
 ldmia r2,{{r4-r7}}
neutralAxes:
 add r1,r8,#{state+28}
 sub r1,r1,#4
 stmia r1,{{r4-r7}}
{camera}
 {"str r0,[sp,#24]" if details else ""}
 {"str r1,[sp,#28]" if details else ""}
{center}
''')
 for u,v,off in [(4,5,state+16),(6,7,state+20)]:
  bias=f'rsb r3,r3,#{pad*4096}'
  if free_slot is not None:
   bias=f'ldr r12,[r8,#{free_slot}]\n cmp r12,#0\n rsbeq r3,r3,#{pad*4096}\n rsbne r3,r3,#{free_pad*4096}'
  emit(f''' mul r3,r0,r{u}
 mla r3,r1,r{v},r3
 {bias}
 str r3,[r8,#{off}]''')
 emit(f''' @ Set top centre only after the neutral cone has both constant offsets.
 cmp r2,#1
 @ Tag both flat modes after saving axes. Zero is a valid Q12 normal component.
 movle r4,#0x80000000
{setup}
 mov r2,#0
 str r2,[r8,#{state+12}]
 ldr r0,[r8,#{state+8}]
 add r0,r0,r10
 add r1,r9,#{header_bytes}
material9:
 ldmia r0!,{{r2}}
 str r2,[r9]
 cmp r2,#0
 beq pageEnd9
 sub r2,r1,r10
 str r2,[r9,#8]
 {"str r9,[sp,#20]" if directions is not None else ""}
 cmp r4,#0x80000000
 beq flatRun9
 {f'ldr r9,[r8,#{state+16}]' if directions is not None else ''}
run9:
 ldmia r0!,{{r2}}
 cmp r2,#0
 {"ble skipNode" if mask_slot is not None else "beq finishMaterial"}
 {address}
 ldmia r2!,{{r3,r11,r12}}
{bound(0)}
 mla lr,r3,r4,lr
 mlas lr,r11,r5,lr
 bmi run9
{bound(1)}
 mla lr,r3,r6,lr
 mlas lr,r11,r7,lr
 bmi run9
accepted9:
 ldmia r2!,{{lr}}
 {"add r2,r2,#16" if directions is not None else ""}
 {choose("run9","run9","short9",pressure,detail_guard) if details else ""}
short9:
 ldmia r2!,{{r3,r11,r12}}
 stmia r1!,{{r3,r11,r12}}
 subs lr,lr,#12
 bne short9
 b run9
flatRun9:
 ldmia r0!,{{r2}}
 cmp r2,#0
 beq finishMaterial
 {flat_skip}
 {address}
 ldmia r2!,{{r3,r11,r12}}
 cmp r5,#0
 beq flatAccept9
{reject_flat}
flatAccept9:
 ldmia r2!,{{lr}}
 {"add r2,r2,#16" if directions is not None else ""}
 {choose("flatRun9","flatRun9","flatShort9") if details else ""}
flatShort9:
 ldmia r2!,{{r3,r11,r12}}
 stmia r1!,{{r3,r11,r12}}
 subs lr,lr,#12
 bne flatShort9
 b flatRun9

{marker}
finishMaterial:
 {"ldr r9,[sp,#20]" if directions is not None else ""}
 ldr r2,[r9,#8]
 sub r3,r1,r10
 subs r3,r3,r2
 beq material9
 mov r3,r3,lsr #1
 str r3,[r9,#4]
 add r9,r9,#12
 b material9
pageEnd9:
 ldr r3,[r8,#{state+12}]
 cmp r3,#0
 bne complete9
 add r9,r9,#4
 str r9,[r8,#{page}]
 mov r3,#1
 str r3,[r8,#{state+12}]
 b material9
complete9:
 ldmia sp,{{r4-r7,r11}}
 ldr r9, ={work}
 add r9,r9,r10
useCones:
 ldr r0,[r8,#{page}]
 str r0,[r8,#{stream2}]''')

def emit_rejection(emit,skip,margin,state=0):
 for offset,constant in ((state+24,state+16),(state+32,state+20)):
  emit(f''' ldr r2,[r8,#{constant}]
 ldr r3,[r8,#{offset}]
 mla r2,r0,r3,r2
 ldr r3,[r8,#{offset+4}]
 mla r2,r1,r3,r2
 cmn r2,#{margin*4096}
 blt {skip}''')
