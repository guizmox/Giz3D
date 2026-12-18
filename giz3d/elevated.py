"""Bake a straight raised surface along local +Z, with Y up.

This is a single support layer. A vehicle cannot use the passage underneath
at the same time. Arrays use [row Z, column X] with integer world units.
All geometry and grid operations are offline. The optional ARM code reads
one aligned word per contact inside the specified strip.
"""
from dataclasses import dataclass
import re
import numpy as np


def _integer(*values):
    if any(type(n) is bool or not isinstance(n, (int, np.signedinteger)) for n in values):
        raise ValueError("expected integer coordinates or dimensions")


@dataclass(frozen=True)
class Span:
    """A constant-width strip with a piecewise linear longitudinal profile."""
    left: int
    right: int
    z: tuple
    y: tuple

    def __post_init__(self):
        _integer(self.left, self.right, *self.z, *self.y)
        if self.left >= self.right or len(self.z) != len(self.y) or len(self.z) < 2:
            raise ValueError("invalid width or profile dimensions")
        if any(a >= b for a, b in zip(self.z, self.z[1:])):
            raise ValueError("one height per strictly increasing Z station")

    @classmethod
    def from_vertices(cls, vertices):
        """Use only the upper skin. Quantize to the nearest world unit."""
        p = np.asarray(vertices)
        if p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all():
            raise ValueError("expected finite XYZ vertices")
        x, y, z = np.rint(p).astype(int).T
        stations = np.unique(np.column_stack((z, y)), axis=0)
        return cls(int(x.min()), int(x.max()), *[tuple(a.tolist()) for a in stations.T])

    def translated(self, dy):
        return Span(self.left, self.right, self.z, tuple(y + dy for y in self.y))

    def profile(self, at):
        """Linear interpolation with flat extensions outside both ends."""
        return np.interp(at, self.z, self.y)


@dataclass(frozen=True)
class Support:
    """Fit a chassis to two axles. Offset is measured normal to the chassis."""
    span: Span
    half_wheelbase: int
    offset: int

    def __post_init__(self):
        _integer(self.half_wheelbase, self.offset)
        if self.half_wheelbase <= 0 or self.offset < 0:
            raise ValueError("invalid chassis dimensions")

    def seats(self, at):
        d = self.half_wheelbase
        a, b = self.span.profile(at-d), self.span.profile(at+d)
        slope = (b-a)/(2*d)
        return (a+b)*.5 + self.offset*(np.sqrt(1+slope**2)-1), slope


@dataclass(frozen=True)
class Grid:
    """World origin of index [0,0] and square cell size."""
    x: int
    z: int
    cell: int

    def __post_init__(self):
        _integer(self.x, self.z, self.cell)
        if self.cell <= 0:
            raise ValueError("positive grid spacing required")


def _rectangle(array, x0, x1, z0, z1):
    if array.ndim != 2 or not (0 <= x0 < x1 <= array.shape[1] and 0 <= z0 < z1 <= array.shape[0]):
        raise ValueError("span outside the grid or lane too narrow")
    return array[z0:z1, x0:x1]


