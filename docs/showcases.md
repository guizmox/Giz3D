# Advanced Giz3D samples

Run these commands from the repository root with the dependencies in the README installed.

```sh
python -m giz3d init out/tactical --template tactical
python -m giz3d init out/derby --template derby
python out/tactical/main.py
python out/derby/main.py
PYTHONPATH=. python tests/showcases.py out
```

Use a fresh folder for each init. Extract one SD archive at a time to the root of a compatible development card. Both use AUTORUN.EXE. The PocketHLE archives each contain a fixed FAT16 VHD. The examples start in gameplay. See [release requirements](gcr.md) before distribution.

## Cold Relay

Use Up and Down to move and Left and Right to turn. Tap Play to fire. Stop resets the mission. Home pauses. Engage six guards before taking twelve hits. Use cargo stacks for cover. The shot checks horizontal alignment and walls. Elevation is assisted, with no manual vertical aim. Guards face the player from fixed positions in standing or crouched poses. They take turns testing visibility every 640 ms within 20 metres. The two raised walkways overlook a lower service lane.

Guards fall over 600 ms and roll onto one shoulder. The body remains until restart. A short red burst marks the hit. The result screen waits for the final fall. The sky wraps around the yard with mirrored edges.

The shared illumination atlas supplies lamp pools, halos, a flashlight and muzzle flash. World lights use additive blending with depth testing and disabled depth writes. The muzzle flash follows recoil and is composited over the rifle. The split geometry follows the ramps. These effects do not cast real-time shadows.

## Iron Oval

Hold Play to accelerate. Down brakes and reverses. Left and Right steer. Stop restarts and Home pauses. Land six closing impacts driving forward at 6.25 m/s or more before 60 seconds expire. Turn across the other cars' paths to intercept them. Slower touches also produce a reaction without scoring.

Three vehicles follow sampled routes. The player has acceleration, grip and reverse steering. Inside a 3.35 m radius, the relative velocity projected onto the separation vector controls contact. Receding cars are ignored. Scoring also requires a projected closing value of at least 3072 in the fixed-point calculation. A decaying impulse moves the player before wall testing. The other car briefly shifts and yaws during a shared 550 ms cooldown. Sparks originate at the contact midpoint. Paired light patches approximate headlights and rear lamps on each car. Opponents stay on their routes and can overlap. There is no vehicle deformation or full rigid-body simulation.

## Motion in 0.2.39

Cold Relay uses distance-based steps, turn acceleration, head bank and delayed weapon movement. Iron Oval separates axle rotation, contact shadow, chassis motion and chase camera. The two axle samples follow the longitudinal terrain profile. Wheel unloading allows a brief airborne phase. The car loses lateral velocity gradually and its engine, brakes, coasting and reverse gear have distinct responses. Both examples opt into the [framework motion APIs](motion.md).

## Reusing the code

- Grade samples a piecewise linear height profile along Z at 1/16 m. A 16 KiB table supplies camera height and chassis inclination. Bake matching geometry separately. Collision and sight queries still use the XZ grid.
- Game.extension enables optional build-time methods. setup prepares assets, tick emits logic for the 10 ms step, look optionally adjusts the first-person camera, world submits extra geometry, view handles the weapon and hud uses the shared panel atlas. The initial bytes follow the 112-byte game state, up to 140 additional word-aligned bytes. Tick code preserves r8 (state), r9 (keys), r10 (time debt) and r11 (clock). The sample code shows the ARM calling convention.
- Soundtrack streams one music loop plus a retriggerable effects voice via waveOut. Three 512-byte buffers use 11,025 Hz unsigned mono PCM. Four samples mix per integer addition. Pause, shell handoff and shutdown manage the stream. Verify audio quality, buffering and driver support on hardware.
- The idle_voice helper selects one of three engine loops by speed. Crashes and skids temporarily take over that voice. Edit giz3d/templates/score.py for the effects. Model builders live in the corresponding example scripts and templates/workshop.py. All generation runs at build time. There is no external asset download.

## Sound sources

Cold Relay uses military percussion, brass and strings. Iron Oval uses overdriven guitars, bass and drums. The build reads the rendered mono loops from giz3d/templates/relay.u8 and iron.u8. To change the arrangements, edit tools/render_scores.py and run OMP_NUM_THREADS=1 python tools/render_scores.py from the repository root with libfluidsynth.so.3 and TimGM6mb.sf2 installed. The optional first argument overrides the SoundFont path. The instrument bank is not included. Ordinary builds need neither the synthesizer nor the bank.

## Measured workload

Each deterministic replay covers 240 swaps at a simulated 50 ms interval, using a local ARM interpreter, simulated CE calls and desktop OpenGL. The counts include HUD draws and triangle strips. Raw frame and audio dumps are written only when an output root is passed to the test.

| Replay | Draws median / p95 / max | Triangles median / p95 / max | EXE bytes |
| --- | --- | --- | --- |
| Cold Relay | 25 / 27 / 28 | 3538 / 3556 / 3576 | 722944 |
| Iron Oval | 25 / 27 / 28 | 2756 / 3176 / 3368 | 747008 |

Each scene uploads 223,914 texture bytes before the first swap and zero on subsequent sampled frames. The two advanced samples have regression limits of 59 draws and 3,800 triangles per frame. A separate synthetic test triggers all six guards in six successive frames and peaks at 3,656 triangles. They do not predict frame time. Test fill rate, transparency, pauses, physical controls and audio on a real device. The 20 fps cap is a target.

The 0.2.39 replay uses identical controls for both versions. Iron Oval restarts at 7.5 seconds to show a separate crest approach. Excluding the first swap, the interpreter recorded these dispatch steps per frame across 239 frames. The arm_steps field counts interpreter iterations, including skipped conditions and harness transitions. Host driver, audio playback and GPU execution time are outside this count.

| Scene | 0.2.38 mean | 0.2.39 mean | 0.2.39 p95 | 0.2.39 peak |
| --- | ---: | ---: | ---: | ---: |
| Cold Relay | 3713 | 4001 | 4873 | 7908 |
| Iron Oval | 4134 | 5307 | 6049 | 6154 |

The Momma 0026 garden driving comparison reports a p95 of 158,907 ARM instructions, 3,865 triangles and 64 draws. Those PocketHLE measurements describe a working workload. Counter definitions, fill cost and driver work differ from this harness. Direct subtraction cannot establish CPU headroom or a guaranteed frame rate.

## Material sources and tradeoffs

The original generated texture sheet in giz3d/templates/materials.png is an offline source. The build packs sixteen tiles into one 256 by 256 RGB565 page with inset UVs. The two samples also use a separate 128 by 128 ground texture with precomputed mip levels, a shared light atlas and the system font. The build outputs contain all runtime assets. Keep the source sheet in the repository when updating the templates.

The compact grid saves 192 KiB per demo. Static mesh clusters still use frustum tests. The handheld draws the guards from two shared models. Iron Oval uses a tapered body, separate cage bars, rims and a wagon variant. Surface wear is baked. The dust effect uses camera-space light patches, so it only approximates wheel spray.
