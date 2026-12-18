"""Convert rates into integer per-tick coefficients at build time."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class TickScale:
    seconds: float
    speed_bits: int = 8
    angle_bits: int = 16

    def __post_init__(self):
        if self.seconds<=0 or not math.isfinite(self.seconds):
            raise ValueError('positive duration required')
        for n in (self.speed_bits,self.angle_bits):
            if not isinstance(n,int) or not 0<=n<=30:
                raise ValueError('invalid fixed-point scale')

    def speed(self,units_per_second):
        return round(units_per_second*self.seconds*(1<<self.speed_bits))

    def acceleration(self,units_per_second2):
        return self.speed(units_per_second2*self.seconds)

    def turn(self,degrees_per_second):
        return round(degrees_per_second*self.seconds*(1<<self.angle_bits)/360)

    def loss(self,fraction,source_hz,bits):
        if not 0<=fraction<=1 or not 0<source_hz or not 0<=bits<=30:
            raise ValueError('invalid damping parameters')
        return round((1-(1-fraction)**(source_hz*self.seconds))*(1<<bits))

    def split(self,milliseconds,carry=0,limit=None):
        """Whole simulation steps and the unconsumed integer milliseconds."""
        step=round(self.seconds*1000)
        if not step or abs(step-self.seconds*1000)>1e-8:
            raise ValueError('split requires integer milliseconds')
        if milliseconds<0 or not 0<=carry<step or (limit is not None and limit<0):
            raise ValueError('invalid frame or carry')
        delta=milliseconds if limit is None else min(milliseconds,limit)
        return divmod(delta+carry,step)
