"""One fixed-function RGB565 page for indexed UV meshes."""
from giz3d.hog import asset
from dataclasses import dataclass
import numpy as np
from .materials import rgb565


@dataclass(frozen=True)
class Page:
    pixels: bytes
    size: int = 256
    texture: int = 405

    def __post_init__(self):
        if self.size not in (64,128,256) or len(self.pixels)!=2*self.size**2:
            raise ValueError("Invalid square RGB565 page")

    @classmethod
    def from_rgb(cls, source, **kw):
        pixels=np.asarray(source)
        if pixels.ndim!=3 or pixels.dtype!=np.uint8 or pixels.shape!=(len(pixels),len(pixels),3):
            raise ValueError("Expected square RGB8 source")
        return cls(rgb565(pixels),len(pixels),**kw)

    def upload(self,image,call,*,mipmaps=False):
        call('glBindTexture',3553,self.texture)
        call('glTexParameterx',3553,10240,9729)
        call('glTexParameterx',3553,10241,9985 if mipmaps else 9729)
        pixels=np.frombuffer(self.pixels,'<u2').reshape(self.size,self.size)
        n=self.size
        for level in range(self.size.bit_length() if mipmaps else 1):
            if level:
                blocks=pixels.reshape(n//2,2,n//2,2)
                pixels=np.zeros((n//2,n//2),dtype='<u2')
                for mask,shift in ((31,11),(63,5),(31,0)):
                    channel=(blocks>>shift)&mask
                    pixels|=((channel.sum(axis=(1,3))+2)//4).astype('<u2')<<shift
            n=len(pixels)
            call('glTexImage2D',3553,level,6407,n,n,0,6407,33635,asset(image,'surface.rgb565',pixels.tobytes()))

    def begin(self,call):
        call('glBindTexture',3553,self.texture)
        call('glEnable',3553)
        call('glEnableClientState',0x8078)

    def end(self,call):
        call('glDisableClientState',0x8078)
        call('glDisable',3553)
