# Building a game with Giz3D 0.2.35

Follow the [host setup](../README.md#build-your-first-scene) first. Use the [racing](../giz3d/templates/racing.py) or [first-person](../giz3d/templates/fps.py) starter for a playable level. For a minimal experiment save the following as `drive.py` and run `python drive.py` from the checkout.

```python
from giz3d import Game, Vehicle, Track, ChaseCamera, Object3D, Trigger

game = Game(target_fps=20)
track = Track.box((128, .2, 128), (74, 95, 78), position=(0, -.1, 0))
car = Vehicle.box((1.8, 1, 3), (255, 87, 30))
car.max_speed = 80
car.acceleration = 8.5
car.grip = .85
camera = ChaseCamera(car, distance=6, height=2)
wall = Object3D.box((10, 3, 1), (175, 165, 135), position=(0, 1.5, -24), solid=True)
gem = Object3D.box((1, 1, 1), (255, 195, 40), position=(0, 1, -12))
game.add(track, car, camera, wall, Trigger(gem, radius=2))
game.build("MyRacingGame")
```

Hold Play and watch the progress bar as the car passes the gold cube. Down brakes and then reverses. Turn with Left and Right while moving. Square (Stop) restores the initial state. The chase camera has a fixed offset and pitch. Keep tall scenery clear of its path to prevent clipping.

## Switch to a first-person view

Keep the track, wall and gem. Replace the last two lines with the following code.

```python
from giz3d import Character, FirstPersonCamera

player = Character(speed=5, turn_rate=100)
game.add(track, wall, player, FirstPersonCamera(player, height=1.65))
game.add(Trigger(gem, radius=1, event="shoot"))
game.build("MyRange")
```

Use Up and Down to walk, Left and Right to turn, and Play to fire once per press. A shot traces the horizontal facing direction in 0.125 m steps until a wall or the nearest active target. Height is ignored. Place targets near eye level. Supply an optional camera-local Mesh as `view_model` to draw a foreground prop. The [starter artwork](../giz3d/starter_assets.py) includes an example.

## Bring your own models

Replace the track and car constructors before creating the camera. The model origin is the pivot. Put the car's origin between its wheels on the ground, with its nose facing negative Z.

```python
track = Track.load("circuit.obj", color=(85, 90, 99))
car = Vehicle.load("car.obj", scale=.01, color=(225, 76, 35))
```

The example assumes a circuit in meters and a car in centimeters. The OBJ reader accepts positions and triangles or convex polygon faces. It ignores materials, normals and UVs. Triangulate concave faces before export. The game API uses face colors and quantizes vertices to 1/64 m. See the UV example below for procedural meshes. Use the [lower-level guide](guide.md) for textured assets and specialized rendering.

## Scene rules

- Add one controllable actor, its matching camera and at least one visible static object. Scene.add and Game.add accept several objects. Use meters, Y up, degrees clockwise from negative Z and RGB values from 0 to 255.
- Vehicle speed limits use km/h (1–180), acceleration uses m/s² (0.2–80), and grip ranges from 0.1 to 1. Lower grip preserves more of the previous movement vector. Character speed uses m/s (0.1–16). Turn rates use degrees per second (1–360).
- Movement stays at spawn height unless a Grade is supplied. The 128 × 128 m play area is centered on the origin. A 512 × 512 grid uses 256 KiB. Each cell covers 0.25 m per side. The outer guard is at least 0.5 m wide. Decoration can extend beyond the playable area.
- Track geometry is visual. Use `Object3D(..., solid=True)` for a single world-aligned XZ bounding box or add `BoxCollider(x_min, z_min, x_max, z_max)` volumes. Split curved barriers into short sections. The compiler expands movement bounds by actor radius. Sight lines use the original wall footprint rounded out to grid cells.
- Each trigger owns a separate non-solid marker. Add only its trigger to the scene. The default enter event tests the actor center. Up to 63 non-overlapping zones can hide their markers and advance the HUD once each. Arbitrary Python callbacks, terrain following and vertical aiming are outside this API.

## Export and measure

Game.build writes to `out/<name>` by default. Names accept letters A–Z, digits, hyphens and underscores, in either case. The starters explicitly select their own output folders. Use the SD ZIP or mount the extracted PocketHLE VHD. The assembly, layout.json and game.json expose emitted instructions, addresses and state field offsets for debugging.

Simulation integrates 10 ms ticks with a 100 ms catch-up limit. A gap above 500 ms is discarded to avoid jumps after suspension. Rendering uses the requested frame interval (10–60 fps). At 20 fps the total budget is 50 ms, including swap. Slow frames can exceed this budget.

Run `bash tests/check.sh` for both recorded input sequences. The ARM preview compared 190 race frames and 162 range frames at 50 ms intervals. Every image matched its reference with culling disabled and all six events fired in each run.

| Scene | Culling | Mean triangles submitted | Mean draw calls |
| --- | --- | ---: | ---: |
| Ridge Run | On | 3,469 | 27.3 |
| Ridge Run | Off | 5,488 | 7.6 |
| Signal Yard | On | 3,356 | 24.6 |
| Signal Yard | Off | 4,130 | 8.5 |

The default horizontal frustum test rejects static groups but adds draw calls. Set `game.culling = False` before building to batch all static geometry in one draw. Compare both builds on hardware before choosing a setting. These counts measure submitted work in the desktop harness. They do not predict device frame rate.

## Textured meshes in 0.2.37

A game can share one opaque RGB565 texture page across its world, actor, triggers and first-person model. Pass one UV pair per triangle corner in the same order as the positions. Each vertex stores a short position, color and two Q16 coordinates. Deduplication preserves UV seams. Use white to keep the original texel color, or tint the surface with a darker face color.

```python
import numpy as np
from giz3d import Mesh, Object3D, Game, Character, FirstPersonCamera
from giz3d.rgb_page import Page

pixels = np.full((128,128,3), 190, dtype=np.uint8)
pixels[::8] = 100
page = Page.from_rgb(pixels)
mesh = Mesh([[(-2,0,-4), (2,0,-4), (0,3,-4)]],
            [(255,255,255)], [[(0,1), (1,1), (.5,0)]])
player = Character()
game = Game(atlas=page, grid_size=256)
game.add(Object3D(mesh), player, FirstPersonCamera(player))
game.build("UVTest")
```

All meshes in an atlas game must provide UVs. The default untextured path keeps 12-byte vertices. Textured vertices use 20 bytes. Atlas coordinates use the supplied row order with v=0 at the first row. Keep UVs inside tile edges to avoid linear filtering across materials. The low-level Page.upload option mipmaps=True builds a full chain for repeating surfaces. Avoid applying it directly to adjacent unrelated atlas tiles.

Use grid_size=256 for a 64 by 64 metre play area at the same quarter-metre resolution as the 512-cell default. The smaller grid uses 64 KiB. Trigger(..., face_player=True) rotates a marker with its local +Z axis toward the player using a shared 4 KiB bearing table with bins scaled to distance. This overrides marker yaw. The XZ location remains fixed unless a controller moves it.

## Optional effects in 0.2.38

FirstPersonCamera accepts zoom from 1.0 to 1.5. Both frustum axes scale together. The original culling range stays conservative. Cold Relay uses 1.15.

The native generator calls extension.marker_pose(image, call, index, trigger) for facing markers when available. It supplies the local translation and bearing in r0. The hook owns rotation and the post-hit pose. Without it, hit markers disappear as before. The after_view hook runs with the weapon transform active. The vehicle impulse hook receives Q16 displacement in r0 and r1 after tyre grip, before wall resolution.

Burst in giz3d/burst.py bakes up to 64 particles for at most 32 frames. Each particle takes 36 bytes per frame and six bytes of shared index storage. Pass elapsed 10 ms ticks in r0, with textures off and the model matrix at the impact point. The draw uses r9 as scratch and skips expired effects. The fixed 50 ms samples follow simulation time.

## Adding behaviour

Start with [motion](motion.md) for movement and weight. Add [ArenaDrivers](drivers.md) to a driving game with an open arena. Use [staged geometry](deform.md) for impact damage. In a first-person game, attach [GuardAI](guards.md) to moving targets and a [Magazine](magazine.md) for sustained fire. Each controller emits native code only when selected. The [showcases](showcases.md) include recorded inputs and measurements.
