"""One shared progress renderer for CE scenes, derived from a caption mask.

The game supplies the 8-bit caption and its committed-load milestones.
No texture residency, font rasterization, or per-frame game callback is
required. Draw on the model-view matrix with the vertex array enabled and
the usual r4/r5 EGL display/surface. The default projection corresponds to
a 320x240 display, with a 1408x1056 plane 1024 units from the camera.
"""
import struct
import numpy as np

ONE = 65536

def geometry(mask, *, width=320, height=240, steps=16, bar_width=160,
             bar_height=7, y=150, gap=5):
    """Build triangles in pixel coordinates for one caption and a bar atlas."""
    a = np.asarray(mask)
    if a.ndim != 2 or not a.size or a.dtype != np.uint8 or not np.any(a>85):
        raise ValueError('a visible byte mask is required')
    h,w = a.shape
    if not (1 <= steps <= 255 and steps <= bar_width <= width-4
            and w <= width-4 and width <= 32767 and height <= 32767
            and gap >= 0 and h+gap+2 <= y and 1 <= bar_height <= height-y-2):
        raise ValueError('caption or progress bar outside display')
    def rect(x0,y0,dx,dy):
        x1,y1 = x0+dx,y0+dy
        return b''.join(struct.pack('<2h',x-width//2,height//2-yy)
                        for x,yy in ((x0,y0),(x1,y0),(x0,y1),(x0,y1),(x1,y0),(x1,y1)))
    spans = bytearray()
    for iy,row in enumerate(a):
        limits = np.flatnonzero(np.diff(np.r_[False,row>85,False]))
        for x,end in limits.reshape(-1,2):
            spans.extend(rect((width-w)//2+x, y-gap-h+iy, end-x, 1))
    bars = b''.join(rect((width-bar_width)//2,y,i*bar_width//steps,bar_height)
                    for i in range(steps+1))
    return bytes(spans), bars

class Progress:
    """Emit one ARM routine at setup. Call show() only while loading.

    The routine owns model-view, current color, pointers and clear color.
    It finishes with texturing disabled, color array and depth test enabled.
    A footer callback may add an untextured or self-contained textured pass.
    show() preserves r4..r10. An explicit step sets r11 and the register
    form uses the caller's r11. Dynamic values are clamped for safe indexing.
    """
    def __init__(self,image,call,mask,*,footer=None,scale=4.4,depth=1024,
                 clear=(0,0,0),**layout):
        spans,bars = geometry(mask,**layout)
        self.steps = layout.get('steps',16)
        self.emit = emit = image.emit
        text,bar,ret = image.add(spans),image.add(bars),image.add(bytes(4))
        self.label = tag = 'loadingBar'+str(ret)
        image.pool()
        emit(f''' b {tag}End
{tag}:
 ldr r0, ={ret}
 str lr,[r0]''')
        call('glDisable',0xb71)
        call('glDisable',3553)
        call('glDisableClientState',0x8076)
        call('glDisableClientState',0x8078)
        call('glClearColorx',0,0,0,ONE)
        call('glClear',0x4100)
        call('glLoadIdentity')
        call('glTranslatex',0,0,-depth*ONE)
        call('glScalex',round(scale*ONE),round(scale*ONE),ONE)
        call('glColor4x',15872,15872,0,ONE)
        call('glVertexPointer',2,5122,4,bar+self.steps*24)
        call('glDrawArrays',4,0,6)
        call('glColor4x',ONE,ONE,0,ONE)
        call('glVertexPointer',2,5122,4,text)
        call('glDrawArrays',4,0,len(spans)//4)
        emit(f''' cmp r11,#0
 movlt r11,#0
 cmp r11,#{self.steps}
 movgt r11,#{self.steps}
 ldr r3, ={bar}
 add r3,r3,r11,lsl #4
 add r3,r3,r11,lsl #3''')
        call('glVertexPointer',2,5122,4,'r3')
        call('glDrawArrays',4,0,6)
        if footer is not None:
            footer()
        else:
            call('glColor4x',ONE,ONE,ONE,ONE)
        call('eglSwapBuffers','r4','r5',check=True)
        call('Sleep',0)
        call('glClearColorx',*clear,ONE)
        call('glEnable',0xb71)
        call('glEnableClientState',0x8076)
        emit(f''' ldr r0, ={ret}
 ldr lr,[r0]
 bx lr
 .ltorg
{tag}End:''')

    def show(self,step=None):
        if step is not None:
            if type(step) is not int or not 0 <= step <= self.steps:
                raise ValueError('invalid progress step')
            self.emit(f' mov r11,#{step}')
        self.emit(f' mov lr,pc\n b {self.label}')
