"""Bake the viaduct and verify the chase camera in both directions."""
import argparse
import csv
from math import atan, degrees
from pathlib import Path
import struct

import numpy as np
from giz3d.elevated import Grid, Lane, Lookup, Span, Support
from giz3d.terrain_camera import ChaseLens, ProbeSet, bake, sample_grid


# X points right, Y up, Z along the road.
WIDTH, LENGTH, STEP = 512, 1536, 8
AXIS = WIDTH // 2
BRIDGE = Span(AXIS-64, AXIS+64, (576, 640, 704, 800, 896, 960), (64, 88, 104, 104, 92, 64))
VEHICLE = Support(BRIDGE, half_wheelbase=12, offset=10)
LANE = Lane(BRIDGE, Grid(0, 0, 4), Grid(0, 0, 16), clearance=20, padding=8, apron=24)
TABLE = Lookup(VEHICLE, start=BRIDGE.z[0]-32, end=BRIDGE.z[-1]+32-4, step=4)
LENS = ChaseLens(distance=144, target_height=22, vertical_offset=16, near=48,
                     half_width=.64, half_height=.48, pitch=10, lift_limit=38, clearance=6)


def terrain_map():
    """Generate two slopes on opposite sides of a dry ravine."""
    z, x = np.mgrid[0:LENGTH+1:STEP, 0:WIDTH+1:STEP]
    ground = np.interp(z, (0, 192, 304, 432, 576, 664, 856, 960, 1088, 1184, 1344, LENGTH),
                       (64, 64, 138, 64, 64, 16, 16, 64, 64, 124, 64, 64))
    # Raise the banks outside the road.
    slope = np.maximum(0, np.abs(x-AXIS)-72)
    ground += slope * (.26 + .14*np.sin(z/100 + x/80))
    terrain = np.rint(ground).astype('u1')
    # Use the accessible surface, including the bridge deck.
    surface = terrain.copy()
    on_deck = (z >= BRIDGE.z[0]) & (z <= BRIDGE.z[-1]) & (x >= BRIDGE.left) & (x <= BRIDGE.right)
    surface[on_deck] = np.rint(BRIDGE.profile(z[on_deck])).astype('u1')
    assert np.all(surface >= terrain)
    return terrain, surface


