# Giz3D developer guide

[Quick start](../README.md) · [Module index](modules.md) · [Example scene](../examples/lighthouse.py)

## Host checks

Use a 64-bit Linux host and Python 3.12. To reproduce the tested setup, create a virtual environment and run the following from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
python -c "from giz3d.armv4t import assemble"
python -c "from PIL import ImageFont; ImageFont.truetype('DejaVuSansMono-Bold.ttf', 12)"
python -c "from ctypes import CDLL; CDLL('libEGL.so.1'); CDLL('libGL.so.1')"
```

The assembler loads LLVM through the C API and targets ARMv4T. Check that the host dynamic linker can locate `libLLVM-17.so` and that the library exports the ARM target and assembly parser. The first import initializes those symbols. The font supplies glyphs for device panels. The last check covers the optional desktop preview libraries.

## From Python to ARM

Start with `python -m giz3d init out/first`. Read the generated `main.py` next to [scene.py](../giz3d/scene.py). There are three separate stages.

1. Python builds arrays on the host. A `ColorMesh` packs positions, colors and indices.
2. The linker evaluates the setup and draw callbacks during layout passes. Calls through `call` emit native calls. Strings passed to `image.emit` contain ARM assembly. Keep both callbacks deterministic because the linker may evaluate them repeatedly.
3. On the device, the generated executable pumps window messages, reads the clock, clears the frame, resets the model-view matrix, draws, swaps buffers and sleeps for the remaining frame interval.

Changing a Python variable in the draw callback changes the generated program at build time. For movement during play, store state in registers or a data block and emit instructions that update it. The lighthouse uses r8 for its angle, r9 for direction and r10 for the previous tick. The host puts the current time in milliseconds in r11.

### A complete scene

Save this as `triangle.py` and run `python triangle.py` in the active environment.

```python
from giz3d.project import export
from giz3d.scene import ColorMesh, ONE, build

triangle = ColorMesh.from_faces(
    [[(-240, -150, 0), (240, -150, 0), (0, 210, 0)]],
    [(76, 195, 175)],
)

def draw(image, call, context):
    call("glTranslatex", 0, 0, -900 * ONE)
    triangle.draw(image, call)

