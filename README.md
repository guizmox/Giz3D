# Giz3D

Giz3D builds native 3D applications for the **Gizmondo**. Describe a scene in Python on a Linux workstation, bake the geometry and textures, then generate a Windows CE ARMv4T executable and matching SD and PocketHLE images. The handheld runs the compiled ARM code and uses fixed-point OpenGL ES.

| [Iron Oval](giz3d/templates/derby.py) | [Cold Relay](giz3d/templates/tactical.py) |
| --- | --- |
| ![A numbered sedan taking a front corner impact in Iron Oval](docs/derby.png) | ![A guard returning fire between freight containers in Cold Relay](docs/tactical.png) |
| Intercept three pursuing drivers. Score six hard hits in a minute. | Use cover to get past six guards in a floodlit yard. |
| [Predictive steering and impacts](docs/drivers.md) · [Body deformation](docs/deform.md) | [Guard behaviour](docs/guards.md) · [Fire and reload](docs/magazine.md) |

These are 320 × 240 frames from the compiled games in the desktop ARM preview with Mesa. [Build both demos and replay the recorded inputs](docs/showcases.md) to inspect triangle counts, draw calls and simulated ARM work. The [movement controllers](docs/motion.md) and [HOG loader](docs/hog.md) are optional engine components.

## Startup requirement

**Every game using Giz3D must display the Giz3D title card immediately after the Gizmondo Games logo.** The Giz3D card is a project requirement. Artwork approval is pending. No placeholder artwork is bundled or injected by the engine. See the [build review and boot sequence](docs/gcr.md).

## Build your first scene

The tested host is Linux x86-64 with Python 3.12. Install LLVM 17 with the ARM target and a loadable `libLLVM-17.so`, plus the DejaVu Sans Mono Bold font. The preview and integration checks also use Mesa EGL and desktop OpenGL. See the [host checks](docs/guide.md#host-checks) if a library is missing.

Run these commands from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m giz3d check
python -m giz3d init out/first
python out/first/main.py
```

Open `out/first/main.py` to change the four faces of the starter mesh. Run the last command again after each edit. The build checks that the SD and virtual disk contain identical files.

| Output in `out/first/output/` | Use |
| --- | --- |
| `FirstScene-SD.zip` | Extract at the root of a separate test card. |
| `FirstScene-PocketHLE.zip` | Extract the VHD and mount it in PocketHLE. |
| `AUTORUN.EXE`, `firstscene.s`, `layout.json` | Inspect the executable, emitted assembly and memory layout. |

Each project uses the same root executable name. Keep test cards separate. The first scene is self-contained and requires no proprietary game files.

## Start a playable game

After installation, choose either starter. Each command pair creates a standalone project and builds its SD and PocketHLE packages in the project's `output` directory.

| [Ridge Run](giz3d/templates/racing.py) | [Signal Yard](giz3d/templates/fps.py) |
| --- | --- |
| ![Car approaching the starting line](docs/racing.png) | ![Target range in the courtyard](docs/fps.png) |
| Hold Play to accelerate. Steer with Left and Right. Down brakes and reverses. Collect six gems. | Walk with Up and Down. Turn with Left and Right. Press Play for each shot. Find all six targets. |

Both images show the first frame from the ARM preview at 320 × 240. Press Square (Stop) to reset either scene.

```sh
python -m giz3d init out/race --template racing
python out/race/main.py
python -m giz3d init out/range --template fps
python out/range/main.py
```

Edit `main.py` and rebuild. The [game API guide](docs/high-level.md) covers custom objects, movement, collision, events and the rendering tradeoff. Both starters target 20 fps.

## Try the examples

![Lighthouse, 1,577 triangles in one indexed draw](docs/lighthouse.png)

```sh
python examples/lighthouse.py out/tower
python examples/check_lighthouse.py out/tower
python examples/viaduct.py out/viaduct --offset 16
```

- [Lighthouse](examples/lighthouse.py) builds a rotating island. Play toggles rotation. Left and Right set its direction. The [preview check](examples/check_lighthouse.py) runs 12 frames and writes PNG captures beside the executable.
- [Viaduct](examples/viaduct.py) generates an OBJ, a contact table and a camera trace. It tests a bridge crossing and two slopes in both directions. This example runs on the host.

## Working with the engine

- [Developer guide](docs/guide.md) covers scene generation, fixed-point units, asset formats, visibility, frame timing, device services and testing.
- [Module index](docs/modules.md) links to the implementation and test files.
- [Default profile](giz3d/profile.json) controls mesh reduction, texture detail, camera thresholds and diagnostic budgets. Run `python -m giz3d params` for the allowed ranges.

Use `python -m giz3d init out/second --shared` to follow an editable installation. The default command copies the engine into the new project, freezing that project's source version. Both commands refuse to overwrite an existing folder.

See [height-aware jumps](docs/clearance.md) and [supported landings](docs/clearance.md#supported-landings) for optional ARM collision and vehicle pitch control.

For wheels or a chassis resting against low surfaces, see [four-point vehicle support](docs/modules.md#four-point-vehicle-support). This optional transform follows the contact geometry independently of driving and jump physics.

Version 0.2.35 lets the camera and chassis share one set of support samples. The ARM generators also include [segment tests](docs/modules.md#moving-through-a-trigger) for fast motion and an [iris transition](docs/modules.md#iris-transition) with a guaranteed black frame.

## Verify a checkout

```sh
bash tests/check.sh
```

The check runs the unit suite, replays Ridge Run and Signal Yard with culling on and off, exercises visibility rules, compares standalone and shared executables, renders the lighthouse and checks both bridge crossings. Run with Python assertions enabled. [requirements.txt](requirements.txt) records the exact Python dependency versions used for the reference run.

Giz3D 0.2.42 is an experimental engine for a legacy handheld. The preview implements a subset of the generated instructions and graphics calls. Confirm frame timing, input, storage, system notifications and audio on the target hardware.
