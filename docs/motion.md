# Movement and contacts in Giz3D 0.2.47

Use the high-level Game API. Each opt-in component emits ARM code at compile time. The compiler allocates the state after the game extension, publishes offsets in game.json and restores the entire block on Stop. Existing games can omit both options.

## First person

```python
from giz3d import Character, FirstPersonCamera, Game, Track, WalkMotion

floor = Track.box((48,.2,48), (35,80,40), position=(0,-.1,0))
player = Character(speed=4.8, turn_rate=85)
game = Game(motion=WalkMotion(stride=3.2, turn_smoothing=3, walk_smoothing=3))
game.add(floor, player, FirstPersonCamera(player, height=1.62, zoom=1.15))
game.build("Walk")
```

Stride is the distance in metres per two steps. The gait advances with actual travel after wall resolution. The head and held mesh use different amplitudes. Rotation ramps up and settles when input stops. Each smoothing setting from 1 to 5 applies roughly 1/2 to 1/32 of the remaining error per 10 ms tick. Larger numbers respond more slowly. WalkMotion limits thrust to 13 m/s² and braking to 18 m/s² by default. Override acceleration and braking in the range 1 to 50. Backpedalling uses 75% of the forward speed. Releasing the direction pad adds angular damping for fine aim. The arms continue to settle after the view comes to rest. The view tracks fractional heading while the movement and shot tables retain 256 bins. A shoot trigger enables recoil. Give the camera a view_model to see the hands move. WalkMotion adds 44 state bytes and a 512-byte stride table.

## Driving

```python
from giz3d import ChaseCamera, DriveMotion, Game, Mesh, Track, Vehicle

floor = Track.box((48,.2,48), (72,58,43), position=(0,-.1,0))
car = Vehicle(Mesh.box((1.9,1.3,4), (120,141,147)), position=(0,.65,0),
              max_speed=85, acceleration=8.65, turn_rate=91, grip=.58, radius=2.15)
game = Game(motion=DriveMotion(wheelbase=2.88, radius=.38, braking=9.0, coast=1.35))
game.add(floor, car, ChaseCamera(car))
game.build("Drive")
```

Play applies throttle. Down brakes and then selects reverse after a short dwell. Releasing both pedals allows coasting. Engine force ramps up under power and falls with speed. Coasting resistance rises with speed. An uphill grade reduces forward acceleration. A separate tyre response projects velocity into the new body axes and limits lateral correction according to grip. Higher grip shortens slides. Steering authority peaks at 6.25 m/s and decreases with speed along two linear segments. This keeps fast turns wide enough to allow controlled sliding. The lateral correction limit at grip .58 is about 10 m/s². Rolling resistance separately dissipates residual slip. Grid walls reflect one quarter of the blocked velocity component before the next tyre update.

Speed is in km/h, acceleration and braking in m/s², turn rate in degrees/s, wheelbase and wheel radius in metres. The Vehicle radius sets collision clearance independently. DriveMotion adds 84 state bytes. Without a grade, it supplies a flat 16 KiB height table. For terrain, supply Game(grade=Grade(points), motion=...) with ordered (z, height) pairs and build matching road geometry. Two axle samples drive spring compression and pitch. The centre slope projected across the wheel track sets the bank of the body and running gear when traversing a hill sideways. This is a local approximation on a one-dimensional height field. The model limits downward acceleration, caps upward travel at 1 m and reduces steering while unloaded. A chase lag changes the actual culling heading. Camera roll stays separate from body roll.

For separate wheels, pass axle as a mesh containing the left and right wheels centred on a common X axis through the origin. The engine draws it at both axles and spins it using signed travel. Wheels follow the chassis pitch when the car becomes airborne. Pitch decays gradually above the crest. Pass shadow as an optional ground patch that stays aligned to the slope. Build the body without those parts and use a ground-level origin. See Iron Oval for the textured setup.

## Kinematic contacts and game interactions

```python
from giz3d import PathContacts

# Add before building the driving example. Two identical samples make a fixed body.
barrier = [(0, -8, 0, 0)] * 2
game.contacts = PathContacts((barrier,), distance=2.5, recovery=55)
```

Provide one to eight looping paths. Each contains 2 to 4096 samples in a power of two, at 50 Hz. Each sample stores x, z, OpenGL yaw in degrees and height in metres. Consecutive samples including the wrap must stay within two metres. Each path costs 16 bytes per sample and one wrap record. All paths share 48 state bytes and a recovery timer in 10 ms ticks.

The engine handles closing-speed tests, contact position, yaw reaction, recoil and recovery. Collision geometry uses centre distance in XZ. Height is visual. Paths are kinematic and can intersect one another. At high speed with a small contact radius, discrete tests can miss a crossing. Use BoxCollider for solid static geometry. Use Trigger with enter or shoot for pickups or target interactions.

Optional extension.on_contact(image, contact) emits code to run at impact. Incoming r1 contains the signed forward speed before contact in Q16 metres per tick. The contact fields index, timer, point, strength and kick are byte offsets from r8. The point holds three GL fixed-point coordinates. Strength is a bounded projection weighted by separation. The extension decides the game consequences. Preserve r8 through r11. During world rendering, call image.contacts.transform(image, call, index) once per path inside a pushed model matrix before drawing the corresponding mesh. The contact component supplies no artwork. Iron Oval uses ArenaDrivers for its active opponents. PathContacts remains available for scripted traffic.

