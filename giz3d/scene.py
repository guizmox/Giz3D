"""Small indexed RGB mesh and fixed-point CE scene host, without external assets."""
from giz3d.hog import asset
from dataclasses import dataclass
import struct
import numpy as np
from . import wince, gcr
from .ce_image import link,version_resource
from .gles import State
from .depth import symmetric,ONE

@dataclass(frozen=True)
class ColorMesh:
    vertices:bytes
    indices:bytes
    stride:int=12

    @classmethod
    def from_faces(cls,triangles,colors,uv=None):
        """Positions in world units. One flat RGB colour per triangle."""
        p=np.rint(np.asarray(triangles,float))
        c=np.rint(np.asarray(colors,float))
        if (p.ndim!=3 or p.shape[1:]!=(3,3) or c.shape!=(len(p),3) or not len(p)
            or not np.isfinite(p).all() or not np.isfinite(c).all() or p.min()<-32768 or p.max()>32767
            or c.min()<0 or c.max()>255):
            raise ValueError('invalid position or colour')
        records=np.c_[p.reshape(-1,3),np.repeat(c,3,axis=0)].astype(int)
        if uv is not None:
            uv=np.asarray(uv,float)
            if uv.shape!=(len(p),3,2) or not np.isfinite(uv).all() or np.max(np.abs(uv))>=32768:
                raise ValueError('invalid Q16 UV coordinates')
            records=np.c_[records,np.rint(uv.reshape(-1,2)*ONE).astype(int)]
        unique,ids=np.unique(records,axis=0,return_inverse=True)
        if len(unique)>65536:raise ValueError('split the mesh at 65536 vertices')
        if uv is not None:
            vertices=b''.join(struct.pack('<4h4Bii',x,y,z,0,r,g,b,255,u,v)
                              for x,y,z,r,g,b,u,v in unique)
            return cls(vertices,ids.astype('<u2').tobytes(),20)
        vertices=b''.join(struct.pack('<4h4B',x,y,z,0,r,g,b,255) for x,y,z,r,g,b in unique)
        return cls(vertices,ids.astype('<u2').tobytes())

    def bind(self,call,vertices):
        call('glVertexPointer',3,5122,self.stride,vertices)
        call('glColorPointer',4,5121,self.stride,vertices+8)
        if self.stride==20:
            call('glTexCoordPointer',2,5132,20,vertices+12)

    def draw(self,image,call):
        if not hasattr(image,'mesh_buffers'):
            image.mesh_buffers={}
        if self not in image.mesh_buffers:
            image.mesh_buffers[self]=(asset(image,'model.vtx',self.vertices),asset(image,'model.idx',self.indices))
        vertices,indices=image.mesh_buffers[self]
        self.bind(call,vertices)
        call('glDrawElements',4,len(self.indices)//2,5123,indices)

def build(title,draw,*,setup=None,keys='',interval=33,background=(27,50,62),
          lens=(256,160,120,12000),size=(320,240),limit=0xd0000,publisher='Independent',version=(1,0,0,0),profile=None,hog=None,product=None):
    """Link one scene. setup and draw emit ARM/GLES once per layout pass.
    r8/r9/r10 are user-owned, r11 holds the frame tick in milliseconds.
    A draw callback receives (image,call,context) with setup's return value.
    """
    review=gcr.preflight(title,publisher,version,profile,product=product)
    cfg=review['identity']
    title=cfg['title']
    width,height=size
    near,w,h,far=lens
    if not (all(type(v) is int and v>0 for v in (width,height,interval))
            and 0<round(near*ONE)<round(far*ONE)<2**31 and interval<256 and len(background)==3
            and all(0<=v<=255 for v in background)):raise ValueError('scene settings')
    def emit_scene(image):
        from .system_ce import Services
        if hog is not None:
            import re
            from .hog import Bank
            if not cfg['product'] or not re.fullmatch(r'[A-Z0-9_-]{1,8}\.HOG',hog):
                raise ValueError("A HOG requires a GZGA code and an uppercase 8.3 name")
            image.bank=Bank(image,cfg['product'],hog)
        state=State(image)
        call,emit=state.call,image.emit
        services=Services(image)
        image.panels=services.panel
        msg,shell,saved=wince.start(image,call,title,width,height,services=services)
        wince.media_event(call,emit,lambda s:image.add((s+'\0').encode('utf-16le')),shell)
        if hog is not None:
            image.emit(' b loadAssets\nassetsReady:')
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
        def release():
            if getattr(image,'sound',None):
                image.sound.close(image)
            services.release()
        wince.finish(image,call,shell,saved,on_return=release)
        info={'message':msg,'shell':shell}
        if hog is not None:
            info['files']=image.bank.loader(image)
        return info
    def metadata(rva):
        return version_resource(rva,cfg['version'],gcr.strings(cfg))
    result=link(emit_scene,wince.ordinals(),limit=limit,resource=metadata)
    gcr.inspect(review,*result[:3])
    result[3]['gcr']=review
    return result
