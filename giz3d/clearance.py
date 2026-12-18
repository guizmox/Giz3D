"""Offline heights for the existing expanded footprint grid. Units match the jump arc."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import maximum_filter


class Clearance:
    def __init__(self, grid):
        if grid.width % 16 or grid.height % 16:
            raise ValueError("Use full 16-cell tiles")
        self.grid = grid
        self.faces = []

    def add(self, xz, top, *, line=False):
        """Pass the local top above ground. Unknown geometry stays solid."""
        value = 255 if top is None else max(1, min(255, int(np.ceil(top))))
        self.faces.append((value, line, [self.grid.project(x,z) for x,z in xz]))

    def expand(self, radius):
        if not np.isfinite(radius) or radius <= 0:
            raise ValueError("Positive finite expansion radius required")
        im = Image.new("L", (self.grid.width, self.grid.height))
        draw = ImageDraw.Draw(im)
        for h,line,points in sorted(self.faces,key=lambda item:item[0]):
            if line:
                draw.line(points,fill=h)
            else:
                draw.polygon(points,fill=h)
        n = int(np.ceil(radius/self.grid.step))
        y,x = np.ogrid[-n:n+1,-n:n+1]
        disk = (x*x+y*y)*self.grid.step**2 < radius**2
        # Apply the same strict radius as the ground mask, highest overlap wins.
        return maximum_filter(np.asarray(im), footprint=disk, mode="constant")

    def flight_field(self, radius, body_radius, max_lift):
        """Keep a full landing buffer without extending obstacle tops over it.

        The outer halo is reserved on the ground and at touchdown. Only the
        inner footprint requires the full lift. Preserve the entire buffer of
        objects beyond the jump limit, including unknown heights. The ARM
        sweep scans the halo until a free landing is available.
        """
        if not (0 < body_radius <= radius and 1 < max_lift <= 255):
            raise ValueError("Invalid airborne footprint or lift")
        ground = self.expand(radius)
        body = self.expand(body_radius)
        halo = (ground > 0) & (ground < max_lift)
        ground[halo] = np.maximum(1, body[halo])
        return ground


def pack(field):
    """Deduplicate 16 by 16 tiles. Codes 0 and 255 mean empty and permanent."""
    h,w = field.shape
    if h%16 or w%16 or field.dtype!=np.uint8:
        raise ValueError("Expected complete byte tiles")
    tiles = field.reshape(h//16,16,w//16,16).transpose(0,2,1,3).reshape(-1,256)
    ids = {}
    indices = [ids.setdefault(t.tobytes(),len(ids)) for t in tiles]
    if len(ids)>65536:
        raise ValueError("Too many clearance tiles")
    # Row offsets include the tile dictionary, in 16-byte units. This saves
    # a separate base pointer and shares common empty, edge and solid rows.
    rows = {}
    offsets = [2*len(ids) + rows.setdefault(tile[i:i+16],len(rows))
               for tile in ids for i in range(0,256,16)]
    if max(offsets) >= 65536:
        raise ValueError("Row dictionary exceeds the 16-bit index")
    return (np.asarray(indices,'<u2').tobytes() +
            np.asarray(offsets,'<u2').tobytes() + b''.join(rows))


def unpack(data, shape):
    """Expand a baked map for diagnostics or host-side collision tests."""
    h,w = shape
    header = h*w//128
    ids = np.frombuffer(data,'<u2',header//2)
    offsets = np.frombuffer(data,'<u2',(int(ids.max())+1)*16,header).reshape(-1,16)
    rows = np.frombuffer(data,'u1',offset=header).reshape(-1,16)
    return rows[offsets[ids]].reshape(h//16,w//16,16,16).transpose(0,2,1,3).reshape(h,w)


def contact_arc(arc, tolerance, max_extra):
    """Bake bounded timing forgiveness for collision tests only, in simulation ticks."""
    if len(arc) < 3 or arc[0] or arc[-1] or not isinstance(tolerance, int) or tolerance < 0 or not isinstance(max_extra, int) or max_extra < 0:
        raise ValueError("Expected a grounded arc and nonnegative integer limits")
    result = bytearray(arc)
    for i in range(1, len(arc)-1):
        if arc[i]:
            peak = max(arc[max(0, i-tolerance):i+tolerance+1])
            result[i] = min(peak, arc[i]+max_extra)
    return bytes(result)
