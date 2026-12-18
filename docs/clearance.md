# Height-aware jumps in the ARM collision layer

The optional probe extends [CollisionArm](../giz3d/contact_arm.py) for a moving actor with constant horizontal velocity during flight. The host supplies obstacle tops in the same units as a precomputed jump arc. The probe knows no object names, level coordinates or game rules. The two high-level starter games still use flat movement.

## Bake the height field

Use a Grid whose width is a power of two and whose dimensions are multiples of 16. Use the same origin and expansion radius as the ground mask.

```python
from giz3d.contact import Grid
from giz3d.clearance import Clearance, pack, unpack

grid = Grid(512, 512, 16, (-4096, -4096))
walls = Clearance(grid)
walls.add([(-100, 50), (100, 50)], 90, line=True)
walls.add([(300, 10), (400, 10), (400, 80), (300, 80)], None)
field = walls.expand(64)
data = pack(field)
assert (unpack(data, grid.shape) == field).all()
```

Zero means free. Values 1 through 254 are rounded-up local tops. Use 255 or None for unknown heights and permanent barriers. Overlap keeps the greatest top. For an existing level, clear any cells outside its ground solids and mark unmapped solids and protected overlaps as 255. Include enough room for the actor to land. The packer interns identical 16 × 16 tiles and identical 16-byte rows. It rejects offsets outside the 16-bit dictionary.

## Hook into the ARM generator

Store the packed bytes at an aligned bank offset. Pass that offset as atlas. Pass the absolute address of the arc as arc. Index zero is touchdown. The countdown must decrease once per movement tick. Provide a zero launch sample after the largest moving phase. The phase slot is a byte offset in the actor state. The state starts with signed fixed-point X and Z in words 0 and 1.

```python
from giz3d.clearance_arm import airborne

permit = airborne(probe, atlas, arc, phase_offset, moving_count,
                   clear="testSurface", prefix="jump")
emit(probe.guard(mask_offset, bitbase, permit + "\n" + impact))
```

Use a unique assembly prefix for each instance. The ARM target must support the tile directory size as a rotated immediate. The optional scan saves 56 bytes on the stack. It runs only on blocked probes during a moving phase. It walks the swept rectangles to the first free step, taking the smaller lift at either end of each step. An equal or greater obstacle height blocks motion. The map boundary is solid. Keep existing surface checks and stop horizontal motion on rejected airborne probes.

The calculation is conservative for diagonals and edges. A level can supply a finer grid where needed. Moving obstacles, variable horizontal acceleration, stacked floors and terrain transitions need their own collision policy.