export("out/triangle", "Triangle", build("Triangle", draw, interval=50))
```

The camera looks down negative Z. Positive Y points up. Mesh coordinates are rounded to signed 16-bit integers. Each RGB channel is in the range 0–255. Vertices share an index only when both the position and color match. Each packed vertex uses 12 bytes, and each index uses two. Split a mesh if it exceeds 65,536 distinct vertices.

Fixed-point transforms use `ONE = 65536`. For example, 90 degrees is `90 * ONE`. The default lens is `(256, 160, 120, 12000)` in near distance, half-width, half-height and far distance order. The default viewport is 320 × 240.

### Projects and exports

The default initializer copies engine modules and JSON data into your project. This works with just the generated requirements and the system dependencies. A shared project imports the package installed in the active Python environment. A copied local package takes precedence over that installation. Keep one strategy per project.

`project.export(directory, name, result)` accepts the result of `scene.build`. Use a simple name made from ASCII letters, numbers, underscores and hyphens. The export validates the FAT16 virtual disk against the SD archive. It also writes the assembly and a memory layout for inspection. Running the build again replaces those outputs.

For an existing engine14-based project, migrate a copy. Change Python imports to `giz3d`, use `GIZ3D_PROFILE` and rebuild all generated files. Check any use of file paths, shell commands or embedded build scripts separately. The repository contains the standalone engine, with game-specific logic left in the application.

## Assets and profiles

```sh
python -m giz3d params
mkdir -p out
cp giz3d/profile.json out/project.json
python -m giz3d check out/project.json
GIZ3D_PROFILE=out/project.json python -m giz3d demo out/beacon
```

The package reads the profile at import. Set the variable before starting Python. The JSON must include every section and key from [profile.json](../giz3d/profile.json). Validation checks numeric types, bounds, array lengths, decreasing triangle counts, separated distance bands and ordered camera thresholds.

### Mesh conversion

`python -m giz3d obj model.obj out/model` reads positions and triangular faces. Supply positive, one-based indices. UV and normal references are ignored. Triangulate the input first. Keep the model inside the default barrier grid, with X in [−16384, 16384) and Z in [−16384, 24576). The converter also limits the absolute coordinate magnitude to 32767.

The beacon demo and OBJ command use the same conversion path. The default triangle targets are 424, 312, 210 and 112. Protecting too many vertices can prevent reduction. Inspect the exported OBJ files for silhouettes, degenerate faces and contact points.

| File | Contents |
| --- | --- |
| `layout.json` | Active profile and per-level vertex and index offsets in bytes. |
| `mesh.bin` | Little-endian XYZ int16 triples followed by uint16 triangle indices for each level. |
| `lod0.obj` through `lod3.obj` | Quantized geometry for visual inspection, nearest level first. |
| `tiers.bin` | Distance selection records, including hysteresis. |
| `camera.bin` | Two packed obstruction layers, partial and tall. |
| `lights.rgb565` | Packed light falloff texture. |

These files are inputs to a custom renderer. The starter scene embeds its own geometry. To use the converted data, read the offsets from the layout and supply the appropriate buffers to your draw code.

### Textures and lighting

`python -m giz3d surface tile.png out/tile.png` adjusts local contrast and slope shading while preserving image dimensions and alpha. The filter samples periodically. Use individual repeating tiles as inputs to prevent unrelated atlas regions from bleeding together.

Use [materials](../giz3d/materials.py) to extend cutout colors before atlas packing. Bake static lighting with [diffuse](../giz3d/diffuse.py) and keep UV splits, hard edges and differing vertex colors when merging. Use [texture_pages](../giz3d/texture_pages.py) to track resident pages. Invalidate residency if the graphics context is replaced.

### Animation, particles and camera

Prepare pose banks with [animation](../giz3d/animation.py). For a character on sloping ground, pass an array shaped `vertices × frames × 3` in world coordinates to `clear_surface`. Its height callback receives X and Z arrays and returns a matching height array. The function raises each intersecting pose as a unit and preserves airborne poses. Allow for rounding before packing.

[particle_tail](../giz3d/particle_tail.py) precomputes the final motion of a stopped emitter. Preserve the last emission position when the parent moves away. [shoreline](../giz3d/shoreline.py) helps identify water edges. Your application still needs to check whether the actor is on a bridge or airborne.

The [viaduct example](../examples/viaduct.py) separates drivable masks, chassis support and camera clearance. Try offsets from −40 through 40. Compare `terrain_map.obj` and `terrain_map.mtl` with `route.csv`. The CSV includes minimum lift, actual lift and clearance at the eye and lower edge. The build also writes `scene.npz` and `contacts.bin`. It checks 304 positions per direction, including 96 on the deck.

## Rendering and timing

Start with conservative object bounds that include all visible poses. A shared placement can reference one geometry and contact record when two source placements truly coincide. Keep independently animated objects separate. Verify culling against a second render with wider bounds, matching camera position, simulation time and input.

The scene host defaults to 33 ms. Set `interval=50` for a 20 Hz target. If rendering exceeds the interval, the host skips the sleep. Use the timing helpers in [pacing](../giz3d/pacing.py) when implementing adaptive detail. Keep simulation time independent of the number of frames drawn.

Run `python -m giz3d budget out/*/output/*metrics.csv` to check the [showcase replays](showcases.md). Each CSV reports frame submissions, texture traffic and the simulated ARM step distribution after startup. These counts do not measure elapsed time.

The budget command also accepts logs supplied by the application. Each `VIEW` record contains an integer identifier, draw count and triangle count. Include a texture byte record and a completion marker.

```text
Texture bytes 3000000
VIEW 0 64 3750
VIEW 1 57 3412
Tour OK
```

Run `python -m giz3d budget run.log`. The command compares peak counts with the selected profile and exits unsuccessfully for incomplete or over-budget logs. These are diagnostic thresholds. Collect actual frame times on hardware before drawing conclusions about throughput.

## Windows CE integration

- [System services](../giz3d/system_ce.py) handle shell messages and device events. Defer driver changes to safe frame boundaries. Test loss of focus, Home, battery alerts, card removal, reinsertion and exit.
- [Data discovery](../giz3d/discovery.py) locates read-only application data by marker. Validate the selected archive before resuming I/O. Applications with streams must close and reopen their own handles when storage changes.
- [FlashPair](../giz3d/flash.py) alternates two internal Flash Disk records. Choose a product identifier, short title, four-byte signature and a fixed payload size. Validate payload contents as well as the checksum. Test missing and damaged records and interrupted writes.
- [PCM helpers](../giz3d/audio.py), [ARM mixing](../giz3d/audio_arm.py) and [MAS1 streaming](../giz3d/mas_stream.py) are separate building blocks. Set voice limits and reserve enough mix headroom. Check pause, end of track and failed file opens.
- [DirectShow](../giz3d/directshow.py) provides optional video support. Provide an exit path when playback is unavailable.

## Validation

Run `bash tests/check.sh` from the checkout. The script creates and removes a unique working directory. The preview is intended for trusted Giz3D builds and implements a subset of ARM, OpenGL and Windows CE behavior. It cannot certify hardware performance or application compliance.

For a distributable Python wheel, run `python -m pip wheel --no-deps . -w dist`. Install the wheel in a separate environment and run `python -m giz3d init out/check --shared` from outside the source tree to exercise the installed package.

## Offline animation, paths and shadows

These Python helpers prepare assets on the build machine. They add no per-frame processing to the device.

- `giz3d.animation.skeleton` accepts a rotation track per joint. Use an array of shape (frames, 3) for Euler radians applied to the bind basis, or (frames, 3, 3) for a complete local basis in the parent frame. Supply translation separately. Both forms can coexist in one hierarchy. List parents before children.
- `giz3d.smooth.segment_times` returns normalized times for each spline knot. Use these to give longer segments more time. The parameter still varies linearly inside a segment. Set `include_end=False` only for paths authored with half-open sampling.
- `giz3d.shadow.projected_shadow` produces an RGBA8 image for a ground quad. Supply a list of vertex and triangle arrays. Each layer specifies lateral offsets per unit of height, blur in bake pixels and opacity. The caller chooses placement and rendering.

```python
import numpy as np
from giz3d.smooth import segment_times, spline
from giz3d.shadow import projected_shadow

nodes = np.array([[0., 0.], [1., 2.], [7., 2.]])
times = segment_times(nodes)
u = np.interp(np.linspace(0, 1, 60), times, np.linspace(0, 1, len(nodes)))
positions = spline(nodes, u)

mesh = ([[-1, 1, -1], [1, 1, -1], [0, 1, 1]], [[0, 1, 2]])
shadow = projected_shadow([mesh], ground=0, bounds=(-2, -2, 2, 2),
                          size=(32, 32), layers=[(0.1, -0.2, 3, 140)])
```
