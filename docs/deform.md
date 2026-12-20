# Staged geometry

Iron Oval gives each car four independently crushable corners and a roof channel. A hard impact increments the counter at the affected end. The mesh changes on the next draw, even if the car was off screen when the impact occurred. A restart restores its original shape.

## Baking poses

Call `giz3d.deform.stages(mesh, (light, heavy))` on the host. Each function receives a fresh array of XYZ values in packed mesh units, which are 1/64 m for Iron Oval. Return a finite array of the same shape. Values are rounded to the nearest signed 16-bit coordinate. Only changed components consume storage. Each needs eight bytes for its vertex byte offset and three positions. Split large meshes if a changed component lies beyond byte 65,534.

## Drawing an instance

```python
from giz3d.deform import draw_staged

channels = [(front_offset, front_rows), (rear_offset, rear_rows)]
draw_staged(image, call, mesh, channels)
```

Generate one draw per instance. Supply disjoint sets of components and word-aligned byte offsets into the state at r8. Keep counters nonnegative. Values 0, 1 and 2 select the original, light and heavy states. Higher counts retain the heavy state. Each channel uses a four-byte last-stage cache outside the resettable state. The ARM loop rewrites changed coordinates only when a stage changes. UVs, colours and indices stay fixed. A private writable vertex stream is required per instance. The deformation changes appearance only. Contact geometry remains stable.

See the crush and drawing functions in the derby template and run `python -m unittest giz3d.test_deform` to check the pose format and reset behaviour.

## Directional damage

Enable `ArenaDrivers(..., corner_damage=True)`. The first entry in game.json under drivers.corners is the player offset, then one per opponent. Read front left, front right, rear left and rear right at byte offsets 0, 4, 8 and 12 from each entry. The solver projects the contact normal into each vehicle frame and uses the selected axle to identify its end. A central strike loads both rails. The end counters used for the HUD and knockout logic remain independent of the visual stages.

The Iron Oval template bends the bumper down and pushes the metal inward. A crease behind the leading edge lifts the bonnet or rear deck. Separate player wheels retain their original mesh. The roof deforms only on inverted ground contact. Grid wall hits apply to both rails of the affected end. The effects are precomputed vertex poses, with no detachable body parts or changes to the collision hull.
