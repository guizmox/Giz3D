"""Bake constant-velocity sprite offsets around separately animated emitters."""
import math
import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class Sprite:
    birth_age: float  # seconds already elapsed when emission stops
    velocity: tuple
    half_size: float
    spin: float
    angular_speed: float
    color: tuple  # linear multiplier, components from 0 to 1


def bake(sprites, *, life, frames, color_rate=(0, 0, 0, 0), depth_slope=0.0):
    """Emit frame-major XYZ offsets (4 × 3 signed bytes) followed by RGBA8.

    Frame zero also describes continuous emission. Once the emitter stops,
    keep each origin fixed and step through the remaining frames. Expired
    quads collapse to a point. Use a single draw and immutable UVs.
    """
    sprites = tuple(sprites)
    if not sprites or life <= 0 or frames < 1 or len(color_rate) != 4:
        raise ValueError('invalid sprite trail parameters')
    out = bytearray()
    for frame in range(frames):
        for p in sprites:
            if not 0 <= p.birth_age < life or p.half_size <= 0 or len(p.color) != 4:
                raise ValueError('invalid sprite')
            age = p.birth_age + frame * life / frames
            if age >= life - 1e-9:
                out.extend(bytes(16))
                continue
            angle = p.spin + p.angular_speed * age
            c, s = p.half_size * math.cos(angle), p.half_size * math.sin(angle)
            x, y, z = (age * v for v in p.velocity)
            xyz = []
            for u, v in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
                h = u * s + v * c
                xyz.extend((round(x + u*c - v*s), round(y + h), round(z + depth_slope*h)))
            if min(xyz) < -128 or max(xyz) > 127:
                raise ValueError('particle leaves the signed byte range')
            rgba = [v + age*d for v, d in zip(p.color, color_rate)]
            rgba[3] *= 1 - age/life
            out.extend(struct.pack('<12b4B', *xyz, *(round(255*min(1,max(0,v))) for v in rgba)))
    return out
