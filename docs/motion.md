# Movement and contacts in Giz3D 0.2.42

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
