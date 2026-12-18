"""Offline vertex lighting. Inputs are in one coordinate system, RGB is linear.

The returned factors are ready to modulate albedo in a fixed-function renderer.
Bake them into an existing colour stream or interpolate into an offline atlas.
"""
from dataclasses import dataclass
import numpy as np


def _rgb(value):
    rgb = np.asarray(value, dtype=float)
    if rgb.shape != (3,) or not np.isfinite(rgb).all() or np.any(rgb < 0):
        raise ValueError('expected three nonnegative finite channels')
    return rgb


def _unit(values):
    length = np.linalg.norm(values, axis=-1, keepdims=True)
    if np.any(length < 1e-10) or not np.isfinite(length).all():
        raise ValueError('nonzero finite direction required')
    return values / length


@dataclass(frozen=True)
class Directional:
    """World-space direction towards the light. Zero bands means continuous."""
    towards: tuple
    colour: tuple
    bands: int = 0


def diffuse(normals, ambient, lights, *, wrap=0., gamma=1., white=1.):
    """Return one RGB triplet per normal, with each factor between 0 and 1.

    wrap=0 is Lambertian, wrap=1 spreads the response over the full sphere.
    Quantization precedes interpolation so a shared vertex has one shade
    even when different lower-detail faces use that vertex.
    """
    if not (0 <= wrap <= 1 and np.isfinite([gamma, white]).all()
            and gamma > 0 and white > 0):
        raise ValueError('invalid diffuse settings')
    n = np.asarray(normals, dtype=float)
    if n.ndim != 2 or n.shape[1] != 3:
        raise ValueError('expected Nx3 normals')
    n = _unit(n)
    out = np.broadcast_to(_rgb(ambient), n.shape).copy()
    for light in lights:
        axis = np.asarray(light.towards, dtype=float)
        if axis.shape != (3,) or not isinstance(light.bands, int) or (
                light.bands != 0 and light.bands < 2):
            raise ValueError('invalid light')
        dot = ((n @ _unit(axis) + wrap) / (1 + wrap)).clip(0, 1)
        if light.bands:
            top = light.bands - 1
            dot = np.minimum(np.floor(dot * light.bands), top) / top
        out += dot[:, None] * _rgb(light.colour)
    return (out / white).clip(0, 1) ** (1 / gamma)


def harmonize_rgb8(keys, rgb, *, max_error=1):
    """Align nearly equal colours across immutable vertex streams before welding.

    Each row of keys consists of all retained attributes other than RGB.
    Include alpha, UV seams, and any independently moving domain in this key.
    If any channel in a group exceeds the tolerance, keep the entire group.
    """
    attributes, values = np.asarray(keys), np.asarray(rgb)
    if (attributes.ndim != 2 or values.shape != (len(attributes), 3)
            or values.dtype != np.uint8 or not isinstance(max_error, int)
            or not 0 <= max_error <= 127):
        raise ValueError('expected matching keys, RGB8 and a byte tolerance')
    if not len(values):
        return values.copy()
    _, group = np.unique(attributes, axis=0, return_inverse=True)
    group = group.ravel()
    low = np.full((group.max() + 1, 3), 255, dtype=np.int16)
    high = np.zeros_like(low)
    np.minimum.at(low, group, values)
    np.maximum.at(high, group, values)
    merge = (high - low).max(1) <= 2 * max_error
    centre = ((high + low + 1) // 2).astype(np.uint8)
    return np.where(merge[group, None], centre[group], values)
