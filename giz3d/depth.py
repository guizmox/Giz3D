"""GLES 1.x projection offsets without changing the hardware depth range.

Between begin() and end() emit only draw/state calls. The projection stack
can already contain an alternate camera. Restore the frustum without consuming
another stack level. All distances and depth limits are fixed point Q16.
"""
import struct
ONE=65536

def symmetric(near,half_width,half_height):
    """Build the five Q16 components (left, right, bottom, top, near).

    Arguments are scene units at the near plane.
    """
    x,y,z = [round(v*ONE) for v in (half_width,half_height,near)]
    if not all(0<n<2**31 for n in (x,y,z)):raise ValueError('Invalid frustum')
    return (-x,x,-y,y,z)

class Projection:
    def __init__(self,call,restore):
        self.call,self.frustum=call,restore
        self.active=False

    @classmethod
    def dual_arm(cls,emit,call,add,first,second,far,*,register,offset):
        """Select one of two frusta by a 32-bit flag in a runtime state block."""
        for l,r,b,t,n in (first,second):
            if l>=r or b>=t or not 0<n<far<2**31:raise ValueError('Invalid frustum')
        if not 0<=offset<=4092 or offset%4:raise ValueError('Invalid selector offset')
        address=add(struct.pack('<10i',*first,*second))
        def restore():
            emit(f''' ldr r0,[{register},#{offset}]
 ldr lr, ={address}
 cmp r0,#0
 addne lr,lr,#20
 ldmia lr,{{r0-r3,r12}}''')
            call('glFrustumx','r0','r1','r2','r3','r12',far)
        return cls(call,restore)

    def begin(self,near,far):
        if self.active or not 0<=near<=far<=ONE:raise ValueError('Invalid depth interval')
        self.active=True
        # z'/w = (far-near) z/w + (near+far-1). The other rows are unchanged.
        self.call('glMatrixMode',0x1701)
        self.call('glLoadIdentity')
        self.call('glTranslatex',0,0,near+far-ONE)
        self.call('glScalex',ONE,ONE,far-near)
        self.frustum()

    def end(self):
        if not self.active:raise ValueError('Missing begin')
        self.call('glLoadIdentity')
        self.frustum()
        self.call('glMatrixMode',0x1700)
        self.active=False
