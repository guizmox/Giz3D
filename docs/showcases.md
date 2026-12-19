# Giz3D 0.2.42 · Two playable examples

Install one demo per card. Extract the inner SD ZIP to the root, leaving AUTORUN.EXE beside the [product directory](hog.md). For PocketHLE, extract the VHD from the matching PocketHLE ZIP. The build compares the card and disk contents byte for byte. **Home** pauses and **Stop** restarts either game.

| Demo | SD files alongside AUTORUN.EXE | Goal |
| --- | --- | --- |
| Iron Oval | GZGA200071/IRON.HOG | Score six forward strikes in one minute. |
| Cold Relay | GZGA200070/RELAY.HOG | Clear the depot before the twelfth hit. |

Both development builds start in gameplay. They still require the Gizmondo Games logo and the approved Giz3D title card before release. See [the build review](gcr.md) and each game's gcr-report.json for outstanding checks including system overlays, volume, drivers and media handling.

## Iron Oval

Hold **Play** to accelerate, use **Left/Right** to steer and **Down** to brake and reverse. Try leaving the car parked for the first three seconds. The opponents will drive into it, but only your own attacks score. Then try turning away as the first car approaches to draw it across the other drivers.

The three [drivers](drivers.md) predict where you will be from your velocity, approach on different lines and reverse out of bad contacts. Their masses are 1,270, 1,840 and 1,460 kg. The game tests all six vehicle pairs. Off-centre impacts turn the cars. A scoring hit requires a closing speed of at least 6.25 m/s, forward speed of at least 6.25 m/s and at least 1.56 m/s of your own motion towards the contact. Damage and separation run independently of scoring.

The [suspension and handling](motion.md) model lets a car lift over a crest, lose grip and settle on landing. A hard hit can [crumple the front or rear](deform.md) in two steps. Look for bent panels, sparks, fragments and smoke. Lights and contact shadows follow the surface independently of body roll. The arena uses a longitudinal elevation profile and planar vehicle contacts. There are no rollovers, stacked cars or jumps over other vehicles. The collision footprint stays fixed when panels bend.

## Cold Relay

Use **Up/Down** to walk and **Left/Right** to turn. Tap **Play** to fire once or hold it for automatic fire. The [20-round magazine](magazine.md) reloads automatically in 1.6 seconds. Try passing behind the crates as the guards raise their rifles, then approach from a different angle. Rounds stop on walls and terrain. Vertical aiming is assisted.

Each of the six [guards](guards.md) remembers the last position where it saw you. Walls and allies interrupt its sight line. A close miss prompts it to check cover. Guards can change exits, advance diagonally, pause to aim and sometimes fire a second shot. The level provides short movement lanes. There is no global pathfinder. Every 80 ms one guard makes a decision, so each guard acts on a new observation every 480 ms. Locomotion updates every 20 ms. Walking distance drives the legs, while aiming and lowering the rifle use their own animation. A hit stops movement. The soldier falls and stays on the ground until restart.

The lamps, flashlight, contact shadows, weapon flashes and impact particles use small textured meshes. Lamp pools are baked or additive. There are no dynamic shadow maps. Off-screen guards continue simulating. In the 240-frame standard route, enabling the guard visibility test reduced mean submitted triangles from 3,460 to 2,970 with identical preview pixels.

## Reproduce the tests

Use a fresh output directory and the dependencies in the source README. Run these commands from the source root with Python assertions enabled.

```sh
python -m giz3d init out/derby --template derby
python -m giz3d init out/tactical --template tactical
python out/derby/main.py
python out/tactical/main.py
PYTHONPATH=. python tests/showcases.py out --full
python -m giz3d budget out/*/output/*metrics.csv
```

The test reads the built executable and HOG, checks the disk against the SD archive and feeds key events into the desktop ARM preview with Mesa. Each game has a 240-frame standard route, a 240-frame pressure route and a winning route. Cold Relay adds 240 frames with all guards alive. The pressure cases exercise sustained fire and a stationary car being struck before accelerating. The victory sequences in tests/win-car.json and tests/win-fps.json last 392 and 344 frames respectively. They verify the goals are reachable. They do not measure human difficulty.

## Results across 1,936 rendered frames

| Game | Peak triangles / 3,800 | Peak draws / 59 | Peak ARM steps after boot | Mapped image V41 → V42 |
| --- | ---: | ---: | ---: | ---: |
| Iron Oval | 3,241 | 37 | 15,522 | 752 → 740 KiB |
| Cold Relay | 3,526 | 46 | 13,460 | 724 → 708 KiB |

| Standard route, same input sequence | V41 mean steps | V42 mean steps | Change | V42 p95 |
| --- | ---: | ---: | ---: | ---: |
| Iron Oval | 5,539 | 7,976 | +44.0% | 8,874 |
| Cold Relay | 5,636 | 6,338 | +12.5% | 8,390 |

Counts are simulated ARM dispatches per swap after the first, including conditional instructions and preview transitions. The same controls can lead to different positions in the two versions. The change covers all game and engine changes combined. Neither the graphics driver nor physical device timing is represented. The simulation advances 50 ms per swap by design. The 20 fps target still needs a device test. The Momma audit uses a different counter and cannot establish spare CPU time by subtraction.

The mapped image is end minus base in layout.json. It includes the resident HOG but excludes the OS, driver allocations, additional texture copies and stack. Both builds upload 223,914 texture bytes at startup and zero during the measured gameplay. Three opponents need 304 bytes of live controller state and 2,856 bytes of tables. Six guards use 400 bytes of live state and a 192-byte lane table. These values are included in the mapped image.

For a hardware check, compare frame times while parked in a pile-up, cresting a rise and firing from the walkway with all six guards active. Check engine response, clipping on the handheld speaker, reload timing, pause and restart. Keep the two game cards separate.

## Customising a game

Start with the generated main.py. The optional controllers in giz3d/drivers.py, guards.py, magazine.py and motion.py contain the simulation. The templates supply scoring, feedback and models. The build packs the source materials in giz3d/templates/materials.png into a 256 × 256 RGB565 atlas. Both games also use a 128 × 128 ground texture with mip levels and a shared lighting atlas. All runtime assets are included in the HOG.

The sound mixer streams one music loop plus a retriggerable effect using three 512-byte buffers at 11,025 Hz unsigned mono. Iron Oval checks the engine loop at each new buffer, about every 46 ms. Crashes and skids temporarily take over that voice. Adjust the effects in giz3d/templates/score.py.

## Sound sources

Cold Relay uses military percussion, brass and strings. Iron Oval uses overdriven guitars, bass and drums. The build reads the rendered mono loops from giz3d/templates/relay.u8 and iron.u8. To change the arrangements, edit tools/render_scores.py and run OMP_NUM_THREADS=1 python tools/render_scores.py from the repository root with libfluidsynth.so.3 and TimGM6mb.sf2 installed. The optional first argument overrides the SoundFont path. The instrument bank is not included. Ordinary builds need neither the synthesizer nor the bank.
