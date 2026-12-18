"""Offline U16 triangle-strip indices for tiled backdrops and other ribbons."""
import struct

def strips(panels,segments,step=1):
    """Pairs of vertices. Duplicate end vertices link individual strips with
    zero-area triangles, preserving winding and independent texture seams."""
    if min(panels,segments,step)<1 or segments%step or panels*2*(segments+1)>65536:
        raise ValueError('invalid strip budget or step')
    ids=[]
    for panel in range(panels):
        start=panel*(segments+1)*2
        if ids:
            ids.extend((ids[-1], start))
        for j in range(0,segments+1,step):
            ids.extend((start+j*2,start+j*2+1))
    return struct.pack('<%dH'%len(ids),*ids)
