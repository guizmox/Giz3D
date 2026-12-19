"""Signal Yard. Find and hit all six targets in the courtyard."""
from pathlib import Path
from giz3d import Game, Character, FirstPersonCamera, Trigger
from giz3d.starter_assets import courtyard, bullseye, blaster

game = Game(target_fps=20, background=(106, 192, 220))
courtyard(game)
player = Character(position=(0, 0, 8), speed=5, turn_rate=100)
game.add(player, FirstPersonCamera(player, height=1.65, view_model=blaster()))

for x, z, angle in [(0, -3, 0), (-4, 0, -27), (4, 0, 27),
                    (-12, -9, -45), (11, -11, 45), (0, 13, 180)]:
    game.add(Trigger(bullseye(x, z, angle), radius=.95, event="shoot"))

if __name__ == "__main__":
    game.build("SignalYard", Path(__file__).parent / "output", profile=Path(__file__).with_name("gcr.json") if Path(__file__).with_name("gcr.json").exists() else None)