def compile_scene(directory, surface):
    """Build road masks, contact records and camera probes."""
    step = LANE.fine.cell
    z, x = np.mgrid[0:LENGTH:step, 0:WIDTH:step]
    obstacles = (np.abs(x-AXIS) >= 64) | ((z >= BRIDGE.z[0]) & (z < BRIDGE.z[-1]))
    column = AXIS//step
    assert obstacles[BRIDGE.z[2]//step, column]  # The initial grid blocks the entire ravine.
    scale = LANE.coarse.cell
    zz, xx = np.mgrid[0:LENGTH+1:scale, 0:WIDTH+1:scale]
    material = ((np.abs(xx-AXIS) <= 64) & ((zz < BRIDGE.z[0]) | (zz > BRIDGE.z[-1]))).astype('u1')
    LANE.masks(obstacles, material, material=2)
    ceiling = surface[::scale//STEP, ::scale//STEP].copy()
    LANE.heights(ceiling, VEHICLE)
    start, end = LANE.corridor
    middle = obstacles[BRIDGE.z[0]//step:BRIDGE.z[-1]//step]
    assert not middle[:, start:end].any()
    assert middle[:, :start].all() and middle[:, end:].all()

    # Sample nine depth planes to catch ridges near the bottom of the view.
    probes = bake(LENS, quantum=1, depth_count=9)
    mask = probes.mask(surface, spacing=STEP)
    np.savez(directory/'scene.npz', altitudes=surface, obstacles=obstacles, material=material,
             ceiling=ceiling, probes=probes.probes, courbes=probes.curves, mask=mask,
             step=np.array([STEP, step, scale]), bounds=np.array([TABLE.start, TABLE.end, TABLE.step]),
             profile=np.column_stack((BRIDGE.z,BRIDGE.y)))
    (directory/'contacts.bin').write_bytes(TABLE.table())


def simulate(directory, axis):
    """Read the exported tables and verify both directions."""
    with np.load(directory/'scene.npz') as data:
        surface = data['altitudes']
        step, end, coarse = map(int, data['step'])
        obstacles, material, ceiling = data['obstacles'], data['material'], data['ceiling']
        probes = ProbeSet(data['probes'], data['courbes'], quantum=1)
        active = np.unpackbits(data['mask'], axis=1, bitorder='little', count=surface.shape[1])
    contacts = (directory/'contacts.bin').read_bytes()

    def ground(x, z):
        return sample_grid(surface, x, z, step, quantum=1)

    # Use the longitudinal profile as an independent reference.
    stations = tuple(range(0, LENGTH+1, step))
    section = Span(BRIDGE.left, BRIDGE.right, stations, tuple(ground(axis, np.array(stations)).astype(int)))
    chassis = Support(section, VEHICLE.half_wheelbase, VEHICLE.offset)
    # Sample the centers of the four-unit table cells.
    path = list(range(160+TABLE.step//2, LENGTH-160, TABLE.step))
    right = np.linspace(-1, 1, 9)*LENS.near*LENS.half_width
    rows = []
    for direction, points in ((1, path), (-1, path[::-1])):
        angle = 0.
        count = 0
        start = len(rows)
        for t, z in enumerate(points):
            i, j = (z+coarse//2)//coarse, (axis+coarse//2)//coarse
            assert not obstacles[z//end, axis//end] and material[i, j]
            if TABLE.start <= z < TABLE.end + TABLE.step:
                # Decode two unsigned heights and a signed slope.
                index = (z-TABLE.start)//TABLE.step
                y, seat, slope = struct.unpack_from('<BBh', contacts, 4*index)
                slope /= 512
                expected, derivative = VEHICLE.seats(z)
                assert abs(y-BRIDGE.profile(z)) <= .5 and abs(seat-expected) <= .5
                assert abs(slope-derivative) <= 1/1024
                if BRIDGE.z[0] <= z <= BRIDGE.z[-1]:
                    assert material[i, j] == 2 and max(y, seat) <= ceiling[i, j]
                    count += 1
            else:
                y = ground(axis, z)
                seat, slope = chassis.seats(z)

            # Always run the reference query to check the fast rejection mask.
            minimum = probes.minimum(axis, z, 0, direction, ground)
            assert active[z//step, axis//step] or minimum == 0
            assert minimum < LENS.lift_limit
            # Lift immediately and ease back down.
            angle = max(minimum, angle-.5)
            rear, edge, setback, eye = LENS.sections(angle)
            base = float(ground(axis, z))
            z_camera = z-direction*setback
            clearance = base+eye-float(ground(axis, z_camera))
            assert clearance >= LENS.clearance
            limit = ground(axis+right, z-direction*rear)
            # Check nine points along the actual edge between probe planes.
            # Allow two units of the six-unit clearance for sampling error.
            edge_clearance = base+edge-limit.max()
            assert edge_clearance >= LENS.clearance-2, (edge_clearance,z,direction)
            rows.append((direction,t,axis,z,int(material[i,j]),y,seat+VEHICLE.offset,
                           degrees(atan(direction*slope)),minimum,angle,axis,base+eye,z_camera,clearance,edge_clearance,int(active[z//step, axis//step])))
        peak = max(row[9] for row in rows[start:])
        assert count == (BRIDGE.z[-1]-BRIDGE.z[0])//TABLE.step
        assert peak > 0
        # The view must recover by the middle of the bridge.
        center = [r for r in rows[start:] if abs(r[3]-(BRIDGE.z[0]+BRIDGE.z[-1])//2) <= 24]
        assert center and all(r[9] == 0 for r in center)
        print(f'Direction {direction:+d} · {len(points)} positions including {count} on the deck · maximum lift {peak:.1f}°')
    with (directory/'route.csv').open('w', encoding='utf-8', newline='') as f:
        csvout = csv.writer(f)
        csvout.writerow('direction step x z material ground_y chassis_y slope_deg min_lift_deg lift_deg '
                        'camera_x camera_y camera_z eye_clearance edge_clearance probes_active'.split())
        csvout.writerows([[int(v) if isinstance(v,(int,np.integer)) else round(float(v), 5) for v in row] for row in rows])


def export_model(directory, terrain):
    """Export a Y-up OBJ using the same diagonal as sample_grid."""
    colors = {'meadow':(.22,.40,.19), 'bank':(.46,.60,.25), 'road':(.82,.61,.32),
               'boards':(.61,.34,.15), 'beams':(.76,.49,.25), 'steel':(.14,.20,.25)}
    with (directory/'terrain_map.mtl').open('w', encoding='ascii') as mat:
        for name, rgb in colors.items():
            print('newmtl',name,file=mat)
            print('Kd',*rgb,file=mat)
    vertices, faces = {}, {name: [] for name in colors}

    def face(name, a, b, c, d):
        # Use the b-d diagonal.
        ids = [vertices.setdefault(p, len(vertices)+1) for p in (a,b,c,d)]
        a,b,c,d = ids
        faces[name].extend(((a,b,d),(d,b,c)))

    def beam(name, x0, x1, z0, z1, top0, top1, height):
        # Order the top face toward positive Y.
        top = [(x0,top0,z0),(x0,top1,z1),(x1,top1,z1),(x1,top0,z0)]
        bottom = [(x,y-height,z) for x,y,z in top]
        face(name,*top)
        face(name,*reversed(bottom))
        for k in range(4):
            face(name,top[k],top[k-1],bottom[k-1],bottom[k])

    def point(x,z):
        return (x,int(terrain[z//STEP,x//STEP]),z)

    for z in range(0,LENGTH,STEP):
        for x in range(0,WIDTH,STEP):
            name = 'meadow' if x < AXIS else 'bank'
            if BRIDGE.left <= x < BRIDGE.right and not BRIDGE.z[0] <= z < BRIDGE.z[-1]:
                name = 'road'
            face(name,point(x,z),point(x,z+STEP),point(x+STEP,z+STEP),point(x+STEP,z))
    for k,z in enumerate(range(BRIDGE.z[0],BRIDGE.z[-1],STEP)):
        y0,y1 = BRIDGE.profile([z,z+STEP])
        beam('boards' if k%2 else 'beams',BRIDGE.left,BRIDGE.right,z,z+STEP,y0,y1,6)
    for x in (BRIDGE.left,BRIDGE.right):
        for z in range(BRIDGE.z[0],BRIDGE.z[-1]+1,32):
            h = BRIDGE.profile(z)+24
            beam('steel',x-2,x+2,z-2,z+2,h,h,24)
        for z0,z1 in zip(BRIDGE.z,BRIDGE.z[1:]):
            y0,y1 = BRIDGE.profile([z0,z1])+26
            beam('steel',x-2,x+2,z0,z1,y0,y1,4)
    with (directory/'terrain_map.obj').open('w', encoding='ascii') as obj:
        print('mtllib terrain_map.mtl',file=obj)
        for x,y,z in vertices:
            print(f'v {x:g} {y:g} {z:g}',file=obj)
        for name, group in faces.items():
            print('g',name,file=obj)
            print('usemtl',name,file=obj)
            for tri in group:
                print('f',*tri,file=obj)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory',type=Path,help='Output directory')
    cli.add_argument('--offset',type=int,default=0,help='Lateral offset from the center line (-40 to 40)')
    args = cli.parse_args()
    if not -40 <= args.offset <= 40:
        cli.error('Offset must be between -40 and 40')
    args.directory.mkdir(exist_ok=True,parents=True)
    land, heights = terrain_map()
    compile_scene(args.directory, heights)
    simulate(args.directory, AXIS+args.offset)
    export_model(args.directory, land)
