# GuardAI

Cold Relay uses six guards. Each has a firing position, shelter and a second firing position. The level designer places these points. The guards decide when to move, aim and shoot. They alternate exits after taking cover. When under fire they probe the authored shelter, then try the opposite exit if the first is exposed. Each candidate gets up to 15 wall samples. If both are exposed the authored shelter serves as a fallback. They stay within the authored area and do not navigate around new obstacles.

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

State costs 64 bytes per guard plus 16 shared bytes. The first 32 bytes per actor are exposed through game.json. A separate 32-byte record stores the last observed target, suppression, alert state, follow-up, last exit, range and stride accumulator. The immutable lane table uses 32 bytes per guard. Cold Relay adds one shared 128-byte footwork table. No additional navigation grid or per-frame allocation is needed. Leave Game.guards unset to omit the simulation.
