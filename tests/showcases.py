"""Instrument deterministic native replays. Optional raw video and PCM capture."""
from pathlib import Path
import sys
import csv
import json
import importlib
import numpy as np
from giz3d.preview_ce import run

ROUTES={
 'tactical': {6:[13],7:[-13],20:[38],38:[13],39:[-13],52:[-38,39],
              68:[-39,13],69:[-13,37],101:[-37,13],102:[-13,39],
              117:[-39,38],159:[-38,39],169:[-39,13],170:[-13,37],
              189:[-37,13],190:[-13,39],201:[-39,38],231:[-38,37],239:[-37]},
 'derby': {1:[13],19:[37],23:[-13],43:[13],59:[-37],68:[37,-13],
           89:[13],144:[-37,-13],150:[17],151:[-17,13],208:[39,-13],223:[13],239:[-39,-13]}}


def replay(name,folder=None):
    if folder:
        root=Path(folder)
        binary=(root/'AUTORUN.EXE').read_bytes()
        meta=json.loads((root/'game.json').read_text())
    else:
        game=importlib.import_module('giz3d.templates.'+name).game
        binary,_,_,report=game.compile(name)
        meta=report['game']
    state=meta['address']
    metrics=np.zeros((240,6),dtype=int)
    def draw(i,mode,n):
        metrics[i,0]+=1
        metrics[i,1]+=n//3 if mode==4 else n-2
    def observe(i,rd):
        for j,off in enumerate((40,120,124)):
            metrics[i,j+3]=rd(state+off)
    def upload(i,n):
        metrics[i,2]+=n
    steps=[]
    pcm=bytearray()
    def capture(i,frame):
        video.write(frame.tobytes())
        if i in (0,6,9,14,20,25,48,132,55,80,100,150,200,234):
            frame.save(root/f'{i}.png')
    if folder:
        video=(root/'video.rgb').open('wb')
    try:
        run(bytes(binary),len(metrics),dt=50,inputs=ROUTES[name],draw_stats=draw,
            observe=observe,instructions=lambda i,n:steps.append(n),uploads=upload,audio=pcm.extend,callback=capture if folder else None)
    finally:
        if folder:video.close()
    assert len(pcm)==(12*11025//512)*512 and max(pcm)>160 and min(pcm)<96
    assert metrics[0,2]==223914 and not metrics[1:,2].any()
    assert metrics[:,0].max()<=59 and metrics[:,1].max()<=3800
    assert metrics[:,3].max()>0
    if folder:
        (root/'audio.u8').write_bytes(pcm)
        with (root/'metrics.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['frame','draws','triangles','upload_B','score','damage','outcome','arm_steps'])
            for i,row in enumerate(metrics):w.writerow([i,*row,steps[i]])
    print(name, '50th, 95th, max',np.percentile(metrics,[50,95,100],axis=0))


if __name__=='__main__':
    for mode in ROUTES:
        replay(mode,Path(sys.argv[1])/mode/'output' if len(sys.argv)>1 else None)
