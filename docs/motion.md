# Movement and contacts in Giz3D 0.2.39

Use the high-level Game API. Each opt-in component emits ARM code at compile time. The compiler allocates the state after the game extension, publishes offsets in game.json and restores the entire block on Stop. Existing games can omit both options.

## First person

```python
from giz3d import Character, FirstPersonCamera, Game, Track, WalkMotion

floor = Track.box((48,.2,48), (35,80,40), position=(0,-.1,0))
player = Character(speed=5.8, turn_rate=81)
game = Game(motion=WalkMotion(stride=3.2, turn_smoothing=2, walk_smoothing=3))
game.add(floor, player, FirstPersonCamera(player, height=1.54))
game.build("Walk")
```

Stride is the distance in metres per two steps. The gait advances with actual travel after wall resolution. The head and held mesh use different amplitudes. Rotation ramps up and settles when input stops. Each smoothing setting from 1 to 5 applies roughly 1/2 to 1/32 of the remaining error per 10 ms tick. Larger numbers respond more slowly. The view tracks fractional heading while the movement and shot tables retain 256 bins. A shoot trigger enables recoil. Give the camera a view_model to see the hands move. WalkMotion adds 28 state bytes and a 512-byte stride table.

## Driving

```python
from giz3d import ChaseCamera, DriveMotion, Game, Mesh, Track, Vehicle

floor = Track.box((48,.2,48), (72,58,43), position=(0,-.1,0))
car = Vehicle(Mesh.box((1.9,1.3,4), (120,141,147)), position=(0,.65,0),
              max_speed=85, acceleration=9.8, turn_rate=96, grip=.52)
game = Game(motion=DriveMotion(wheelbase=2.88, radius=.38, braking=10.5, coast=1.5))
game.add(floor, car, ChaseCamera(car))
game.build("Drive")
```

Play applies throttle. Down brakes and then selects reverse after a short dwell. Releasing both pedals allows coasting. Engine force ramps up under power and falls with speed. Coasting resistance rises with speed. An uphill grade reduces forward acceleration. A separate tyre response projects velocity into the new body axes and limits lateral correction according to grip. Higher grip shortens slides. Grid walls reflect one quarter of the blocked velocity component before the next tyre update.

Speed is in km/h, acceleration and braking in m/s², turn rate in degrees/s, wheelbase and wheel radius in metres. The Vehicle radius sets collision clearance independently. DriveMotion adds 72 state bytes. Without a grade, it supplies a flat 16 KiB height table. For terrain, supply Game(grade=Grade(points), motion=...) with ordered (z, height) pairs and build matching road geometry. Two axle samples drive spring compression and pitch. The model limits downward acceleration, caps upward travel at 1 m and reduces steering while unloaded. A chase lag changes the actual culling heading. Camera roll stays separate from body roll.

For separate wheels, pass axle as a mesh containing the left and right wheels centred on a common X axis through the origin. The engine draws it at both axles and spins it using signed travel. Pass shadow as an optional ground patch. Build the body without those parts and use a ground-level origin. See Iron Oval for the textured setup.

## Kinematic contacts and game interactions

```python
from giz3d import PathContacts

# Add before building the driving example. Two identical samples make a fixed body.
barrier = [(0, -8, 0, 0)] * 2
game.contacts = PathContacts((barrier,), distance=2.5, recovery=55)
```

Provide one to eight looping paths. Each contains 2 to 4096 samples in a power of two, at 50 Hz. Each sample stores x, z, OpenGL yaw in degrees and height in metres. Consecutive samples including the wrap must stay within two metres. Each path costs 16 bytes per sample and one wrap record. All paths share 48 state bytes and a recovery timer in 10 ms ticks.

The engine handles closing-speed tests, contact position, yaw reaction, recoil and recovery. Collision geometry uses centre distance in XZ. Height is visual. Paths are kinematic and can intersect one another. At high speed with a small contact radius, discrete tests can miss a crossing. Use BoxCollider for solid static geometry. Use Trigger with enter or shoot for pickups or target interactions.

Optional extension.on_contact(image, contact) emits code to run at impact. Incoming r1 contains the signed forward speed before contact in Q16 metres per tick. The contact fields index, timer, point, strength and kick are byte offsets from r8. The point holds three GL fixed-point coordinates. Strength is a bounded projection weighted by separation. The extension decides the game consequences. Preserve r8 through r11. During world rendering, call image.contacts.transform(image, call, index) once per path inside a pushed model matrix before drawing the corresponding mesh. The contact component supplies no artwork. Iron Oval shows the complete callback and draw sequence.

## Verification

Run bash tests/check.sh. The motion tests use independent, minimal scenes. The cadence test compares equal simulated durations at 20 and 25 fps under held input. The fixed step is 10 ms with at most ten catch-up ticks per frame. Events are sampled at frame boundaries. Different input sampling or a long stall can still change a replay.
