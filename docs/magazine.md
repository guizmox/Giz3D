# Magazine

For a first-person Game with shoot triggers, enable the optional controller before compiling.

```python
from giz3d import Magazine

game.magazine = Magazine(capacity=20, interval=10, reload=160)
```

Play fires once on a tap. Holding it repeats while ammunition lasts. An empty magazine automatically reloads from unlimited reserves. The controller ignores taps during lockout. Holding Play through reload resumes firing as soon as the rifle is ready. Restart restores the original magazine. Leaving the option unset retains the standard one-shot input.

The interval and reload durations use 10 ms simulation ticks. The defaults give 100 ms between shots and 1.6 seconds from the last shot to the next full magazine. The controller carries the extra simulated ticks at a frame boundary into the next interval. The engine allows at most one shot per frame and caps catch-up at 100 ms. Capacity ranges from 1 to 99. Timing requires 10 ≤ interval ≤ reload ≤ 255.

The controller uses eight bytes of live state after the other components. The game.json magazine fields rounds and delay give byte offsets relative to the game state address. Zero rounds means a reload is underway. The optional extension method `on_shot(image)` runs only on accepted shots, before recoil and the shot ray. Keep r8, r9, r10 and r11 intact.

Cold Relay uses the view hook to lower and raise the rifle with a smooth curve during reload. Its HUD shows remaining rounds in the lower right, with two dashes during reload. The two background panels share one draw. See giz3d/test_magazine.py for tap, hold, reload, restart and cadence checks at 20 and 25 fps.
