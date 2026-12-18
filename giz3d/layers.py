"""Half-rate signed mono loops mixed into an existing 16-bit waveOut block.

Two source buffers, independent positions and Q8 gains. No dynamic allocation.
Run after mixing the regular voices and before the waveOut submission. The
caller bounds total absolute peak including the main voices below 32768.
"""
def pair(emit, cfg, bank, cursors, sources):
    """Emit once. r0/r1 hold gains, r8 state, r9 WAVEHDR, r4 caller-saved."""
    if len(sources) != 2 or cfg.frames % 8:
        raise ValueError('Two mono layers and 8-frame alignment required')
    count=cfg.frames//2
    emit(f''' ldr r10, ={cursors}
 ldr r4,[r8,#{bank}]''')
    for j,(start,length) in enumerate(sources):
        if start<0 or length<count or length%count:
            raise ValueError('Loop length must be a whole number of half-blocks')
        reg=j+2
        emit(f''' ldr r{reg},[r10,#{j*4}]
 ldr r12, ={length}
 cmp r{reg},r12
 movhs r{reg},#0
 add lr,r{reg},#{count}
 str lr,[r10,#{j*4}]
 ldr r12, ={start}
 add r{reg},r{reg},r4
 add r{reg},r{reg},r12''')
    # Advance both phases even when the listener is out of range.
    emit(f''' orrs r12,r0,r1
 beq layersSilent
 ldr r4,[r9]
 str r5,[sp]
 mov r5,#{count//4}
 cmp r1,#0
 beq layersMono''')
    for label,both in [('layersPair',True),('layersMono',False)]:
        # Keep the two 16-bit additions independent. Adding packed words
        # would introduce carries across adjacent samples at zero crossings.
        step=''' ldrsb lr,[r2],#1
 mul r10,lr,r0
'''
        if both:
            step+=''' ldrsb lr,[r3],#1
 mla r10,lr,r1,r10
'''
        step+=''' ldrsh lr,[r4]
 ldrsh r12,[r4,#2]
 add lr,lr,r10
 add r12,r12,r10
 strh lr,[r4],#2
 strh r12,[r4],#2
'''
        emit(label+':\n'+step*4+f''' subs r5,r5,#1
 bne {label}''')
        if both:emit(' b layersEnd')
    emit('layersEnd:\n ldr r5,[sp]\nlayersSilent:')
