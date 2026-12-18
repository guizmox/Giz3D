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

## Separate ground and flight footprints

Use `field = heights.flight_field(radius, body_radius, max_lift)` instead of `heights.expand(radius)` when the ground buffer is larger than the airborne collision shape. Use world units for all three arguments. Keep the existing ground mask. The outer buffer requires positive clearance above one unit until the body reaches a free landing. The smaller radius applies full obstacle height in flight. Unknown obstacles and tops at or above maximum lift keep their full radius.

For optional timing assistance, pass `contact_arc(arc, tolerance=3, max_extra=16)` from `giz3d.clearance` to the collision code. Supply a single byte arc with zero at both ends. The two limits are simulation ticks and height units. Zero for either disables assistance. This offline lookup can allow small visual overlaps. Render and simulate with the original arc.

## Supported landings

[SupportedLanding](../giz3d/landing.py) emits an optional ARM path for constant-speed jumps. It uses the same baked height field and ground mask as the airborne probe. Its response is a visual approximation of support. It does not simulate wheel forces or moving platforms.

Supply heights in countdown order, from the last airborne sample back to zero at launch. The engine adds a shared zero for touchdown. Reserve one aligned word in the actor state addressed by r8. Clear it on reset. Each controller needs a unique assembly prefix.

```python
from giz3d.landing import SupportedLanding

flight = SupportedLanding(
    moving=[10, 22, 30, 40, 30, 18, 0],
    still=[8, 15, 8, 0],
    offset=64, remaining=3, extra=4, max_pitch=15,
    prefix="bike",
)
```

At launch, store the full word `flight.launch` for motion or `flight.stationary` for a hop in place. Omitting the stationary arc disables the hop. The low three bytes hold the remaining phase index, vertical lift in world units and pitch in degrees. Keep horizontal velocity constant throughout the jump. Reject further launches until the whole word is zero.

In the code generator, use the existing allocator, emitter, collision layout and GLES call wrapper. The first two calls belong to simulation and the last two to rendering.

```python
emit(flight.tick(add))
emit(flight.guard(probe, atlas, add, mask_offset, bitbase,
                  on_hit=impact_code, names=labels))

# After yaw, with local +Z forward and +Y up
flight.shadow(emit, draw_shadow)
flight.transform(emit, call)
```

Run the tick before the horizontal move. The guard replaces the ordinary probe guard. Supply the same surface and slide handlers. At the selected remaining tick, a successful blocked-cell sweep selects the longer descent. A clean jump skips the extra ticks. Only the low landing buffer can overlap during the extension. The supported path uses a host-sampled curve that eases pitch back to zero. Set optional `tolerance` and `max_extra` to tune timing and vertical assistance independently of the visible apex.

Wrap only the shadow draw command. Keep render state changes outside that callback. The transform emits translation and local X rotation as needed. Restore the actor matrix after drawing its parts. Leave out the shadow wrapper for an actor without a projected shadow.
