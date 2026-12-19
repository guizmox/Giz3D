"""Ridge Run. Collect the six gold gems on the circuit."""
from pathlib import Path
from giz3d import Game, Vehicle, ChaseCamera, Trigger
from giz3d.starter_assets import circuit, rally_car, token

game = Game(target_fps=20, background=(121, 198, 232))
circuit(game)

car = Vehicle(rally_car(), position=(-14, 0, 15))
car.max_speed = 80          # km/h
car.acceleration = 8.5      # m/s²
car.grip = .85
car.turn_rate = 90          # degrees per second
game.add(car, ChaseCamera(car, distance=7, height=2.9, pitch=13))

for x, z in [(-14, -8), (0, -36), (14, -15), (14, 12), (0, 36), (-10, 32)]:
    game.add(Trigger(token(x, z), radius=2.4))

if __name__ == "__main__":
    game.build("RidgeRun", Path(__file__).parent / "output", profile=Path(__file__).with_name("gcr.json") if Path(__file__).with_name("gcr.json").exists() else None)
