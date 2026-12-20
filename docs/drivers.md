# ArenaDrivers

Use this optional controller in an open square or octagonal arena with a DriveMotion vehicle. The game provides the arena, the player, artwork and scoring. Opponents have no prerecorded paths. PathContacts remains available separately for traffic that must stay on a prescribed route.

```python
from giz3d import ArenaDrivers

game.contacts = ArenaDrivers(
    spawns=((-5, -12, 188), (16, -9, 215), (-19, 4, 125)),
    masses=(1270, 1840, 1460),
    limit=23.0, speed=15.5, recovery=48,
)
```

Spawns are X and Z in metres followed by yaw in degrees clockwise from negative Z. Provide one to four separated starting points and one mass in kilograms per opponent. The default mass is 1,450 kg. The centre limit is the distance from the origin to the permitted centre of an opponent on either axis. Allow at least 2.3 m between that limit and a physical wall. Set up matching player colliders yourself. Obstacles inside the arena are unsupported. Speed is the first driver's maximum in m/s, with successive drivers capped 5% lower for each position in the list. Recovery is the minimum time in 10 ms ticks between player contact notifications.

## Arena options

- `octagon=True` adds four diagonal constraints to the existing square bounds. The centres stay inside |X| + |Z| ≤ √2 × limit. A contact reverses one quarter of the outward normal velocity while conserving the tangent. Match the four straight player walls with scene colliders. Diagonal corrections do not call the grid wall event.
- `knockout=6` disables the rival drivetrain after six combined front and rear damage increments. Wrecks slow down but retain collision geometry. With knockout enabled, drivers periodically switch from the player to the next rival in the roster when it is mobile. Disable this mode with zero.
- `corner_damage=True` appends four words per car. See [deformation](deform.md). All three optional features default off.

## Simulation

- Opponents run at 50 Hz from the fixed game clock. Each samples its target every 80 ms, staggered across the four slots. Drivers project the current target velocity over different lead times from 190 to 560 ms and steer toward the predicted position. A short approach or a target behind the car reduces the speed request. Steering has a rate limit and lag. The velocity vector follows the engine and heading with bounded tyre acceleration.
- Each unordered vehicle pair gets a squared-distance test. Nearby pairs select the closest of four combinations of front and rear discs. These approximate a 4.45 m by 2.32 m footprint. The separation pass is independent of the scoring cooldown. Closing velocity, mass ratio and the offset of the contact from each centre determine the impulse and yaw response. After an impact, rivals back up briefly before reengaging. Walls bound their centres and trigger recovery.
- The controller samples the longitudinal Grade with interpolation. Vertical momentum can carry a vehicle over a crest. A hard hit also gives a small bounded lift. Gravity brings the chassis down and steering and traction are suspended above 6.25 cm clearance. Contacts are planar, so an airborne vehicle cannot jump over another. This is a reduced handling model for short impacts, without a rigid-body stack solver.
- Front and rear damage counters advance separately on impacts at a closing speed of at least 6.25 m/s. They saturate at 255. Iron Oval also requires at least 6.25 m/s forward speed and 1.56 m/s projected approach from the player for a scoring strike. Opponents ramming an idle car cannot win the event for the player.

## Extension hooks

The optional `on_contact(image, contact)` emits the player response. The strength field is closing speed in Q16 metres per 10 ms, capped at 24576. Register r1 supplies positive forward speed before impact, or zero if stationary, reversing or contributing under 1.56 m/s to the closing speed. Point holds three GL fixed-point coordinates. Timer, index, kick, point and strength are byte offsets relative to r8. Keep r8 through r11 intact.

Use `image.contacts.transform(image, call, k)` inside an isolated model matrix before drawing opponent k. To separate a shadow or beam from the body, use `transform(image, call, k, ground=True)`, draw the ground effects, then call `image.contacts.chassis(image, call, k)` exactly once before drawing the vehicle. The `damage(k, end)` method returns a state offset for driver k or player -1. End 0 is front, 1 is rear. The controller emits no draw calls by itself.

## Footprint and checks

Without rollover support the runtime state is 64 shared bytes and 80 per opponent. A three-car group uses 304 bytes. A second copy initializes restart. The fixed lookup is 2,760 bytes, plus 16 bytes for each pair including the player. The optional corner fields add eight bytes per pair. For Iron Oval these immutable tables total 3,000 bytes before bank framing. The existing heading and terrain tables are reused. The maximum group of four opponents has ten pairs. No dynamic allocation occurs during play.

Run `python -m unittest giz3d.test_drivers` to check moving versus stationary targets, cadence independence, impact recovery, pair separation, range limits and crest landings. The generated game.json includes the driver state offset, stride and count.


## Large arenas

For ArenaDrivers with grid_size=256 and a centre limit of 30 metres or more, the compiler uses 0.5 m cells. This covers 128 m in 64 KiB. Trigger precision and the wall contact point are coarser. Keep narrow obstacles out of these arenas. Other games keep quarter-metre cells. Iron Oval uses a 40 m limit, four drivers and 784 bytes of live controller state. Its ground extends to 52 m either side of the origin. Vehicle contacts use fixed-point positions independently of this grid.


Identical 256-byte rows in a wide arena can share storage. The packer retains the original grid if indexing would not save space. Iron Oval uses 2,304 bytes with the same cell contents as its original 65,536-byte map. The tests reconstruct every row and compare the maps.

## Three-axis rollover response

Set `roll_threshold=61500` on ArenaDrivers for Iron Oval tuning. Zero removes the optional solver. The V44 threshold represented a different quantity, so retune older projects. A pair must close at 6.25 m/s or more. After the restitution and mass split, each car qualifies separately when the absolute lateral change in speed plus one quarter of the absolute longitudinal change reaches the threshold divided by ten in Q16 metres per 10 ms. For 61500 this is about 9.4 m/s of weighted velocity change. A centred frontal strike is much harder to tip than a broadside.

The contact offset supplies yaw. The longitudinal and transverse impulses drive pitch and roll. A bounded upward impulse models lift. For the first 18 solver ticks after launch, repeated contacts cannot add another launch impulse. Later hits must pass the same strength gate. A ground-plane yaw kick decays separately from steering. At 50 Hz the engine integrates a normalized quaternion, applies gravity and uses the lowest supporting point of a car-sized box for the ground impulse. A roof dent requires ground contact while inverted. A car can pass upside down without denting the roof, or rock back onto its tyres without completing a revolution. Steering and throttle are suspended during the tumble.

When the car stays tipped with low angular speed on the ground for 62 ticks, a righting assist aligns it with the road. A contact after 175 ticks also qualifies if it has failed to settle. A new qualifying hit restarts the counters. The remaining twist sets the heading on return to driving. This is a gameplay assist. The mass split and ground contact are approximations. The horizontal collision footprint stays planar during rotation, the ground is a local plane, and cars cannot stack. Wall hits use the separate wall response.

Use `game.json` → `drivers.roll` for the state offsets, player first. Each 64-byte record holds mode (0 driving, 1 free, 2 assisted), roof count, Q14 quaternion xyzw, three signed half-step body rates, Q12 height and vertical step, quiet ticks, impact event, roof latch, age and Q10 up alignment. Each enabled opponent uses a 144-byte stride. The shared angle and contact tables occupy 7,176 bytes and scratch uses 44 bytes. No allocation occurs during simulation. Call `image.contacts.roll.transform(image, call, -1)` once for extra player attachments before applying chassis motion. Keep shadows on the ground.

Run `python -m unittest giz3d.test_rollover` for mirrored, oblique, slow and frontal strikes. The tests execute emitted ARM instructions on a level track.
