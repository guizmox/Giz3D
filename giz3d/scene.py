"""Small indexed RGB mesh and fixed-point CE scene host, without external assets."""
from dataclasses import dataclass
import struct
import numpy as np
from . import wince
from .ce_image import link,version_resource
from .gles import State
from .depth import symmetric,ONE

@dataclass(frozen=True)
class ColorMesh:
    vertices:bytes
    indices:bytes

    @classmethod
    def from_faces(cls,triangles,colors):
        """Positions in world units. One flat RGB colour per triangle."""
        p=np.rint(np.asarray(triangles,float))
        c=np.rint(np.asarray(colors,float))
        if (p.ndim!=3 or p.shape[1:]!=(3,3) or c.shape!=(len(p),3) or not len(p)
            or not np.isfinite(p).all() or not np.isfinite(c).all() or p.min()<-32768 or p.max()>32767
            or c.min()<0 or c.max()>255):
            raise ValueError('invalid position or colour')
        records=np.c_[p.reshape(-1,3),np.repeat(c,3,axis=0)].astype(int)
        unique,ids=np.unique(records,axis=0,return_inverse=True)
        if len(unique)>65536:raise ValueError('split the mesh at 65536 vertices')
        vertices=b''.join(struct.pack('<4h4B',x,y,z,0,r,g,b,255) for x,y,z,r,g,b in unique)
        return cls(vertices,ids.astype('<u2').tobytes())

    def draw(self,image,call):
        vertices=image.add(self.vertices)
        indices=image.add(self.indices)
        call('glVertexPointer',3,5122,12,vertices)
        call('glColorPointer',4,5121,12,vertices+8)
        call('glDrawElements',4,len(self.indices)//2,5123,indices)

def build(title,draw,*,setup=None,keys='',interval=33,background=(27,50,62),
          lens=(256,160,120,12000),size=(320,240),limit=0xd0000,publisher='Independent',version=(1,0,0,0)):
    """Link one scene. setup and draw emit ARM/GLES once per layout pass.
    r8/r9/r10 are user-owned, r11 holds the frame tick in milliseconds.
    A draw callback receives (image,call,context) with setup's return value.
    """
    width,height=size
    near,w,h,far=lens
    if not (all(type(v) is int and v>0 for v in (width,height,interval))
            and 0<round(near*ONE)<round(far*ONE)<2**31 and interval<256 and len(background)==3
            and all(0<=v<=255 for v in background)):raise ValueError('scene settings')
    def emit_scene(image):
        from .system_ce import Services
        state=State(image)
        call,emit=state.call,image.emit
        services=Services(image)
        msg,shell,saved=wince.start(image,call,title,width,height,services=services)
        wince.media_event(call,emit,lambda s:image.add((s+'\0').encode('utf-16le')),shell)
        state.init()
        call('glViewport',0,0,width,height)
        call('glDepthRangex',0,ONE)
        call('glEnable',0xb71)
        call('glClearColorx',*(round(x*ONE/255) for x in background),ONE)
        call('glMatrixMode',0x1701)
        call('glLoadIdentity')
        call('glFrustumx',*symmetric(near,w,h),round(far*ONE))
        call('glMatrixMode',0x1700)
        call('glEnableClientState',0x8074)
        call('glEnableClientState',0x8076)
        services.init(shell,msg)
        context=setup(image,call) if setup else None
        image.pool()
        services.scene_pump(keys(services.held, context) if callable(keys) else keys)
        call('GetTickCount')
        emit(' mov r11,r0')
        call('glClear',0x4100)
        call('glLoadIdentity')
        draw(image,call,context)
        call('eglSwapBuffers','r4','r5',check=True)
        call('GetTickCount')
        emit(f' sub r0,r0,r11\n rsb r0,r0,#{interval}\n cmp r0,#0\n movlt r0,#0')
        call('Sleep','r0')
        emit(' b pump\nshutdown:')
        wince.finish(image,call,shell,saved,on_return=services.release)
        return {'message':msg,'shell':shell}
    def metadata(rva):
        return version_resource(rva,version,dict(FileDescription=title,ProductName=title,CompanyName=publisher,FileVersion='.'.join(map(str,version))))
    return link(emit_scene,wince.ordinals(),limit=limit,resource=metadata)
