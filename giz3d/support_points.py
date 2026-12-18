"""Offline extremal source vertices for preserving small parts during LOD."""
import numpy as np


def section_support(points, lower, upper, count, region=None, phase=0., axes=(0, 2)):
    """Select a section of a Y-up mesh and sample its outline.

    Return a boolean mask for lod.simplify(protected=...). The open Y
    interval and optional region mask isolate one part. Axes define the
    projection plane, phase is a clockwise or counterclockwise offset
    in radians according to that plane's orientation. Ties use the first
    matching vertex in input order. No new vertices or attributes are made.
    """
    p = np.asarray(points)
    if p.ndim != 2 or p.shape[1] != 3 or not lower < upper:
        raise ValueError('expected XYZ points and an ordered height range')
    if len(axes) != 2 or len(set(axes)) != 2 or not set(axes) <= {0, 1, 2}:
        raise ValueError('expected two distinct axis indices')
    if type(count) is not int or count < 1 or not np.isfinite(phase):
        raise ValueError('expected positive direction count and finite phase')
    take = (p[:, 1] > lower) & (p[:, 1] < upper)
    if region is not None:
        region = np.asarray(region)
        if region.dtype != np.bool_ or region.shape != take.shape:
            raise ValueError('expected a boolean mask over vertices')
        take &= region
    ids = np.flatnonzero(take)
    if not len(ids):
        raise ValueError('section does not intersect the mesh')
    theta = np.arange(count) * 2 * np.pi / count + phase
    dirs = np.array([np.cos(theta), np.sin(theta)])
    dirs[np.abs(dirs) < 1e-14] = 0.
    extrema = np.argmax(p[ids][:, axes] @ dirs, axis=0)
    mask = np.zeros(len(p), bool)
    mask[ids[extrema]] = True
    return mask
