"""Small single-player scenes. Public distances use meters, angles use degrees."""
from dataclasses import dataclass, field
import math
from pathlib import Path
import numpy as np


def _triple(values, name):
    v = np.asarray(values, float)
    if v.shape != (3,) or not np.isfinite(v).all():
        raise ValueError(f"{name} requires three finite numbers")
    return v


def _rgb(value):
    rgb = _triple(value, "color")
    if np.any((rgb < 0) | (rgb > 255)):
        raise ValueError("RGB channels must be in [0, 255]")
    return rgb


@dataclass
class Mesh:
    triangles: np.ndarray
    colors: np.ndarray
    uv: np.ndarray | None = None

    def _check_uv(self):
        if self.uv is None:
            return
        self.uv = np.asarray(self.uv, float)
        if (self.uv.shape != (len(self.triangles),3,2)
                or not np.isfinite(self.uv).all() or np.max(np.abs(self.uv))>=32768):
            raise ValueError("Expected three finite Q16 UV pairs per triangle")

    def __post_init__(self):
        self.triangles = np.asarray(self.triangles, float)
        self._check_uv()
        self.colors = np.asarray(self.colors, float)
        if (self.triangles.ndim != 3 or self.triangles.shape[1:] != (3, 3)
                or not len(self.triangles) or not np.isfinite(self.triangles).all()
                or self.colors.shape != (len(self.triangles), 3)
                or not np.isfinite(self.colors).all()
                or np.any((self.colors < 0) | (self.colors > 255))):
            raise ValueError("Expected finite triangles and one RGB color per face")

    @classmethod
    def box(cls, size, color):
        w, h, d = _triple(size, "size") / 2
        if min(w, h, d) <= 0:
            raise ValueError("Box dimensions must be positive")
        points = np.array([(x, y, z) for y in (-h,h) for z in (-d,d) for x in (-w,w)])
        faces, colors = [], []
        for (a,b,c,e), light in zip(((0,1,3,2),(4,6,7,5),(0,4,5,1),
                                     (2,3,7,6),(0,2,6,4),(1,5,7,3)),
                                    (.52,1,.68,.88,.62,.75)):
            faces.extend(((a,b,c),(a,c,e)))
            colors.extend([_rgb(color)*light]*2)
        return cls(points[faces], colors)

    @classmethod
    def load(cls, path, *, color=(192,197,200), scale=1):
        """Load OBJ positions and triangular or convex polygon faces. Use Y-up."""
        points, faces = [], []
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError("Scale must be positive")
        for line_no, line in enumerate(Path(path).read_text().splitlines(), 1):
            row = line.partition("#")[0].split()
            if not row:
                continue
            try:
                if row[0] == "v":
                    points.append(_triple(row[1:4], "vertex") * scale)
                elif row[0] == "f":
                    ids = [int(c.split("/")[0]) for c in row[1:]]
                    if len(ids)<3 or any(not i or abs(i)>len(points) for i in ids):
                        raise ValueError("invalid face")
                    verts = [points[i-1 if i>0 else i] for i in ids]
                    faces.extend((verts[0], a, b) for a,b in zip(verts[1:],verts[2:]))
            except ValueError as exc:
                raise ValueError(f"{path}:{line_no}: {exc}") from exc
        return cls(faces, [_rgb(color)]*len(faces))

    def moved(self, position, yaw=0):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        return Mesh(self.triangles @ [[c,0,s],[0,1,0],[-s,0,c]]
                    + _triple(position,"position"), self.colors, self.uv)

    @classmethod
    def combine(cls, *parts):
        if not parts:
            raise ValueError("No meshes to combine")
        uv = None
        if any(m.uv is not None for m in parts):
            if any(m.uv is None for m in parts):
                raise ValueError("All combined meshes must use the same vertex format")
            uv = np.concatenate([m.uv for m in parts])
        return cls(np.concatenate([m.triangles for m in parts]),
                   np.concatenate([m.colors for m in parts]),uv)


@dataclass(eq=False)
class Object3D:
    mesh: Mesh
    position: tuple = (0,0,0)
    yaw: float = 0
    solid: bool = False

    @classmethod
    def load(cls, path, *, color=(192,197,200), scale=1, **options):
        return cls(Mesh.load(path, color=color, scale=scale), **options)

    @classmethod
    def box(cls, size, color, **options):
        return cls(Mesh.box(size, color), **options)


class Track(Object3D):
    """Visual track surface. Place solid objects or colliders along the edges."""


@dataclass(eq=False)
class Vehicle(Object3D):
    max_speed: float = 100
    acceleration: float = 8.5
    grip: float = .85
    turn_rate: float = 88
    radius: float = .9


@dataclass(eq=False)
class Character:
    position: tuple = (0,0,0)
    yaw: float = 0
    speed: float = 5
    turn_rate: float = 105
    radius: float = .3


@dataclass(eq=False)
class ChaseCamera:
    target: Vehicle
    distance: float = 6
    height: float = 2.5
    pitch: float = 14


@dataclass(eq=False)
class FirstPersonCamera:
    target: Character
    height: float = 1.65
    view_model: Mesh | None = None
    zoom: float = 1.0


@dataclass(eq=False)
class BoxCollider:
    """Horizontal bounds in meters, shared by movement and sight lines."""
    x_min: float
    z_min: float
    x_max: float
    z_max: float


@dataclass(eq=False)
class Trigger:
    """Hide a marker and advance progress once on contact or a successful shot."""
    marker: Object3D
    radius: float = 1
    event: str = "enter"
    face_player: bool = False


@dataclass
class Scene:
    objects: list = field(default_factory=list)

    def add(self, *objects):
        for obj in objects:
            if not isinstance(obj, (Object3D, Character, ChaseCamera,
                                    FirstPersonCamera, BoxCollider, Trigger)):
                raise TypeError(f"Unsupported scene object: {type(obj).__name__}")
            if obj in self.objects:
                raise ValueError("Object already added to this scene")
            self.objects.append(obj)
        return self


@dataclass
class Game:
    target_fps: int = 20
    background: tuple = (105,180,215)
    scene: Scene = field(default_factory=Scene)
    culling: bool = True
    extension: object = None
    sound: object = None
    grade: object = None
    grid_size: int = 512
    atlas: object = None
    motion: object = None
    contacts: object = None
    hog: str | None = None
    product: str | None = None
    guards: object = None
    magazine: object = None

    def add(self, *objects):
        self.scene.add(*objects)
        return self

    def compile(self, name, *, profile=None):
        from .game_arm import compile_game
        return compile_game(self, name, profile=profile)

    def build(self, name, directory=None, *, profile=None):
        """Export the CE executable, source listing, layout, SD ZIP and VHD."""
        import json
        from .project import export
        result = self.compile(name, profile=profile)
        out = Path(directory) if directory is not None else Path("out") / name
        binary = export(out, name, result)
        (out/"game.json").write_text(json.dumps(result[3]["game"], indent=2)+"\n")
        return binary
