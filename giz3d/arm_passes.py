"""Generate GLES 1.0 pass transitions. The caller owns all state and register offsets."""
def save_terrain(emit,slot,first_id,label='skipTerrain'):
 """Defer consecutive terrain materials at the head of a 12-byte command list."""
 emit(f''' str r9,[r8,#{slot}]
{label}:
 ldr r0,[r9]
 cmp r0,#{first_id}
 addge r9,r9,#12
 bge {label}''')

def begin_terrain(emit,call,slot):
 # Earlier terrain won ties with LESS. To draw it last preserve those ties with LEQUAL.
 emit(f' ldr r9,[r8,#{slot}]')
 call('glDepthFunc',515)

def background(emit,call,translation,ret,geometry,depth):
 """LEQUAL. Recover the pre-translation matrix and draw at the clear depth.
 Geometry must return via the specified link slot. Caller restores fog if required."""
 call('glPopMatrix')
 call('glDisable',0x0b60)
 depth.begin(65536,65536)
 emit(f' add lr,pc,#4\n str lr,[r8,#{ret}]\n b {geometry}')
 depth.end()
 call('glPushMatrix')
 emit('\n'.join(f' ldr r{j},[r8,#{translation+j*4}]' for j in range(3)))
 call('glTranslatex','r0','r1','r2')

def end_terrain(call):
 call('glDepthFunc',513)
