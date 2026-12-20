# GuardAI

Cold Relay uses six guards. Each has a firing position, shelter and a second firing position. The level designer places these points. The guards decide when to move, aim and shoot. They alternate exits after taking cover. When under fire they probe the authored shelter, then try the opposite exit if the first is exposed. Each candidate gets up to 15 wall samples. If both are exposed the authored shelter serves as a fallback. Their routes stay within the authored area.

## Adding guards

Use a first-person Game with one to eight non-solid, player-facing shoot markers. Supply one pair of absolute X coordinates per marker in trigger order. The first is shelter and the second is the alternate firing position. Here the player approaches from the origin.

```python
from giz3d import GuardAI, Trigger, BoxCollider, Object3D

game.guards = GuardAI(((-2.2, 0.95),), slopes=(0.25,), pressure=(45,),
                      speed=2.65, cooldown=51)
game.add(BoxCollider(-3.2, -4.8, -1.35, -3.2))
game.add(Trigger(Object3D(soldier_mesh, (0, 0, -6)), 0.43,
                 'shoot', face_player=True))
```

Supply the matching visual cover mesh separately. A player can flank that cover. The optional slopes are horizontal Z change per metre of X change in the range −1 to 1. They default to zero. Use constant-height ground along each path. The pressure values are percentages from 0 to 100 and default to 35. They control the chance of holding position for one follow-up shot and adjust movement speed by up to 10% either way.

All triggers must be guards. Marker radii range from 0.25 to 1 metre. The build rejects blocked paths and overlapping trigger regions. The map stores region IDs in the existing trigger bits. A shot checks the wall bit first and then compares each ray sample to the current guard position using a circular horizontal hit area. A close miss within one metre prompts that guard to evade at its next decision. Live guards block the player within a square of half-width 0.56 m. Bodies stop moving on a hit and no longer block the player.

The optional extension hook `on_guard_fire(image)` emits the game's hit response. Use `on_guard_miss(image)` to play a sound without damaging the player. Keep r8, r9, r10 and r11 intact. The optional `guard_parts(image, call, i, trigger)` renders extra geometry after the marker mesh. See Raid in the tactical template for damage, leg motion, flashes and fall animation.

## Timing and memory

Movement integrates every 20 ms with acceleration and braking. The gait advances one cycle per 1.65 m travelled, including diagonal motion. Every 80 ms one slot gets a decision in round-robin order. Stationary guards check for walls out to 20 m with at most 128 grid samples. Living teammates interrupt the sight line. The soldier looks toward the last visible player position and updates it only on clear observations. Two successive clear observations allow a shot. The hit chance falls from 82% within 8 m to 62% within about 14 m and 40% farther out. Moving over one metre since the previous observation halves that chance. A seeded generator controls shot dispersion and varies the delays after arriving at a position. The shared cooldown is in 10 ms ticks. It defaults to 720 ms and Cold Relay uses 510 ms. The attack model uses horizontal sight and assisted elevation.

State costs 64 bytes per guard plus 16 shared bytes. The first 32 bytes per actor are exposed through game.json. A separate 32-byte record stores the last observed target, suppression, alert state, follow-up, last exit, range and stride accumulator. The immutable lane table uses 32 bytes per guard. Cold Relay adds a shared 9,216-byte joint table and 256-byte breathing cycle. No additional navigation grid or per-frame allocation is needed. Leave Game.guards unset to omit the simulation.


## Angled retreat

Set folded=True to use z = spawn_z + slope × abs(x − spawn_x). The two branches share a firing position at the turn. Slopes up to ±2 are supported in this mode. Place the exits on opposite sides and keep each route on level ground. The compiler tests every crossed cell including the turn. The cover probe and the runtime integrator evaluate the same depth. Cold Relay turns each body towards the current leg, then eases back to its last observation. Separate hip and knee draws articulate the swing. For a graph, the fold defines the anchor depths. The edges determine the actual route.


## Local pathfinding

```python
from giz3d import GuardAI, PatrolGraph

# Spawn the marker at (0, 0, 10) on level ground.
graph = PatrolGraph(via=((.25, 7.03), (-.32, 6.23)), reach=4.1)
game.guards = GuardAI(((-2.2, 1.86),), slopes=(-1.5,), folded=True,
                      speed=3.21, graphs=(graph,))
```

Supply one graph per guard. Spawn, shelter and alternate exit form the first three nodes. Add up to five intermediate XZ points. Every pair within reach is tested against the expanded solid mask at build time. The compiler rejects disconnected graphs and overlapping patrol regions. Keep patrols at constant elevation. The original controller remains available without graphs.

The ARM code searches backwards from the goal with an 8-bit frontier. At each junction it chooses a path with the fewest edges. Node order breaks ties. If a player obstructs a leg the guard backtracks, excludes the obstructed node and tries another route. If there is no route it stops and waits for another decision. The system cannot route between separate patrol regions or discover new doors. Each graph costs 128 + 256 × node count bytes of immutable data and 32 bytes of live state. No heap is required. Reproduce the crate detour with `python -m unittest giz3d.test_v44`.

## Cold Relay animation

Graph movement eases into and out of each leg over up to eight 20 ms updates per end. Precomputed weights preserve the endpoint. The template scales the stride with speed across nine levels and 32 phases. Thigh and shin motion, pelvic weight transfer and torso lean share a phase. The rifle counter-rotates. Facing changes by at most 18 degrees per rendered frame. Idle guards breathe out of phase and falling guards keep their last heading. These procedural poses reuse the existing geometry. The navigation graph still defines the available routes.
