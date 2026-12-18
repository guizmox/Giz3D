from .tier_engine import selector
def choose(label,loop,copy,pressure=None,guard=1664):
 # Shift only inner LOD boundaries beyond radius + guard. Tier 1
 # biases excess squared distance by 1.5x and tier 2 by 2x.
 # Never extend the far plane or turn an accepted object invisible.
 bias='' if pressure is None else f""" ldr r3, ={pressure}
 ldr r3,[r3]
 cmp r3,#0
 beq {label}Normal
 ldr r3,[r2]
 cmp lr,r3
 bhi {label}Normal
 beq {label}Normal
 ldr r12,[r2,#-28]
 mov r12,r12,lsr #12
 add r12,r12,#{guard}
 mul r3,r12,r12
 subs r12,lr,r3
 ble {label}Normal
 ldr r3, ={pressure}
 ldr r3,[r3]
 cmp r3,#1
 moveq r12,r12,lsr #1
 add lr,lr,r12
 ldr r3,[r2]
 cmp lr,r3
 subge lr,r3,#1
{label}Normal:"""

 return f''' cmp lr,#0
 bne {copy}
 ldr r3,[sp,#24]
 ldr r11,[r2,#-32]
 sub r3,r3,r11
 mul r12,r3,r3
 ldr r3,[sp,#28]
 ldr r11,[r2,#-28]
 sub r3,r3,r11
 mla lr,r3,r3,r12
 ldmia r2!,{{r11}}
{bias}
{selector(label,"r2","lr","r11")}
 sub r11,r2,r3,lsl #4
 str r3,[r11,#-4]
 beq {loop}
 ldr r3,[r2,#-8]
 add r2,r2,r3
 ldmia r2!,{{lr}}
 cmp lr,#0
 beq {loop}'''
