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

def perspective_q16(frustum, far, *, shift=0, depth=(0, ONE), zoom_q16=ONE):
    """Bake a column-major GLES perspective matrix from Q16 distances.

    Divide all clip coordinates including W by 2**shift for fixed-point
    headroom. Eye-space distances and normalized coordinates stay unchanged
    apart from rounding. A positive Q16 zoom replaces a leading eye-space
    scale (zoom, zoom, 1) without magnifying model-view translations. It
    preserves the optical centre of an asymmetric frustum. Check precision at the far plane for each lens.
    """
    l,r,b,t,n = frustum
    lo,hi = depth
    if not (l<r and b<t and 0<n<far<2**31 and 0<=lo<=hi<=ONE
            and isinstance(shift,int) and 0<=shift<=16):
        raise ValueError('Invalid projection parameters')
    if type(zoom_q16) is not int or not 0 < zoom_q16 < 2**31:
        raise ValueError('Expected positive signed Q16 zoom')
    zoom = zoom_q16 / ONE
    scale = ONE >> shift
    z = -(far+n)/(far-n)
    w = -2*(n/ONE)*far/(far-n)
    gain = (hi-lo)/ONE
    bias = (hi+lo-ONE)/ONE
    values = (2*n/(r-l)*zoom,0,0,0, 0,2*n/(t-b)*zoom,0,0,
              (r+l)/(r-l),(t+b)/(t-b),gain*z-bias,-1,
              0,0,gain*w,0)
    q = [round(v*scale) for v in values]
    if not q[0] or not q[5] or any(not -2**31<=v<2**31 for v in q):
        raise ValueError('Projection outside fixed-point range')
    return struct.pack('<16i',*q)
