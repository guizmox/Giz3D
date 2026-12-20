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


WATCH={12:[27],22:[-27],26:[160],29:[-160],42:[32],61:[-32,9],73:[-9],75:[38],104:[-38,37],117:[-37],141:[39],169:[-39],
       200:[37],216:[-37,38],235:[-38]}


PRESSURE={
    'derby':{72:[13],102:[37],126:[-37],131:[39],147:[-39],166:[37],191:[-37],
             215:[39],237:[-13,-39]},
    'tactical':{1:[13],26:[39],38:[-39],66:[37],94:[-37],117:[39],133:[-39,38],
                198:[-38],233:[-13]}}


def replay(name,folder=None,watch=False,route=''):
    if watch or route=='watch':
        route='watch'
    prefix=route+'-' if route else ''
    inputs=ROUTES[name]
    frames=240
    if route=='win':
        file,frames=('win-fps.json',192) if name=='tactical' else ('win-car.json',808)
        recorded=json.loads(Path(__file__).with_name(file).read_text())
        inputs={int(frame):keys for frame,keys in recorded.items()}
    elif route=='pressure':
        inputs=PRESSURE[name]
    elif route=='watch':
        inputs=WATCH
    elif route:
        raise ValueError('Unknown replay')
    if folder:
        root=Path(folder)
        from giz3d.fat16 import verify_vhd
        card=verify_vhd(next(root.glob('*.vhd')).read_bytes(),next(root.glob('*-SD.zip')).read_bytes())
        binary=card.pop('AUTORUN.EXE')
        assert len(card)==1 and next(iter(card)).endswith('.HOG')
        meta=json.loads((root/'game.json').read_text())
    else:
        game=importlib.import_module('giz3d.templates.'+name).game
        binary,_,_,report=game.compile(name)
        meta=report['game']
        card=report['card']
    state=meta['address']
    metrics=np.zeros((frames,6),dtype=int)
    def draw(i,mode,n):
        metrics[i,0]+=1
        metrics[i,1]+=n//3 if mode==4 else n-2
    recovery=[]
    survivors=[]
    def observe(i,rd):
        if name=='derby':survivors.append(rd(state+136))
        if route=='pressure' and name=='derby':
            slot=state+meta['drivers']['roll'][4]
            recovery.append((rd(slot),rd(slot+4),rd(state+12)))
        for j,off in enumerate((40,120,124)):
            metrics[i,j+3]=rd(state+off)
    def upload(i,n):
        metrics[i,2]+=n
    steps=[]
    pcm=bytearray()
    def capture(i,frame):
        video.write(frame.tobytes())
        if i in (0,6,9,14,20,25,48,132,55,80,100,150,200,234):
            frame.save(root/f'{prefix}{i}.png')
    if folder:
        video=(root/f'{prefix}video.rgb').open('wb')
    try:
        run(bytes(binary),len(metrics),dt=50,files=card,inputs=inputs,draw_stats=draw,
            observe=observe,instructions=lambda i,n:steps.append(n),uploads=upload,audio=pcm.extend,callback=capture if folder else None)
    finally:
        if folder:video.close()
    assert len(pcm)==(frames*50*11025//512000)*512 and max(pcm)>160 and min(pcm)<96
    assert metrics[0,2]==223914 and not metrics[1:,2].any()
    assert metrics[:,0].max()<=59 and metrics[:,1].max()<=3800
    if watch or route=='watch':
        assert not metrics[:,3].any() and metrics[:,4].max()>0
    elif recovery:
        # A rival tips over and recovers. The stationary player earns no hits.
        assert not metrics[:72,3].any()
        assert recovery[80][0]==1 and recovery[110][0]==2
        assert any(a==0 and 4096<v<32768 for a,roof,v in recovery[120:])
    else:
        assert metrics[:,3].max()>0
    if route=='win':
        assert metrics[-1,5]==1
        if name=='derby':
            assert survivors[0]==5 and survivors[-1]==1
            assert all(a>=b for a,b in zip(survivors,survivors[1:]))
        else:
            assert metrics[-1,3]==6
    if route=='pressure' and name=='derby':
        assert metrics[:72,4].max()>0 and not metrics[:72,3].any()
    if folder:
        (root/f'{prefix}audio.u8').write_bytes(pcm)
        with (root/f'{prefix}metrics.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['frame','draws','triangles','upload_B','score','damage','outcome','arm_steps'])
            for i,row in enumerate(metrics):w.writerow([i,*row,steps[i]])
    print(name, route, '50th, 95th, max',np.percentile(metrics,[50,95,100],axis=0))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path,nargs='?',help='root containing built tactical and derby projects')
    parser.add_argument('--watch',action='store_true',help='also keep all six guards alive')
    parser.add_argument('--full',action='store_true',help='also run pressure, observation and victory cases')
    args=parser.parse_args()
    for mode in ROUTES:
        folder=args.out/mode/'output' if args.out else None
        replay(mode,folder)
        if mode=='tactical' and (args.watch or args.full):
            replay(mode,folder,watch=True)
        if args.full:
            for case in ('pressure','win'):
                replay(mode,folder,route=case)
