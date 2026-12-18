from giz3d.preview_ce import run
from importlib import import_module
from pathlib import Path
import numpy as np
import sys,hashlib
routes={
 'racing':(190,{1:[13],60:[39],100:[-39],140:[39],180:[-39]}),
 'fps':(162,{1:[13],2:[-13,39],7:[-39,13],8:[-13,37],18:[-37,13],19:[-13,39],24:[-39,38],84:[-38,39],98:[-39,13],99:[-13,37],129:[-37,13],130:[-13,37],150:[-37,13],151:[-13]})}

def test(mode):
    game = import_module('giz3d.templates.' + mode).game
    frames, keys = routes[mode]
    sequences = []
    for enabled in (True, False):
        game.culling = enabled
        binary, _, _, report = game.compile(mode)
        state = report['game']['address']
        pictures, counts = [], []
        costs = np.zeros((frames, 2))

        def shot(i, image):
            pictures.append(hashlib.sha256(image.tobytes()).digest())
            if enabled and i == 0 and '--screenshots' in sys.argv:
                image.save(Path(__file__).resolve().parents[1]/'docs'/(mode+'.png'))

        def stats(i, primitive, n):
            costs[i] += [1, n//3]

        def observe(i, rd):
            counts.append(rd(state + report['game']['fields']['count']))

        run(bytes(binary), frames, inputs=keys, dt=50, callback=shot,
            observe=observe, draw_stats=stats)
        assert len(pictures) == frames and set(counts) == set(range(7))
        assert counts == sorted(counts)
        print(mode, enabled, 'mean draws and triangles', costs.mean(0),
              'max', costs.max(0), flush=True)
        sequences.append(pictures)
    assert sequences[0] == sequences[1], mode


if __name__ == '__main__':
    for mode in routes:
        test(mode)