@dataclass(frozen=True)
class Lane:
    """Align the vehicle corridor to fine cells and coarse surface samples.

    Padding along Z extends both rails. The apron opens the approaches beyond
    them. Both distances round outwards to whole fine cells. Clearance is the
    vehicle half-width including safety margin.
    """
    span: Span
    fine: Grid
    coarse: Grid
    clearance: int
    padding: int
    apron: int

    def __post_init__(self):
        _integer(self.clearance, self.padding, self.apron)
        if min(self.clearance, self.padding, self.apron) < 0:
            raise ValueError("negative margin")
        if self.coarse.cell % 2:
            raise ValueError("coarse support samples need an even cell size")
        if self.corridor[0] >= self.corridor[1]:
            raise ValueError("no complete fine cell fits between the rails")

    @property
    def corridor(self):
        """Half-open column range in the fine grid."""
        p, f = self.span, self.fine
        return ((p.left+self.clearance-f.x+f.cell-1)//f.cell,
                (p.right-self.clearance-f.x)//f.cell)

    def _samples(self):
        p, f, c = self.span, self.fine, self.coarse
        i, j = self.corridor
        x = f.x-c.x+c.cell//2
        z = c.cell//2-c.z
        return ((i*f.cell+x)//c.cell, (j*f.cell+x-1)//c.cell+1,
                (p.z[0]+z)//c.cell, (p.z[-1]+z)//c.cell+1)

    def masks(self, blocked, surface, material):
        """Update both maps in place, rejecting out-of-bounds writes."""
        p, f = self.span, self.fine
        n = f.cell
        lo = (p.z[0]-self.padding-f.z)//n
        hi = (p.z[-1]+self.padding-f.z+n-1)//n
        k = (self.apron+n-1)//n
        rails = _rectangle(blocked, (p.left-f.x)//n, (p.right-f.x+n-1)//n, lo, hi)
        path = _rectangle(blocked, *self.corridor, lo-k, hi+k)
        road = _rectangle(surface, *self._samples())
        road[:] = material
        rails[:] = True
        path[:] = False

    def heights(self, grid, support):
        """Write the upper envelope of integer ground and axle samples."""
        if support.span != self.span:
            raise ValueError("support and lane must use the same span")
        coords = self._samples()
        dst = _rectangle(grid, *coords)
        c = self.coarse
        rows = np.arange(coords[2], coords[3])[:, None]
        at = c.z + rows*c.cell + np.arange(-c.cell//2, c.cell//2+1)
        high = np.ceil(np.maximum(self.span.profile(at), support.seats(at)[0]).max(axis=1))
        if np.issubdtype(grid.dtype, np.integer):
            limits = np.iinfo(grid.dtype)
            if high.min() < limits.min or high.max() > limits.max:
                raise ValueError("support height overflows the grid")
        dst[:] = high[:, None]


def _immediate(n):
    """ARM data processing immediate, eight bits rotated by an even count."""
    return any(((n >> r) | (n << (32-r))) & 0xffffffff <= 255 for r in range(0, 32, 2))


@dataclass(frozen=True)
class Lookup:
    """Midpoint samples. Start and end are the first and last cell origins."""
    support: Support
    start: int
    end: int
    step: int

    def __post_init__(self):
        _integer(self.start, self.end, self.step)
        if self.step <= 0 or self.end < self.start or (self.end-self.start) % self.step:
            raise ValueError("invalid lookup bounds or spacing")

    def table(self):
        """Little-endian ground u8, chassis u8, signed slope in 1/512 units."""
        at = np.arange(self.start, self.end+1, self.step) + self.step/2
        y = self.support.span.profile(at)
        h, slope = self.support.seats(at)
        if y.min() < 0 or h.min() < 0 or y.max() > 255 or h.max() > 255 or np.abs(slope).max() > .5:
            raise ValueError("height or slope outside the contact format")
        return (np.rint(y).astype(int) + (np.rint(h).astype(int)<<8)
                + (np.rint(slope*512).astype(int)<<16)).astype('<u4').tobytes()

    def probe(self, base, tag, chassis=False):
        """Emit an ARMv4 fast path with a terrain fallback.

        Input r0,r2 = negative X,Z Q16.16. Output r1 = negative height Q16.16.
        Chassis also returns r10,r12 = X,Z derivatives in 1/512 units.
        Clobbers r3, r9, r12, lr and flags. Append fallback code followed by
        sampled<tag> and provide a 4-byte aligned address for table().
        """
        p = self.support.span
        _integer(base)
        count = (self.end-self.start)//self.step
        if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', tag):
            raise ValueError("invalid assembly label")
        if base % 4 or base < 0 or base + 4*(count+1) > 2**32:
            raise ValueError("invalid table address")
        if not (-32767 <= p.left < p.right <= 32767 and
                -32767 <= self.start <= self.end < self.end+self.step <= 32768):
            raise ValueError("outside signed Q16.16")
        if self.step & (self.step-1) or self.step > 32768:
            raise ValueError("ARM probe requires a power of two as spacing")
        delta = abs(self.start)<<16
        if not _immediate(delta) or not _immediate(count):
            raise ValueError("table start or count cannot be encoded as ARM immediates")
        op = 'sub' if self.start >= 0 else 'add'
        shift = 16 + int(self.step).bit_length()-1
        pick = """ mov r1,r12,lsl #16
 mov r1,r1,lsr #24
 mov r10,#0
 mov r12,r12,asr #16""" if chassis else ' and r1,r12,#255'
        return f""" rsb r3,r2,#0
 {op} r3,r3,#{delta}
 mov r3,r3,lsr #{shift}
 cmp r3,#{count}
 bhi terrain{tag}
 mov r9,r0,asr #16
 ldr lr, ={-p.right}
 sub r9,r9,lr
 ldr lr, ={p.right-p.left}
 cmp r9,lr
 bhi terrain{tag}
 ldr lr, ={base}
 ldr r12,[lr,r3,lsl #2]
{pick}
 mov r1,r1,lsl #16
 rsb r1,r1,#0
 b sampled{tag}
terrain{tag}:"""
