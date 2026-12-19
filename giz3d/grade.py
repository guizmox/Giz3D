"""One-dimensional ground profile for low-cost native scenes, metres along Z."""
from giz3d.hog import asset
import math
import numpy as np
from .scene import ONE


class Grade:
    def __init__(self,points):
        z,h=np.asarray(points,dtype=float).T
        if len(z)<2 or not (np.isfinite(z+h).all() and (np.diff(z)>0).all() and
                             z[0]>=-64 and z[-1]<=64 and max(abs(h))<32):
            raise ValueError('Expected ordered (z,height) points within the native world')
        self.z,self.h=z,np.rint(h*64)/64

    def height(self,z):
        return np.interp(z,self.z,self.h)

    def slope(self,z):
        return -math.degrees(math.atan((self.height(z+1.35)-self.height(z-1.35))/2.7))

    def bake(self,image):
        # The simulation grid keeps |z| < 64. One indexed load per camera.
        values=[(round(self.height(z)*64*ONE),round(self.slope(z)*ONE))
                for z in np.arange(-64,64,1/16)]
        return asset(image,'grade.bin',np.asarray(values,dtype='<i4').tobytes())

    @staticmethod
    def load(image,address,reg,field=0):
        image.emit(f""" ldr {reg},[r8,#4]
 mov {reg},{reg},asr #12
 add {reg},{reg},#1024
 ldr r3, ={address+field}
 ldr {reg},[r3,{reg},lsl #3]""")
