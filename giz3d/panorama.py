"""Offline lathe to quad-strip projection. The sampler clamps S, repeats T."""
import numpy as np


def dome_uv(vertices, coords, strip, groups):
    """Fit U = bias + slope * sin(elevation) and a periodic longitude to a dome.

    Each group lists one vertical strip and any extension above it. Extrapolate
    the lower row below the horizon. Clamping there belongs to the sampler,
    otherwise the equator moves up when the bottom of the mesh is below Y=0.
    """
    dome, uv, p = [np.asarray(v, dtype=float) for v in (vertices, coords, strip)]
    if (dome.ndim != 2 or dome.shape[1] != 3 or uv.shape != (len(dome), 2)
            or p.ndim != 2 or p.shape[1] != 3 or not len(p)
            or any(not np.isfinite(v).all() for v in (dome, uv, p))):
        raise ValueError('bad panorama arrays')
    norms = np.linalg.norm(dome, axis=1)
    if np.any(norms == 0) or np.any(np.linalg.norm(p[:, [0,2]], axis=1) == 0):
        raise ValueError('invalid dome radius')
    # Ignore pole vertices with ambiguous longitude, including the cap fan.
    sin_y = dome[:, 1] / norms
    valid = np.abs(sin_y) < .8
    if valid.sum() < 3 or np.ptp(sin_y[valid]) < 1e-5:
        raise ValueError('the dome must span several elevations')
    slope, bias = np.polyfit(sin_y[valid], uv[valid, 0], 1)
    phase = np.arctan2(dome[valid, 0], dome[valid, 2]) + 2*np.pi*uv[valid, 1]
    circular = np.exp(1j*phase).mean()
    if abs(circular) < .999 or np.max(abs(uv[valid, 0] - (bias+slope*sin_y[valid]))) > .01:
        raise ValueError('unrecognised dome projection')
    x, y, z = p.T
    longitude = (np.angle(circular)-np.arctan2(x,z))/(2*np.pi)
    elev = bias+slope*y/np.linalg.norm(p,axis=1)
    seen = np.zeros(len(p),bool)
    for indices in groups:
        idx = np.array(indices,dtype=int)
        if (idx.ndim != 1 or len(idx)<3 or len(np.unique(idx)) != len(idx)
                or idx.min() < 0 or idx.max()>=len(p) or seen[idx].any()):
            raise ValueError('invalid or overlapping panorama groups')
        seen[idx]=True
        longitude[idx] -= np.rint(longitude[idx]-longitude[idx[0]])
        if np.ptp(longitude[idx]) >= .5:
            raise ValueError('ambiguous panorama wrap')
        high = idx[y[idx] > 0]
        if len(high) and np.any(y[idx] < 0):
            j = high[np.argmin(y[high])]
            low = idx[y[idx] < 0]
            elev[low] = bias + (elev[j]-bias)*y[low]/y[j]
    if not seen.all():
        raise ValueError('every vertex needs a panorama group')
    return np.column_stack((elev,longitude))
