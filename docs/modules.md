# Giz3D module index

[Developer guide](guide.md) · [Examples](../examples)

Each link opens the Python source. The unit tests at the end illustrate expected inputs, data layouts and failure cases.

| Module | Purpose |
| --- | --- |
| [game](../giz3d/game.py) | [Game API](high-level.md), OBJ import and scene definitions. |
| [game_arm](../giz3d/game_arm.py) | ARM simulation, collision map, controls, events and HUD. |
| [game_visibility](../giz3d/game_visibility.py) | Static geometry grouping and horizontal visibility. |
| [navigation](../giz3d/navigation.py) | [Local visibility graphs and ARM search](guards.md) |
| [rollover](../giz3d/rollover.py) | [Vehicle roll, landing and roof strikes](drivers.md) |
| [drivers](../giz3d/drivers.py) | [Arena pursuit and vehicle pair contacts](drivers.md) |
| [deform](../giz3d/deform.py) | [Independent staged damage per mesh](deform.md) |
| [guards](../giz3d/guards.py) | [Perception, cover and movement](guards.md) |
| [magazine](../giz3d/magazine.py) | [Firing cadence and reload](magazine.md) |
| [hog](../giz3d/hog.py) | [Per-game SD asset banks](hog.md) |
| [motion](../giz3d/motion.py) | [Walking and driving with inertia](motion.md) |
| [starter_assets](../giz3d/starter_assets.py) | Procedural starter art and level construction. |
| [test_game](../giz3d/test_game.py) | API and ARM behavior checks. See also [full playthroughs](../tests/playthrough.py). |
| [`__init__`](../giz3d/__init__.py) | Offline geometry, tiling and rendering policy. No runtime dependency on Python. |
| [`__main__`](../giz3d/__main__.py) | Portable offline tools. Run python -m giz3d --help. |
| [`angular`](../giz3d/angular.py) | Conservative 16-sector skip words. No changes to child order or index payload. |
| [`animation`](../giz3d/animation.py) | Palette skinning with Euler and local matrix tracks, time sampling and quantized poses. |
| [`arm_detail`](../giz3d/arm_detail.py) | Emit ARM level selection with pressure-aware thresholds. |
| [`arm_passes`](../giz3d/arm_passes.py) | Generate GLES 1.0 pass transitions. The caller owns all state and register offsets. |
| [`arm_visibility`](../giz3d/arm_visibility.py) | Emit ARMv4T visibility checks for full and overhead views. |
| [`armv4t`](../giz3d/armv4t.py) | Assemble ARMv4T .text without an external cross compiler via LLVM C API. |
| [`atlas`](../giz3d/atlas.py) | Fixed-function texture composition. No content database or game asset names. |
| [`atmosphere`](../giz3d/atmosphere.py) | One world profile for every distance-based batch, including cutout cards. |
| [`audio`](../giz3d/audio.py) | Offline mono PCM processing. No asset paths or run-time decoder. |
| [`audio_arm`](../giz3d/audio_arm.py) | WinCE waveOut and bounded mono mixing. Emit each entry point once. |
| [`backlight`](../giz3d/backlight.py) | Gizmondo backlight steps, Developer's Guide §2.5. |
| [`camera_volume`](../giz3d/camera_volume.py) | Offline screen blockers, independent from physical padding. |
| [`ce_image`](../giz3d/ce_image.py) | Small fixed-base PE32 linker for ARM/Thumb Windows CE applications. |
| [`com_ce`](../giz3d/com_ce.py) | Small ARMv4T emitter for optional, in-process Windows CE COM objects. |
| [`compact_api`](../giz3d/compact_api.py) | Share repeated constant GLES calls. Original BL still owns LR, helper tail calls import. |
| [`config`](../giz3d/config.py) | Validate a complete build profile and provide parameter bounds. |
| [`console_ui`](../giz3d/console_ui.py) | One blocking dialog stack for CE notifications, SD and options. |
| [clearance](../giz3d/clearance.py) and [clearance_arm](../giz3d/clearance_arm.py) | [Height-aware jumps](clearance.md) for swept collision grids. |
| [`contact`](../giz3d/contact.py) | Static XZ collision maps and offline route/contact queries. |
| [`contact_arm`](../giz3d/contact_arm.py) | Generate ARMv4T point, swept rectangle and slide probes on collision grids. |
| [`depth`](../giz3d/depth.py) | GLES 1.x projection offsets without changing the hardware depth range. |
| [`diffuse`](../giz3d/diffuse.py) | Offline vertex lighting. Inputs are in one coordinate system, RGB is linear. |
| [`directshow`](../giz3d/directshow.py) | Optional Windows CE DirectShow player, modelled on SDK Examples/Movie. |
| [`discovery`](../giz3d/discovery.py) | Read-only application data discovery for WinCE (GCR 1.9). |
| [`distance_lod`](../giz3d/distance_lod.py) | Asset-independent, indexed, dual-detail objects. One state per object, no draw per object. |
| [`elevated`](../giz3d/elevated.py) | Bake a straight raised surface along local +Z, with Y up. |
| [`fat16`](../giz3d/fat16.py) | Reproducible SD ZIP + 32 MiB fixed FAT16 VHD for Windows CE homebrew. |
| [`fieldmesh`](../giz3d/fieldmesh.py) | Partition a regular field across fixed-point atlas pages, with seam duplication. |
| [`flash`](../giz3d/flash.py) | Small alternating records on the WinCE internal Flash Disk. |
| [`fog16`](../giz3d/fog16.py) | Conservative eye-depth limit for additive RGB under black linear fog. |
| [`follow_arm`](../giz3d/follow_arm.py) | ARMv4T camera response for two packed obstacle layers and a terrain limit. |
| [`forest_lod`](../giz3d/forest_lod.py) | Preserve an unbroken silhouette. Add whole leaf clusters, never collapse alpha quads. |
| [`freecam`](../giz3d/freecam.py) | Conservative horizontal cone for pitched cinematic cameras. Angle inputs in degrees. |
| [`frustum_arm`](../giz3d/frustum_arm.py) | ARMv4T frustum refinement of two indexed streams after LOD selection. |
| [`geometry`](../giz3d/geometry.py) | Reusable Y-up geometry, GLES indexed streams and connected components. |
| [`giz_audio`](../giz3d/giz_audio.py) | WinCE PCM and Gizmondo MAS independent volume, mute and suspension. |
| [`gizmondo`](../giz3d/gizmondo.py) | Gizmondo-specific CE services for the engine's ARM backend. |
| [`gles`](../giz3d/gles.py) | Static GLES 1.x command simplification for one context, no driver queries. |
| [`haptics`](../giz3d/haptics.py) | Non-extending Gizmondo vibration pulses. SDK VIB1 uses NLED_SETTINGS_INFO. |
| [`horizon`](../giz3d/horizon.py) | Compute a conservative lower envelope under neighboring terrain tiles. |
| [`illumination`](../giz3d/illumination.py) | Small fixed-function light patches. World coordinates, linear additive RGB. |
| [`impostor`](../giz3d/impostor.py) | Offline tree impostors. Rasterise a shared elevation of each source mesh, with the original alpha cutouts. |
| [`joined`](../giz3d/joined.py) | One volume per assembly. Preserve the vertices shared by adjacent materials. |
| [`key_chord`](../giz3d/key_chord.py) | Generate an ARMv4T hold gesture with a mutually exclusive two-key chord. |
| [`kinetics`](../giz3d/kinetics.py) | Convert rates into integer per-tick coefficients at build time. |
| [`layers`](../giz3d/layers.py) | Half-rate signed mono loops mixed into an existing 16-bit waveOut block. |
| [`listener_arm`](../giz3d/listener_arm.py) | Fixed point camera listener and pair of distance gains for layers.pair. |
| [`loading`](../giz3d/loading.py) | One shared progress renderer for CE scenes, derived from a caption mask. |
| [`lod`](../giz3d/lod.py) | Offline shortest-edge collapses. Weld positions across UV seams but keep per-corner attributes. |
| [`lod_family`](../giz3d/lod_family.py) | Offline representation contracts. Engine-only code, no game IDs or world axes beyond Y up. |
| [`mas_stream`](../giz3d/mas_stream.py) | Hardware MP3 streaming for WinCE targets with a MAS1 device. |
| [`materials`](../giz3d/materials.py) | Offline material filtering and light baking. No runtime texture switches per LOD. |
| [`more_lod`](../giz3d/more_lod.py) | Pack additional detail levels and distance tables. |
| [`native_lod`](../giz3d/native_lod.py) | Hierarchical short-edge collapse. Keep original UV and normal seams. |
| [`occlusion`](../giz3d/occlusion.py) | Conservative offline triangle occluders, tested over complete camera cells. |
| [`opaque_cover`](../giz3d/opaque_cover.py) | Conservative suppression of terrain below a higher opaque rectangular surface. |
| [`order16`](../giz3d/order16.py) | Reproduce the 0016 edge ordering on hosts with different SIMD support. |
| [`overhead`](../giz3d/overhead.py) | Vertical tracking camera with a signed lead and radius-cached visibility. |
| [`pacing`](../giz3d/pacing.py) | Emit ARM frame pacing for clocks in milliseconds, independent of physics. |
| [`panels`](../giz3d/panels.py) | Small fixed-grid text overlay for GLES 1.0. Emit once, draw only on demand. |
| [`panorama`](../giz3d/panorama.py) | Offline lathe to quad-strip projection. The sampler clamps S, repeats T. |
| [`particle_tail`](../giz3d/particle_tail.py) | Bake constant-velocity sprite offsets around separately animated emitters. |
| [`particles`](../giz3d/particles.py) | Offline particle streams, indexed emitter masks and ballistic flashes. |
| [`preview_ce`](../giz3d/preview_ce.py) | Development-only smoke test of giz3d.scene.build, not a general emulator. |
| [`project`](../giz3d/project.py) | Project bootstrap and reproducible export. Does not read external assets. |
| [`rail`](../giz3d/rail.py) | Sector lists for fixed camera paths. Positions are signed XYZ shorts. |
| [`rigid_batch`](../giz3d/rigid_batch.py) | Combine indexed opaque parts sharing a material and a rigid transform. |
| [`rigid_static`](../giz3d/rigid_static.py) | Bake Y-rotated copies into one indexed draw, keeping the original moving path. |
| [`root_join`](../giz3d/root_join.py) | Offline registration for crossed alpha cutouts with a solid lower stem. |
| [`scene`](../giz3d/scene.py) | Small indexed RGB mesh and fixed-point CE scene host, without external assets. |
| [`seams`](../giz3d/seams.py) | Reindex reduced meshes without crossing a material boundary. |
| [`shoreline`](../giz3d/shoreline.py) | Offline cutout surfaces and sparse XZ contacts for fixed-function renderers. |
| [`shadow`](../giz3d/shadow.py) | Bake a soft RGBA8 footprint from Y-up meshes with configurable projection, blur and opacity. |
| [`smooth`](../giz3d/smooth.py) | Q16 camera tracks, open Catmull-Rom splines and length-based segment timing. |
| [`spatial`](../giz3d/spatial.py) | Offline compiler for two indexed streams and an ARM fixed-point visibility pass. |
| [`strip_lod`](../giz3d/strip_lod.py) | Offline U16 triangle-strip indices for tiled backdrops and other ribbons. |
| [`support`](../giz3d/support.py) and [`support_arm`](../giz3d/support_arm.py) | [Four-point vehicle support](#four-point-vehicle-support) over a base terrain. |
| [`support_points`](../giz3d/support_points.py) | Offline extremal source vertices for preserving small parts during LOD. |
| [`surface_atlas`](../giz3d/surface_atlas.py) | One fixed-function material for many articulated meshes. UVs shared between poses. |
| [`system_ce`](../giz3d/system_ce.py) | Gizmondo shell and storage events, ARMv4T. SDK SysMessages and GPS. |
| [`terrain_arm`](../giz3d/terrain_arm.py) | ARMv4T reader for terrain_camera.ProbeSet. No mesh pointers or scene globals. |
| [`terrain_camera`](../giz3d/terrain_camera.py) | Follow-camera clearance on a triangular heightfield. |
| [`texture_arm`](../giz3d/texture_arm.py) | ARMv4T code generation for mutable coverage maps and shared RGB565 pages. |
| [`texture_pages`](../giz3d/texture_pages.py) | Offline resource budget and ARM page pool for fixed-function renderers. |
| [`tier_engine`](../giz3d/tier_engine.py) | One to five tiers. Input lists are near first. ARM reads far first. |
| [`tile_frustum`](../giz3d/tile_frustum.py) | Conservative AABB-plane support, four vertices per static ground page. |
| [`top_plans`](../giz3d/top_plans.py) | Pack a conservative orthographic cell rejection tag in an aligned plan reference. |
| [`vertex_layout`](../giz3d/vertex_layout.py) | Offline material and spatial ordering. Never split a deformable range. |
| [`visibility_core`](../giz3d/visibility_core.py) | Offline geometry only. World units, row-vector input, positive camera depth. |
| [`wart3`](../giz3d/wart3.py) | WART3.00 packages with independent, little-endian 128 KiB RefPack blocks. |
| [`wart_arm`](../giz3d/wart_arm.py) | Compiled WART3.00 directory and ARMv4T RefPack decoder. |
| [`weld`](../giz3d/weld.py) | Exact indexed vertex reuse with independent deformation domains. |
| [`wince`](../giz3d/wince.py) | Reusable WinCE 4.2 + GLES 1 launch and shutdown for the handheld. |

## Test modules

- [test_animation](../giz3d/test_animation.py)
- [test_baking](../giz3d/test_baking.py)
- [test_audio](../giz3d/test_audio.py)
- [test_budget24](../giz3d/test_budget24.py)
- [test_contact](../giz3d/test_contact.py)
- [test_core](../giz3d/test_core.py)
- [test_diffuse](../giz3d/test_diffuse.py)
- [test_directshow](../giz3d/test_directshow.py)
- [test_discovery](../giz3d/test_discovery.py)
- [test_distribution](../giz3d/test_distribution.py)
- [test_elevated](../giz3d/test_elevated.py)
- [test_flash](../giz3d/test_flash.py)
- [test_geometry](../giz3d/test_geometry.py)
- [test_giz_audio](../giz3d/test_giz_audio.py)
- [test_key_chord](../giz3d/test_key_chord.py)
- [test_layers](../giz3d/test_layers.py)
- [test_listener_arm](../giz3d/test_listener_arm.py)
- [test_loading](../giz3d/test_loading.py)
- [test_menu_assets](../giz3d/test_menu_assets.py)
- [test_order16](../giz3d/test_order16.py)
- [test_panorama](../giz3d/test_panorama.py)
- [test_particle_tail](../giz3d/test_particle_tail.py)
- [test_project](../giz3d/test_project.py)
- [test_render](../giz3d/test_render.py)
- [test_shoreline](../giz3d/test_shoreline.py)
- [test_support](../giz3d/test_support.py)
- [test_system_ce](../giz3d/test_system_ce.py)
- [test_terrain_camera](../giz3d/test_terrain_camera.py)
- [test_textures](../giz3d/test_textures.py)
- [test_visibility](../giz3d/test_visibility.py)
- [test_wart_arm](../giz3d/test_wart_arm.py)


## Fixed-point perspective

Use `depth.perspective_q16(symmetric(576, 396, 297), 28000 * ONE, shift=2)` to bake a 64-byte column-major matrix for `glLoadMatrixx`. The shift divides all four clip coordinates by four before perspective division. This trades coefficient precision for headroom in a combined fixed-point matrix. It cannot prevent overflow in an earlier model-view calculation. Use the same shift for every pass of a camera. The optional Q16 depth interval remaps near and far, including a constant interval for a background. Validate seams and depth precision on the device.

Pass `zoom_q16=round(1.68 * ONE)` to bake a uniform lens zoom. Remove the corresponding leading X/Y scale from the view matrix. Keep object scales in place. Apply the same zoom to normal, sky and depth override projections and use the narrower field of view for culling. This keeps eye-space translations smaller without adding runtime work. Check combined matrix range separately. The default is unity.

## Four-point vehicle support

Use this optional layer for a grounded vehicle near low, sloping surfaces. It adjusts the rendered body while the game retains control of blocking, movement, jumping and camera placement. Compute terrain height and slope separately. Supply static XYZ triangles with Y measured above the local ground at each vertex. Keep moving objects and stacked road decks in their own systems.

```python
from giz3d.contact import Grid
from giz3d.support import Chassis, raster, encode, decode

grid = Grid(256, 192, 4, (-512, -384))
body = Chassis(half_width=24, front=40, rear=24, reach=32)
faces = [[(-64, 0, 0), (64, 0, 0), (0, 32, 80)]]
field = raster(grid, body, faces, patch=8, quantum=2)
bank = encode(grid, body, field)
assert (decode(grid, bank) == field).all()
samples = [field[grid.cell(x, z)] for x, z in body.contacts(0)]
lift, pitch, roll = body.pose(*samples)
```

The centre sets a lower bound for lift. The rear and the two front points determine pitch and roll. Host yaw is in radians, with zero facing +Z and a positive turn toward +X. Output angles are in degrees. The rasterizer clips triangles to the reachable height range, rejects vertical faces and keeps the highest eligible band per cell. Set `patch` in world units to account for clearance between the model and the blocking footprint. Use zero for point contacts. A nonzero patch adds edge smoothing at build time.

For ARMv4T, use whole 16 × 16 tiles with a power-of-two width in tiles and a power-of-two cell size. Store the encoded field at a halfword-aligned address. Generate `support_arm.transform(emit, call, add, grid, body, prefix="car")` inside the vehicle matrix after yaw and the ground shadow. Each emitted block needs a distinct label prefix. Skip it in flight. Supply integer X and Z relative to the grid origin in r0 and r1, a heading from 0 to 255 in r2 and the field address in r3. The block uses r0–r3, r9, r10, r12 and lr. The allocator must provide writable scratch storage. Follow the normal GLES calling convention and restore the vehicle matrix after drawing.

An out-of-bounds centre skips the transform. Individual out-of-bounds samples contribute zero. A tile flag skips all four lookups far from support. A raised pose adds one translation and up to two rotations, with no extra geometry submissions. Heading offsets and both angle tables are generated on the host. A single height layer cannot resolve an overpass and the road below it at the same time.

### Sharing a pose with the camera

Use `pose = support_arm.sample(emit, add, grid, body, prefix="car")` with the same registers as `transform`. One query stores the lift and two slope differences in writable memory. Pass `highest=True` to `Chassis` to lift the body to its highest contact. The default retains the weighted lift.

Emit `pose.follow(emit, call)` after view rotation, before pushing the world matrix. Feed the adjusted world Y translation to the visibility tests too. Emit `pose.apply(emit, call)` after drawing the ground shadow inside the vehicle matrix. Skip both uses if sampling was skipped this frame. A zero lift makes the stored slopes invalid. Use the existing `transform` entry point when only the model needs the pose.

## Moving through a trigger

[contact_arm.segment_box](../giz3d/contact_arm.py) emits a strict local XZ segment test. Use it after rejecting distant objects and checking height. Load the previous local X and Z in r0 and r12, the new pair in r3 and lr. The fragment consumes all four registers. It falls through when the segment enters the open box and branches to `miss` on a miss or a tangent.

Pass positive ARM immediate half-extents to `segment_box(half_x, half_z, miss)`. Limit coordinates and extents to a magnitude of 16383 for signed products. The caller tracks relative motion, invalidates history on discontinuities and chooses how to handle a hit.

## Iris transition

[iris_arm.Iris](../giz3d/iris_arm.py) uses a zero-initialized, word-aligned r8-relative countdown. Choose `Iris(slot=offset, steps=32)` for 32 simulation ticks per half. At setup, call `upload(call, add, texture, size, alpha)` with a square A8 mask, transparent centre and opaque borders. Store the bytes from `coords(half_u, half_v, cutoff)` using the asset allocator. The half-spans select the part of the mask visible at full opening. Below the cutoff all vertices sample the opaque corner.

Emit `begin()` once to close the iris. During an active transition load the nonzero countdown into r0 and emit `advance(skip)` once per fixed update. Only the step reaching full black falls through to the scene change. The countdown waits there until a draw acknowledges it. Zero means idle.

Call `draw(emit, call, texture, rect, uv, prefix)` in the HUD pass with a unique prefix, a full-screen four-vertex XYZ strip in Q16 and the UV table address. Disable depth, texturing and blending first, with vertex and colour arrays enabled. An active draw emits one strip and leaves the model-view matrix at identity, colour white, blending and texturing off, and the colour array enabled. Reset vertex pointers before another draw.