## Weight and response

Spring(mass, stiffness, damping) generates a damped follower with a semi-implicit Euler step at 100 Hz. Coefficients are quantized on the host. Use a natural angular frequency between 5 and 40 rad/s and a damping ratio between 0.5 and 1.25. Higher damping reduces overshoot. For example, WalkMotion(arms=Spring(4,1100,94), head_bob=.14) leaves most gait motion in the arms. Set head_bob to zero for a level head on flat terrain. Weapon lag and acceleration response use separate velocity states.

DriveMotion accepts a vehicle mass in kg from 400 to 4000, default 1450. For a fixed engine the nominal Vehicle.acceleration is specified at 1450 kg. Body roll, pitch and grade response have independent spring states. Pass a custom body Spring to change the stock tuning. PathContacts accepts masses in path order and body_motion=True to bake lateral and longitudinal load transfer at four bytes per sample. Equal masses split the response evenly. A heavier opponent causes more recoil and loses less ground. This baked load option applies only to sampled paths.

## Verification

Run bash tests/check.sh. The motion tests use independent, minimal scenes. The cadence test compares equal simulated durations at 20 and 25 fps under held input. The fixed step is 10 ms with at most ten catch-up ticks per frame. Events are sampled at frame boundaries. Different input sampling or a long stall can still change a replay.


## Shouldered movement

WalkMotion accepts aim_offset, a word-aligned byte offset into the game extension state. Supply a Q16 weight from 0 to 65536. The held control eases the target speed and turn rate down to half. The Cold Relay template uses offset 244 and the L + R chord. The same weight positions the rifle and flash without changing projection or hit radius. Omit aim_offset for standard handling.


## Strafing with inertia

Pass `strafe_key=16` to WalkMotion to assign Shift as a strafe modifier. Left and Right produce a lateral velocity while the key is held. Forward and backward motion still work. The lateral target is 3.125 m/s, with exponential acceleration and deceleration. Lateral input reduces forward thrust by a quarter before aim weighting. A spring follows lateral velocity to offset the hands and bank the camera. Release Shift to resume turning. The turn response has a short settling tail. This option adds 12 bytes of live state.

## Independent shoulders and stance

```python
from giz3d.motion import WalkMotion
from giz3d.wince import GizKeys

motion = WalkMotion(strafe_keys=(GizKeys.LEFT_SHOULDER, GizKeys.RIGHT_SHOULDER),
                    stance_keys=(GizKeys.FORWARD, GizKeys.REWIND))
```

Choose either strafe_key or strafe_keys. The pair adds 12 bytes and allows simultaneous steering and lateral movement. Cold Relay uses both shoulders together to aim. The Gizmondo Developers Guide v1.5, section 2.6, page 9 maps L to Tab (9), R to Escape (27), Forward to left Shift (normalized to 16) and Rewind to Space (32). Binding Escape in WalkMotion reserves it during gameplay. The system overlay still handles Back.

The optional stance pair adds 16 bytes. At 100 Hz, pressing jump once produces a roughly 0.55 m rise and 0.67 s flight. Release before jumping again. Crouch lowers the view progressively by 0.59 m and halves movement speed. Cold Relay reduces incoming hit probability by a quarter at full crouch. The horizontal collision grid and assisted vertical aiming remain in effect. Jumping cannot clear solid grid cells.

## Heavy vehicle tuning

Iron Oval uses the following player settings with a top speed of 85 km/h, acceleration of 8.45, turn rate of 100 and grip of 0.63.

```python
from giz3d.motion import DriveMotion, Spring
motion = DriveMotion(mass=1620, yaw_lag=4, slip_lag=4, braking=9.25, coast=.94,
                     throttle_lag=4, brake_rise=16, pitch_gain=1.65, camera_lag=5,
                     camera_transfer=True, roll_gain=1.85,
                     body=Spring(1620, 165000, 21300))
```

At 100 Hz each lag value n applies a fraction 1/2ⁿ of the remaining correction per step, subject to integer rounding and grip limits. Values range from 1 to 5 and default to 3. Increasing throttle_lag delays engine torque, yaw_lag slows turn-in and slip_lag prolongs lateral motion. Brake pressure builds over approximately brake_rise ticks (0 to 40, default 0 for immediate application). Releasing the pedal clears pressure. The existing throttle slot stores negative brake pressure while braking. Pitch gain scales the sprung response to longitudinal speed changes. It defaults to 1 and ranges from 0.1 to 2.

On a flat isolated track, apply Play until the first 50 ms sample above 40 km/h, then release it and hold Down through the first stop. V44 reached 40.90 km/h in 1.70 s and stopped in 5.58 m. V45 reached 40.77 km/h in 2.05 s and stopped in 7.67 m. Maximum nose dive was 2.45° and 3.35° respectively. These are simulation results. Grades, collisions and steering affect the result in the arena.

The camera_lag shift (1 to 5, default 4) governs how quickly the chase view follows steering. In Iron Oval the lateral spring target is multiplied by roll_gain (0.25 to 3, default 1). The optional camera_transfer flag adds one quarter of longitudinal body pitch to the view with opposite sign, capped at one degree. The existing camera rotation handles this during rendering. The car can slide or rotate before the chase view catches up.
