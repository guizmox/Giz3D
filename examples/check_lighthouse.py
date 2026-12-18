"""Run the locally built lighthouse PE through EGL and Mesa."""
from pathlib import Path
import sys
from giz3d.preview_ce import run
from lighthouse import compile_scene

def verify(dest):
    dest=Path(dest)
    image=bytes(compile_scene()[0])
    assert image==(dest/'AUTORUN.EXE').read_bytes()
    photos={}
    def photo(no,im):
        photos[no]=im
        im.save(dest/f'lighthouse-{no:02d}.png')
    result=run(image,12,keys={4:13,7:13,9:37},dt=100,callback=photo)
    assert result['draws']==12
    assert len(photos[0].getcolors(65536))>40
    assert photos[0].tobytes()!=photos[3].tobytes()
    assert photos[3].tobytes()==photos[6].tobytes()
    assert photos[7].tobytes()!=photos[6].tobytes()
    assert photos[7].tobytes()==photos[9].tobytes()
    print('Verified rotation, pause, resume, reverse and exit',result)

if __name__=='__main__':verify(sys.argv[1] if len(sys.argv)>1 else 'lighthouse')
