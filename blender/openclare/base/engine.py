"""The openclare engine, loaded from the native library that ships with the
add-on and called through its C interface (see crates/openclare-capi)."""

import contextlib
import ctypes
import hashlib
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

import numpy

# What the engine calls as each stage begins: the name of the stage and a
# pointer it was given, back; 0 to go on, anything else to stop.
ON_STAGE = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_char_p, ctypes.c_void_p)

# What the engine calls with what a stage shows of its work (see
# `openclare_remesh_watched`): path, kind, points, indices, counts, values,
# colour, and the pointer it was given.
_P, _S = ctypes.c_void_p, ctypes.c_size_t
ON_SHAPE = ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_uint32, _P, _S, _P, _S, _P, _S, _P, ctypes.c_uint32, _P)

# The kinds of shapes the engine shows (OPENCLARE_SHAPE_* in openclare.h).
SHAPE_LINES, SHAPE_POINTS, SHAPE_TRIANGLES, SHAPE_POLYGONS = 0, 1, 2, 3

_NAMES = {"linux": "libopenclare_capi.so", "darwin": "libopenclare_capi.dylib", "win32": "openclare_capi.dll"}
_library = None
# The most threads the engine computes on; 0: all those of the machine.
_threads = 0


class EngineError(RuntimeError):
    """The engine could not be loaded, or gave no mesh. `curves`: where it
    is a locked curve that could not be held, their indices among the curves
    given, and `cause`, why."""

    curves = ()
    cause = ""


# How the engine says that locked curves could not be held, numbered from 1
# among those it was given.
LOCKED_LET_GO = re.compile(r"locked curves? ([\d, ]+) could not be held \((.*?)\):")


def _own_copy(path):
    """A copy of the library at `path` under a name made from what it holds,
    in a folder of the user's own, which is what gets loaded.

    A library is known to the system by the path it was loaded from. When the
    add-on is updated in a Blender that has already used it, the file is
    replaced but the path is not, and asking for it again gives back the one
    already in memory: the new add-on then talks to the old engine, which
    takes its arguments for something else and makes nonsense of them. A name
    that changes with the contents is never taken for another. (And the file
    in the add-on's folder is then never held open, which lets a system that
    locks what it has loaded replace it.)"""
    held = path.read_bytes()
    digest = hashlib.sha256(held).hexdigest()[:16]
    owner = os.getuid() if hasattr(os, "getuid") else os.environ.get("USERNAME", "user")
    folder = Path(tempfile.gettempdir()) / f"openclare-engine-{owner}"
    folder.mkdir(mode=0o700, exist_ok=True)
    if hasattr(os, "getuid") and (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077):
        raise EngineError(f"{folder} is not a folder of this user alone: the engine is not loaded from it")
    copy = folder / f"{digest}-{path.name}"
    if not copy.exists() or hashlib.sha256(copy.read_bytes()).hexdigest()[:16] != digest:
        # Written beside, then put in place at once: never half a library.
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as fresh:
            fresh.write(held)
        os.replace(fresh.name, copy)
    for other in folder.glob(f"*-{path.name}"):
        if other != copy:
            # Those of earlier versions; one still in use somewhere stays.
            try:
                other.unlink()
            except OSError:
                pass
    return copy


def library():
    """The native library, loaded on first use."""
    global _library
    if _library is not None:
        return _library
    name = _NAMES.get(sys.platform)
    if name is None:
        raise EngineError(f"openclare has no engine for this system ({sys.platform})")
    path = Path(__file__).parent.parent / "lib" / name
    if not path.exists():
        raise EngineError(f"the openclare engine is missing: {path}")
    try:
        lib = ctypes.CDLL(str(_own_copy(path)))
    except OSError as error:
        raise EngineError(f"the openclare engine could not be loaded: {error}") from error

    pointer, size, text = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p
    lib.openclare_version.restype = text
    lib.openclare_set_threads.restype, lib.openclare_set_threads.argtypes = None, [size]
    lib.openclare_set_threads(_threads)
    lib.openclare_remesh.restype = pointer
    lib.openclare_remesh.argtypes = [
        pointer, size, pointer, size, pointer, size, pointer, pointer,
        pointer, size,
        pointer, pointer, pointer, size,
        pointer, pointer, size,
        text, text, ON_STAGE, pointer,
    ]
    lib.openclare_remesh_watched.restype = pointer
    lib.openclare_remesh_watched.argtypes = [
        pointer, size, pointer, size, pointer, size, pointer, pointer,
        pointer, size,
        pointer, pointer, pointer, size,
        pointer, pointer, size,
        text, text, ON_STAGE, ON_SHAPE, text, pointer,
        pointer, size, pointer, size,
        pointer,
    ]
    lib.openclare_hurry_new.restype = pointer
    lib.openclare_hurry_new.argtypes = []
    lib.openclare_hurry_set.restype = lib.openclare_hurry_free.restype = None
    lib.openclare_hurry_set.argtypes = lib.openclare_hurry_free.argtypes = [pointer]
    lib.openclare_result_ok.restype = ctypes.c_int32
    lib.openclare_result_error.restype = text
    lib.openclare_result_report.restype = text
    for count in ("vertex", "face", "corner"):
        function = getattr(lib, f"openclare_result_{count}_count")
        function.restype, function.argtypes = size, [pointer]
    lib.openclare_result_ok.argtypes = lib.openclare_result_error.argtypes = [pointer]
    lib.openclare_result_report.argtypes = lib.openclare_result_free.argtypes = [pointer]
    lib.openclare_result_copy_positions.argtypes = [pointer, pointer]
    lib.openclare_result_copy_faces.argtypes = [pointer, pointer, pointer]
    lib.openclare_result_copy_uv.restype = ctypes.c_int32
    lib.openclare_result_copy_uv.argtypes = [pointer, ctypes.c_uint32, pointer]
    for edges in ("seam", "hard_edge"):
        count, copy = getattr(lib, f"openclare_result_{edges}_count"), getattr(lib, f"openclare_result_copy_{edges}s")
        count.restype, count.argtypes = size, [pointer]
        copy.restype, copy.argtypes = None, [pointer, pointer]
    lib.openclare_result_crease_count.restype = size
    lib.openclare_result_crease_count.argtypes = [pointer]
    lib.openclare_result_curve_edge_count.restype = size
    lib.openclare_result_curve_edge_count.argtypes = [pointer]
    lib.openclare_result_copy_curve_edges.restype = None
    lib.openclare_result_copy_curve_edges.argtypes = [pointer, pointer, pointer]
    lib.openclare_result_pole_count.restype = size
    lib.openclare_result_pole_count.argtypes = [pointer]
    lib.openclare_result_copy_poles.restype = None
    lib.openclare_result_copy_poles.argtypes = [pointer, pointer, pointer, pointer, pointer, pointer]
    lib.openclare_result_copy_creases.restype = None
    lib.openclare_result_copy_creases.argtypes = [pointer, pointer, pointer]
    lib.openclare_result_copy_face_groups.restype = ctypes.c_int32
    lib.openclare_result_copy_face_groups.argtypes = [pointer, pointer]
    lib.openclare_result_free.restype = None
    lib.openclare_bake_height.restype = pointer
    lib.openclare_bake_height.argtypes = [
        pointer, pointer, size, pointer, pointer, size, pointer, size, pointer, size,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_float, ctypes.c_uint32,
    ]
    lib.openclare_bake_normal.restype = pointer
    lib.openclare_bake_normal.argtypes = [
        pointer, pointer, size, pointer, pointer, pointer, pointer, size, pointer, size, pointer, pointer, size,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_float, ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint32,
    ]
    lib.openclare_baked_ok.restype = ctypes.c_int32
    lib.openclare_baked_error.restype = lib.openclare_baked_report.restype = text
    lib.openclare_baked_ok.argtypes = lib.openclare_baked_error.argtypes = [pointer]
    lib.openclare_baked_report.argtypes = lib.openclare_baked_free.argtypes = [pointer]
    lib.openclare_baked_copy.restype = lib.openclare_baked_free.restype = None
    lib.openclare_baked_copy.argtypes = [pointer, pointer]
    lib.openclare_project_level.restype = pointer
    lib.openclare_project_level.argtypes = [
        pointer, size, pointer, size, pointer, pointer, size, pointer, size, pointer, pointer, size, pointer, size,
        ctypes.c_char_p,
    ]
    lib.openclare_level_ok.restype = ctypes.c_int32
    lib.openclare_level_error.restype = lib.openclare_level_report.restype = text
    lib.openclare_level_ok.argtypes = lib.openclare_level_error.argtypes = [pointer]
    lib.openclare_level_report.argtypes = lib.openclare_level_free.argtypes = [pointer]
    lib.openclare_level_copy_positions.restype = lib.openclare_level_copy_status.restype = None
    lib.openclare_level_free.restype = None
    lib.openclare_level_copy_positions.argtypes = lib.openclare_level_copy_status.argtypes = [pointer, pointer]
    lib.openclare_level_copy_missing.restype = lib.openclare_level_copy_verdict.restype = None
    lib.openclare_level_copy_missing.argtypes = lib.openclare_level_copy_verdict.argtypes = [pointer, pointer]
    lib.openclare_analyse.restype = pointer
    lib.openclare_analyse.argtypes = [pointer, size, pointer, size, ctypes.c_char_p, ctypes.c_char_p, pointer]
    lib.openclare_analysis_ok.restype = ctypes.c_int32
    lib.openclare_analysis_error.restype = text
    lib.openclare_analysis_ok.argtypes = lib.openclare_analysis_error.argtypes = [pointer]
    double = ctypes.POINTER(ctypes.c_double)
    lib.openclare_analysis_thin.restype = ctypes.c_int32
    lib.openclare_analysis_thin.argtypes = [pointer, ctypes.c_double, ctypes.c_double, double, double]
    lib.openclare_analysis_count.restype = ctypes.c_int32
    lib.openclare_analysis_count.argtypes = [pointer, ctypes.c_double, ctypes.c_double, double, double]
    lib.openclare_analysis_vertices.restype = ctypes.c_int32
    lib.openclare_analysis_vertices.argtypes = [pointer, ctypes.c_double, ctypes.c_double, pointer, pointer]
    lib.openclare_analysis_vertices_for.restype = ctypes.c_int32
    lib.openclare_analysis_vertices_for.argtypes = [pointer, ctypes.c_double, pointer]
    lib.openclare_analysis_free.restype = None
    lib.openclare_analysis_free.argtypes = [pointer]
    lib.openclare_hard_edges.restype = pointer
    lib.openclare_hard_edges.argtypes = [pointer, size, pointer, size, pointer, size, pointer, text, text]
    lib.openclare_hard_edges_ok.restype = ctypes.c_int32
    lib.openclare_hard_edges_error.restype = text
    for edges in ("kept", "left_out"):
        count = getattr(lib, f"openclare_hard_edges_{edges}_count")
        copy = getattr(lib, f"openclare_hard_edges_copy_{edges}")
        count.restype, count.argtypes = size, [pointer]
        copy.restype, copy.argtypes = None, [pointer, pointer]
    lib.openclare_hard_edges_ok.argtypes = lib.openclare_hard_edges_error.argtypes = [pointer]
    lib.openclare_hard_edges_free.restype = None
    lib.openclare_hard_edges_free.argtypes = [pointer]
    lib.openclare_hard_edge_finder.restype = pointer
    lib.openclare_hard_edge_finder.argtypes = [pointer, size, pointer, size, pointer, size]
    lib.openclare_hard_edge_finder_ok.restype = ctypes.c_int32
    lib.openclare_hard_edge_finder_error.restype = text
    lib.openclare_hard_edge_finder_ok.argtypes = lib.openclare_hard_edge_finder_error.argtypes = [pointer]
    lib.openclare_hard_edge_finder_find.restype = pointer
    lib.openclare_hard_edge_finder_find.argtypes = [pointer, pointer, text, text]
    lib.openclare_hard_edge_finder_free.restype = None
    lib.openclare_hard_edge_finder_free.argtypes = [pointer]
    lib.openclare_stop_new.restype = pointer
    lib.openclare_stop_new.argtypes = []
    lib.openclare_stop_set.restype = lib.openclare_stop_free.restype = None
    lib.openclare_stop_set.argtypes = lib.openclare_stop_free.argtypes = [pointer]
    lib.openclare_forms_until.restype = pointer
    lib.openclare_forms_until.argtypes = [pointer, size, pointer, size, pointer, size, pointer, ctypes.c_double, pointer]
    lib.openclare_forms_ok.restype = ctypes.c_int32
    lib.openclare_forms_error.restype = text
    lib.openclare_forms_ok.argtypes = lib.openclare_forms_error.argtypes = [pointer]
    lib.openclare_forms_vertex_count.restype = lib.openclare_forms_triangle_count.restype = size
    lib.openclare_forms_vertex_count.argtypes = lib.openclare_forms_triangle_count.argtypes = [pointer]
    lib.openclare_forms_copy.restype = None
    lib.openclare_forms_copy.argtypes = [pointer, pointer, pointer, pointer]
    lib.openclare_forms_free.restype, lib.openclare_forms_free.argtypes = None, [pointer]
    lib.openclare_surface.restype = pointer
    lib.openclare_surface.argtypes = [pointer, size, pointer, size, pointer, size]
    lib.openclare_surface_ok.restype = ctypes.c_int32
    lib.openclare_surface_error.restype = text
    lib.openclare_surface_ok.argtypes = lib.openclare_surface_error.argtypes = [pointer]
    lib.openclare_surface_free.restype, lib.openclare_surface_free.argtypes = None, [pointer]
    for name in ("exp", "log"):
        function = getattr(lib, f"openclare_surface_{name}")
        function.restype, function.argtypes = ctypes.c_int32, [pointer, pointer, pointer, pointer]
    lib.openclare_surface_lay.restype = pointer
    lib.openclare_surface_lay.argtypes = [pointer, pointer, pointer, pointer, pointer, size, ctypes.c_int32, ctypes.c_double]
    curve = [pointer, pointer, pointer, pointer, size, ctypes.c_int32]
    lib.openclare_surface_at.restype = ctypes.c_int32
    lib.openclare_surface_at.argtypes = [pointer, *curve, size, ctypes.c_double, ctypes.c_double, pointer]
    lib.openclare_surface_along.restype = ctypes.c_int32
    lib.openclare_surface_along.argtypes = [pointer, *curve, pointer, ctypes.c_double, pointer, pointer]
    lib.openclare_laid_point_count.restype = lib.openclare_laid_torn_count.restype = size
    lib.openclare_laid_point_count.argtypes = lib.openclare_laid_torn_count.argtypes = [pointer]
    lib.openclare_laid_copy_points.restype = lib.openclare_laid_copy_torn.restype = None
    lib.openclare_laid_copy_points.argtypes = lib.openclare_laid_copy_torn.argtypes = [pointer, pointer]
    lib.openclare_laid_free.restype, lib.openclare_laid_free.argtypes = None, [pointer]
    lib.openclare_patcher.restype = pointer
    lib.openclare_patcher.argtypes = [pointer, size, pointer, size, pointer, size]
    lib.openclare_patcher_ok.restype = lib.openclare_patches_ok.restype = ctypes.c_int32
    lib.openclare_patcher_error.restype = lib.openclare_patches_error.restype = text
    lib.openclare_patcher_ok.argtypes = lib.openclare_patcher_error.argtypes = [pointer]
    lib.openclare_patches_ok.argtypes = lib.openclare_patches_error.argtypes = [pointer]
    lib.openclare_patcher_free.restype = lib.openclare_patches_free.restype = None
    lib.openclare_patcher_free.argtypes = lib.openclare_patches_free.argtypes = [pointer]
    lib.openclare_patcher_fill.restype = pointer
    lib.openclare_patcher_fill.argtypes = [pointer, pointer, pointer, pointer, size, ctypes.c_double]
    for count in ("vertex", "quad", "patch", "border", "border_point"):
        function = getattr(lib, f"openclare_patches_{count}_count")
        function.restype, function.argtypes = size, [pointer]
    lib.openclare_patches_copy_mesh.restype = lib.openclare_patches_copy_patches.restype = None
    lib.openclare_patches_copy_mesh.argtypes = [pointer] * 4
    lib.openclare_patches_copy_patches.argtypes = [pointer] * 6
    lib.openclare_helix_edges.restype = ctypes.c_int64
    lib.openclare_helix_edges.argtypes = [pointer, size, pointer, size, pointer, size, pointer, size]
    _library = lib
    return lib


def version():
    return library().openclare_version().decode()


def set_threads(count):
    """Bounds the threads of the engine to `count` from the next computation
    on; 0 takes the bound away. Said before the library is loaded, it holds
    from when it is."""
    global _threads
    _threads = max(count, 0)
    if _library is not None:
        _library.openclare_set_threads(_threads)


# The layers of texture coordinates the engine can give with a mesh.
UV_LAYERS = {"grid": 0, "atlas": 1}
# What a guide curve is, as the engine's flags: its last point joins the
# first; the edges along it are hard edges of the result; the quads may let
# go of it (without, it is locked).
CURVE_CLOSED, CURVE_SHARP, CURVE_FREE = 1, 2, 4
# A line given after the curves, along hard edges found: none of them.
CURVE_HARD = 8


class Remeshed:
    """What a run gives: `positions` (three floats per vertex), `sizes` (the
    number of corners of each face), `corners` (the vertex of each corner),
    `report` (what the engine says of the run, as a dictionary), and what was
    asked for on top: `uv` (per layer name, two floats per corner), `seams`
    and `hard_edges` (two vertices per edge), `creases` (the same, and one
    weight per edge), `curve_edges` (the same, and the index of the curve
    each runs along), None when not asked for; `face_groups`, the group
    of the input each face lies in, None when the input came without groups;
    and `poles`, the irregular vertices of the result away from its borders:
    the point of the input each is on (three floats each), its valence, and
    the index of the pole given that it answers, -1 for a free one."""

    def __init__(self):
        self.positions = self.sizes = self.corners = None
        self.report, self.uv = {}, {}
        self.seams = self.hard_edges = self.creases = self.curve_edges = self.face_groups = None
        self.poles = None


class Hurry:
    """A wish, set from any thread, that the run given it end soon with the
    best it has found so far: the loops it has closed until then (see
    `remesh`). Free it with `free` once no run uses it."""

    def __init__(self):
        self.lib = library()
        self.handle = self.lib.openclare_hurry_new()
        self.is_set = False
        # Set from the main thread, freed by the thread of the run: never
        # both at once.
        self.lock = threading.Lock()

    def set(self):
        with self.lock:
            if self.handle:
                self.lib.openclare_hurry_set(self.handle)
                self.is_set = True

    def free(self):
        with self.lock:
            if self.handle:
                self.lib.openclare_hurry_free(self.handle)
                self.handle = None


class Stopped(EngineError):
    """What was computed was stopped before its end, as asked (`Stop`)."""


class Stop:
    """A wish, set from any thread, that what is computed with it be dropped:
    it ends soon, by `Stopped`. Set before it starts, it does not start."""

    def __init__(self):
        self.is_set, self.handle = False, None
        # Set from the main thread, handed to the engine and taken back by
        # the thread that computes: never both at once.
        self.lock = threading.Lock()

    def set(self):
        with self.lock:
            self.is_set = True
            if self.handle:
                library().openclare_stop_set(self.handle)

    @contextlib.contextmanager
    def handed(self):
        """The stop as the engine reads it, for as long as it computes."""
        lib = library()
        with self.lock:
            if self.is_set:
                raise Stopped("stopped on request")
            self.handle = lib.openclare_stop_new()
        try:
            yield self.handle
        finally:
            with self.lock:
                lib.openclare_stop_free(self.handle)
                self.handle = None


class Shape:
    """What a stage of a run shows of its work, copied out of the engine:
    `path` ("layout/cuts", then "/piece-007" on a model in pieces), `kind`
    (one of the SHAPE_ kinds), `positions` (n by 3), `indices` and `counts`
    as the kind says (or None), `values` (one per point, or None) and
    `colour` (red, green, blue, from 0 to 1)."""

    __slots__ = ("path", "kind", "positions", "indices", "counts", "values", "colour")

    def __init__(self, path, kind, positions, indices, counts, values, colour):
        self.path, self.kind, self.positions = path, kind, positions
        self.indices, self.counts, self.values, self.colour = indices, counts, values, colour


def _copied(address, count, ctype, dtype):
    """`count` numbers at `address`, copied into a numpy array (None for no
    address): the engine's arrays are valid during the call only."""
    if not address or count == 0:
        return None
    return numpy.ctypeslib.as_array(ctypes.cast(address, ctypes.POINTER(ctype)), shape=(count,)).astype(dtype)


def shape_of(path, kind, positions, position_count, indices, index_count, counts, count_count, values, colour):
    """The `Shape` the engine shows by these arguments of its call."""
    points = _copied(positions, 3 * position_count, ctypes.c_float, numpy.float32)
    return Shape(
        path.decode(),
        kind,
        numpy.zeros((0, 3), numpy.float32) if points is None else points.reshape(-1, 3),
        _copied(indices, index_count, ctypes.c_uint32, numpy.uint32),
        _copied(counts, count_count, ctypes.c_uint32, numpy.uint32),
        _copied(values, position_count, ctypes.c_float, numpy.float32),
        ((colour >> 16 & 255) / 255.0, (colour >> 8 & 255) / 255.0, (colour & 255) / 255.0),
    )


def remesh(
    positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count, preset, settings,
    density=None, on_stage=None, uv_layers=(), seams=False, hard_edges=False, creases=False, curves=(),
    groups=None, edges=None, curve_edges=False, poles=(), on_shape=None, stages=(), hurry=None, on_count=None,
    forms=None, hard=(),
):
    """Remeshes into quads the triangle mesh whose arrays sit at the addresses
    given: three floats per vertex at `positions`, three corners per triangle
    at `triangles`, the vertex of each corner at `corner_vertices`. They are
    read in place.

    `settings` maps setting names to values, on top of the preset. `density`
    is None or a numpy array of one 32-bit float per vertex, from 0 where the
    quads should be largest to 1 where they should be smallest.

    `curves` are guide curves, lines drawn on the surface for the quad mesh
    to have edges along: for each, its points (a numpy array of three floats
    per point), whether its last point joins the first, and whether the
    edges along it are to be hard edges of the result.

    `groups` is None or a numpy array of one unsigned 32-bit integer per
    triangle: the material of each, say. The result has a line of edges where
    two groups meet, and says which group each of its faces lies in.

    `edges` is None or a numpy array of unsigned 32-bit vertices, two per
    edge: edges of the mesh the result keeps as hard edges whatever their
    angle, as if a sharp curve ran through them (those marked sharp, say).

    `hard` are the hard edges found on the mesh, n by 2 by 3 floats: with the
    fitter `limit-surface`, those the result has edges along `curves` on are
    full creases. The engine is told of them with that fitter only.

    `poles` are poles placed by hand: for each, its point (three floats) and
    the valence, 3 or 5, the vertex of the result there is to have. The
    engine places the others freely.

    `on_stage`, if given, is called with the name of each stage as it begins
    ("cross field", or "piece 3 of 12: cross field"); the run stops if it
    returns something true, and `EngineError` says so. `on_count`, if given,
    is called with what a stage counted of what it made, by its name, and
    how many ("tris", 30164; "piece 3 of 12: poles", 148: see
    `openclare_remesh_watched`); the engine tells them among its stages,
    and `on_stage` is never called with one.

    `on_shape`, if given, is called with a `Shape` for each thing the
    `stages` named show of their work as they go ("cross-field",
    "singularities", "tracing", "layout", "quantization": see
    `openclare_remesh_watched`), from the thread the run goes on in.
    `hurry`, a `Hurry`, may be set while the run goes on: it then ends soon
    with the loops closed so far, and its report says `hurried = 1`.

    `forms` is None or the forms of the mesh, as `forms_of` gives them:
    (positions, triangles), numpy arrays of three 32-bit floats and three
    unsigned 32-bit vertices each, in the space the mesh is given in. The
    remesh is then decided on them, with no angle for hard edges, and the
    quads laid on the mesh.

    `uv_layers` names the layers of texture coordinates wanted, among
    "grid" and "atlas"; `seams` asks for the edges the atlas is cut along,
    `hard_edges` for those that run along a hard edge of the input,
    `creases` for those to keep sharp under subdivision, with their weights,
    `curve_edges` for those that run along a guide curve, with the index of
    the curve in `curves`.

    Returns a `Remeshed`.
    """
    lib = library()
    lines = "".join(f"{key} = {value}\n" for key, value in settings.items())
    if density is not None and (density.dtype != numpy.float32 or len(density) != vertex_count):
        raise EngineError(f"{len(density)} weights of type {density.dtype} for {vertex_count} vertices")
    if edges is not None and (edges.dtype != numpy.uint32 or len(edges) % 2):
        raise EngineError(f"{len(edges)} vertices of type {edges.dtype} for edges, two each")
    if groups is not None and (groups.dtype != numpy.uint32 or len(groups) != triangle_count):
        raise EngineError(f"{len(groups)} groups of type {groups.dtype} for {triangle_count} triangles")
    def told(stage, _):
        # Whatever goes wrong in the host's function must not unwind into
        # the engine: the run goes on.
        try:
            said = stage.decode()
            what, equals, value = said.rpartition(" = ")
            if equals and value.isdigit():
                if on_count is not None:
                    on_count(what, int(value))
                return 0
            return 1 if on_stage is not None and on_stage(said) else 0
        except Exception as error:  # noqa: BLE001
            print(f"openclare: {error!r} while being told of a stage")
            return 0

    # Each curve is (points, closed, sharp), and whether it is free to be let
    # go of; a curve that does not say is locked.
    curves = [
        (numpy.ascontiguousarray(curve[0], numpy.float32).reshape(-1, 3), curve[1], curve[2],
         len(curve) > 3 and bool(curve[3]))
        for curve in curves
    ]
    # The curves of fewer than two points are left out; the index of each
    # curve given to the engine is kept, to name it as the caller does.
    kept_curves = [index for index, curve in enumerate(curves) if len(curve[0]) >= 2]
    curves = [curves[index] for index in kept_curves]
    if curves:
        curve_points = numpy.concatenate([points for points, _, _, _ in curves])
        curve_sizes = numpy.array([len(points) for points, _, _, _ in curves], numpy.uint32)
        curve_flags = numpy.array(
            [CURVE_CLOSED * bool(closed) + CURVE_SHARP * bool(sharp) + CURVE_FREE * free
             for _, closed, sharp, free in curves],
            numpy.uint8,
        )
        if settings.get("fitter") == "limit-surface" and len(hard):
            hard = numpy.asarray(hard, numpy.float32).reshape(-1, 3)
            curve_points = numpy.concatenate([curve_points, hard])
            curve_sizes = numpy.append(curve_sizes, numpy.full(len(hard) // 2, 2, numpy.uint32))
            curve_flags = numpy.append(curve_flags, numpy.full(len(hard) // 2, CURVE_HARD, numpy.uint8))
        curve_arguments = (curve_points.ctypes.data, curve_sizes.ctypes.data, curve_flags.ctypes.data, len(curve_sizes))
    else:
        curve_arguments = (None, None, None, 0)

    if poles:
        pole_points = numpy.array([tuple(point) for point, _ in poles], numpy.float32).ravel()
        pole_valences = numpy.array([valence for _, valence in poles], numpy.uint8)
        pole_arguments = (pole_points.ctypes.data, pole_valences.ctypes.data, len(poles))
    else:
        pole_arguments = (None, None, 0)

    def shown(*arguments):
        # As for the stages: nothing the host does wrong unwinds into the
        # engine.
        try:
            on_shape(shape_of(*arguments[:-1]))
        except Exception as error:  # noqa: BLE001
            print(f"openclare: {error!r} while being shown a stage")

    if forms is not None:
        forms = (numpy.ascontiguousarray(forms[0], numpy.float32), numpy.ascontiguousarray(forms[1], numpy.uint32))
        forms_arguments = (forms[0].ctypes.data, len(forms[0]), forms[1].ctypes.data, len(forms[1]))
    else:
        forms_arguments = (None, 0, None, 0)

    # Kept in variables: the engine calls them for as long as the run lasts.
    callback = ON_STAGE(told) if on_stage or on_count else ON_STAGE()
    show = ON_SHAPE(shown) if on_shape else ON_SHAPE()
    result = lib.openclare_remesh_watched(
        positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count,
        None if density is None else density.ctypes.data,
        None if groups is None else groups.ctypes.data,
        None if edges is None else edges.ctypes.data, 0 if edges is None else len(edges) // 2,
        *curve_arguments,
        *pole_arguments,
        preset.encode(), lines.encode(), callback, show, ",".join(stages).encode() if on_shape else None,
        hurry.handle if hurry is not None else None, *forms_arguments, None,
    )
    try:
        if not lib.openclare_result_ok(result):
            message = lib.openclare_result_error(result).decode()
            error = EngineError(message)
            said = LOCKED_LET_GO.search(message)
            if said is not None:
                numbers = [int(n) for n in said.group(1).replace(" ", "").split(",") if n]
                error.curves = [kept_curves[n - 1] for n in numbers if 0 < n <= len(kept_curves)]
                error.cause = said.group(2)
            raise error
        out = Remeshed()
        out.positions = numpy.empty(3 * lib.openclare_result_vertex_count(result), numpy.float32)
        out.sizes = numpy.empty(lib.openclare_result_face_count(result), numpy.uint32)
        out.corners = numpy.empty(lib.openclare_result_corner_count(result), numpy.uint32)
        lib.openclare_result_copy_positions(result, out.positions.ctypes.data)
        lib.openclare_result_copy_faces(result, out.sizes.ctypes.data, out.corners.ctypes.data)
        for line in lib.openclare_result_report(result).decode().splitlines():
            key, _, value = line.partition(" = ")
            out.report[key] = value
        for name in uv_layers:
            coordinates = numpy.empty(2 * len(out.corners), numpy.float32)
            if not lib.openclare_result_copy_uv(result, UV_LAYERS[name], coordinates.ctypes.data):
                raise EngineError(f"the engine has no layer of texture coordinates named '{name}'")
            out.uv[name] = coordinates
        if groups is not None:
            face_groups = numpy.empty(len(out.sizes), numpy.uint32)
            if lib.openclare_result_copy_face_groups(result, face_groups.ctypes.data):
                out.face_groups = face_groups
        count = lib.openclare_result_pole_count(result)
        out.poles = (
            numpy.empty(3 * count, numpy.float32), numpy.empty(count, numpy.uint8), numpy.empty(count, numpy.int32)
        )
        lib.openclare_result_copy_poles(
            result, None, None, out.poles[0].ctypes.data, out.poles[1].ctypes.data, out.poles[2].ctypes.data
        )
        if seams:
            out.seams = numpy.empty(2 * lib.openclare_result_seam_count(result), numpy.uint32)
            lib.openclare_result_copy_seams(result, out.seams.ctypes.data)
        if hard_edges:
            out.hard_edges = numpy.empty(2 * lib.openclare_result_hard_edge_count(result), numpy.uint32)
            lib.openclare_result_copy_hard_edges(result, out.hard_edges.ctypes.data)
        if creases:
            count = lib.openclare_result_crease_count(result)
            out.creases = (numpy.empty(2 * count, numpy.uint32), numpy.empty(count, numpy.float32))
            lib.openclare_result_copy_creases(result, out.creases[0].ctypes.data, out.creases[1].ctypes.data)
        if curve_edges:
            count = lib.openclare_result_curve_edge_count(result)
            out.curve_edges = (numpy.empty(2 * count, numpy.uint32), numpy.empty(count, numpy.uint32))
            lib.openclare_result_copy_curve_edges(result, out.curve_edges[0].ctypes.data, out.curve_edges[1].ctypes.data)
            out.curve_edges = (out.curve_edges[0], numpy.array(kept_curves, numpy.uint32)[out.curve_edges[1]])
        return out
    finally:
        lib.openclare_result_free(result)


def helix_edges(positions, face_sizes, corners, edge_count):
    """The edges of a quad mesh on its helices (`openclare_helix_edges`), as
    an array of vertex pairs, from its vertices (`positions`, three 32-bit
    floats each), the number of corners of each face and the vertex of each
    corner (32-bit unsigned), face after face; `edge_count` edges of the
    mesh at most are. None if the mesh is not a consistently oriented
    manifold."""
    lib = library()
    positions = numpy.ascontiguousarray(positions, numpy.float32).reshape(-1)
    face_sizes = numpy.ascontiguousarray(face_sizes, numpy.uint32)
    corners = numpy.ascontiguousarray(corners, numpy.uint32)
    edges = numpy.empty((max(edge_count, 1), 2), numpy.uint32)
    found = lib.openclare_helix_edges(
        positions.ctypes.data, len(positions) // 3, face_sizes.ctypes.data, len(face_sizes), corners.ctypes.data,
        len(corners), edges.ctypes.data, edge_count,
    )
    if found < 0:
        return None
    return edges[:min(found, edge_count)].copy()


def hard_edges(
    positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count, preset, settings, density=None
):
    """The hard edges a remesh with the same arguments would follow, found
    by the engine without remeshing, by the same code and at the size of the
    quads it would make: the arguments are those of `remesh`, read in place.

    Returns two numpy arrays of unsigned 32-bit vertices, two per edge: the
    edges kept (sharper than the angle of the hard edges and still sharp at
    the size of the quads; open borders are not among them), and those
    sharper than the angle left out (the grain of a sculpt)."""
    lib = library()
    lines = "".join(f"{key} = {value}\n" for key, value in settings.items())
    if density is not None and (density.dtype != numpy.float32 or len(density) != vertex_count):
        raise EngineError(f"{len(density)} weights of type {density.dtype} for {vertex_count} vertices")
    found = lib.openclare_hard_edges(
        positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count,
        None if density is None else density.ctypes.data, preset.encode(), lines.encode(),
    )
    return _edges_of(lib, found)


def _edges_of(lib, found):
    """The edges kept and left out of the handle `found`, which is freed."""
    try:
        if not lib.openclare_hard_edges_ok(found):
            raise EngineError(lib.openclare_hard_edges_error(found).decode())
        kept = numpy.empty(2 * lib.openclare_hard_edges_kept_count(found), numpy.uint32)
        left_out = numpy.empty(2 * lib.openclare_hard_edges_left_out_count(found), numpy.uint32)
        lib.openclare_hard_edges_copy_kept(found, kept.ctypes.data)
        lib.openclare_hard_edges_copy_left_out(found, left_out.ctypes.data)
        return kept, left_out
    finally:
        lib.openclare_hard_edges_free(found)


class HardEdgeFinder:
    """One mesh whose hard edges are found again and again under other
    settings, as `hard_edges` finds them: what depends on the mesh alone is
    done once, by the engine, which keeps it. Used by one thread at a time."""

    def __init__(self, positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count):
        """The arguments are the first six of `hard_edges`, read in place
        and copied by the engine."""
        self._lib = library()
        self.vertices = vertex_count
        self._handle = self._lib.openclare_hard_edge_finder(
            positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count
        )
        if not self._lib.openclare_hard_edge_finder_ok(self._handle):
            error = self._lib.openclare_hard_edge_finder_error(self._handle).decode()
            self._lib.openclare_hard_edge_finder_free(self._handle)
            self._handle = None
            raise EngineError(error)

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.openclare_hard_edge_finder_free(self._handle)
            self._handle = None

    def find(self, preset, settings, density=None):
        """What `hard_edges` gives for the mesh with these arguments."""
        if density is not None and (density.dtype != numpy.float32 or len(density) != self.vertices):
            raise EngineError(f"{len(density)} weights of type {density.dtype} for {self.vertices} vertices")
        lines = "".join(f"{key} = {value}\n" for key, value in settings.items())
        found = self._lib.openclare_hard_edge_finder_find(
            self._handle, None if density is None else density.ctypes.data, preset.encode(), lines.encode()
        )
        return _edges_of(self._lib, found)


def forms(positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count, held, detail, stop):
    """The forms of a mesh at `detail` (in its own units): the mesh with
    every detail smaller than that smoothed out, a triangle mesh of its own
    (docs/INSPECT.md, Forms). The mesh is given as to `hard_edges`, read in
    place; `held` is None or the address of a byte per vertex, not 0 for a
    vertex of a face too large to carry such a detail, which stays; `stop`, a
    `Stop`, may be set meanwhile, and `Stopped` is raised soon after. Returns
    three numpy arrays: the positions of the forms (n by 3, 32-bit floats),
    the point of the mesh nearest to each (n by 3), and their triangles (m by
    3, unsigned 32-bit)."""
    lib = library()
    with stop.handed() as handle:
        made = lib.openclare_forms_until(
            positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count, held, float(detail),
            handle,
        )
    try:
        if stop.is_set:
            raise Stopped("stopped on request")
        if not lib.openclare_forms_ok(made):
            raise EngineError(lib.openclare_forms_error(made).decode())
        vertices, faces = lib.openclare_forms_vertex_count(made), lib.openclare_forms_triangle_count(made)
        at = numpy.empty((vertices, 3), numpy.float32)
        on_source = numpy.empty((vertices, 3), numpy.float32)
        triangles_made = numpy.empty((faces, 3), numpy.uint32)
        lib.openclare_forms_copy(made, at.ctypes.data, on_source.ctypes.data, triangles_made.ctypes.data)
        return at, on_source, triangles_made
    finally:
        lib.openclare_forms_free(made)


# Why a patch is left empty, by what the engine says of it
# (OPENCLARE_PATCH_* of openclare.h).
PATCH_STATES = ("filled", "more than six sides", "opposite sides differ", "sides too uneven", "odd",
                "a border passes a node twice", "three borders or more: join its borders with a curve")


class Patched:
    """The patches the loops close, as the engine filled them: `positions`
    (n by 3) and `quads` (m by 4) of one mesh, the patch of each quad, and
    for each patch found its state (an index into `PATCH_STATES`), its
    number of sides and its borders, each k by 3: one for a disk, two for a
    ring, as many as it has for a region left red."""

    def __init__(self, positions, quads, quad_patches, states, sides, borders):
        self.positions, self.quads, self.quad_patches = positions, quads, quad_patches
        self.states, self.sides, self.borders = states, sides, borders


class Patcher:
    """A mesh to fill the patches drawn on it, again at each change of the
    loops (docs/PATCHES.md): taken in once by the engine. Used by one
    thread at a time."""

    def __init__(self, positions, vertex_count, triangles, triangle_count, corner_vertices=None, corner_count=0):
        """The mesh as `hard_edges` takes it, read in place and copied."""
        self._lib = library()
        self._handle = self._lib.openclare_patcher(
            positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count
        )
        if not self._lib.openclare_patcher_ok(self._handle):
            error = self._lib.openclare_patcher_error(self._handle).decode()
            self._lib.openclare_patcher_free(self._handle)
            self._handle = None
            raise EngineError(error)

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.openclare_patcher_free(self._handle)
            self._handle = None

    def fill(self, curves, size):
        """The patches `curves` close, filled with quads of about `size`:
        each curve its points (n by 3) and whether it closes."""
        import numpy

        curves = [(numpy.ascontiguousarray(points, numpy.float32).reshape(-1, 3), closed) for points, closed in curves]
        points = numpy.concatenate([p for p, _ in curves]) if curves else numpy.zeros((0, 3), numpy.float32)
        points = numpy.ascontiguousarray(points, numpy.float32)
        sizes = numpy.array([len(p) for p, _ in curves], numpy.uint32)
        flags = numpy.array([1 if closed else 0 for _, closed in curves], numpy.uint8)
        lib = self._lib
        made = lib.openclare_patcher_fill(
            self._handle, points.ctypes.data, sizes.ctypes.data, flags.ctypes.data, len(curves), float(size)
        )
        try:
            if not lib.openclare_patches_ok(made):
                raise EngineError(lib.openclare_patches_error(made).decode())
            positions = numpy.empty((lib.openclare_patches_vertex_count(made), 3), numpy.float32)
            quads = numpy.empty((lib.openclare_patches_quad_count(made), 4), numpy.uint32)
            quad_patches = numpy.empty(len(quads), numpy.uint32)
            lib.openclare_patches_copy_mesh(made, positions.ctypes.data, quads.ctypes.data, quad_patches.ctypes.data)
            count = lib.openclare_patches_patch_count(made)
            states, sides = numpy.empty(count, numpy.uint8), numpy.empty(count, numpy.uint32)
            border_counts = numpy.empty(count, numpy.uint32)
            border_sizes = numpy.empty(lib.openclare_patches_border_count(made), numpy.uint32)
            border = numpy.empty((lib.openclare_patches_border_point_count(made), 3), numpy.float32)
            lib.openclare_patches_copy_patches(
                made, states.ctypes.data, sides.ctypes.data, border_counts.ctypes.data, border_sizes.ctypes.data,
                border.ctypes.data
            )
        finally:
            lib.openclare_patches_free(made)
        each = numpy.split(border, numpy.cumsum(border_sizes)[:-1]) if len(border_sizes) else []
        starts = numpy.concatenate([[0], numpy.cumsum(border_counts)]).astype(int)
        borders = [each[starts[k]:starts[k + 1]] for k in range(count)]
        return Patched(positions, quads, quad_patches, states, sides, borders)


class Surface:
    """A mesh to draw loops on as on a sheet of paper (docs/SURFACE_BEZIER.md):
    taken in once by the engine, asked at each move of the mouse. A curve is
    the add-on's: a list of (point, left, right, corner), its handles as the
    places they point to; the engine takes them as tangent vectors. Used by
    one thread at a time."""

    def __init__(self, positions, vertex_count, triangles, triangle_count, corner_vertices=None, corner_count=0):
        """The mesh as `hard_edges` takes it, read in place and copied."""
        self._lib = library()
        self._handle = self._lib.openclare_surface(
            positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count
        )
        if not self._lib.openclare_surface_ok(self._handle):
            error = self._lib.openclare_surface_error(self._handle).decode()
            self._lib.openclare_surface_free(self._handle)
            self._handle = None
            raise EngineError(error)

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.openclare_surface_free(self._handle)
            self._handle = None

    def _walk(self, name, point, other):
        three = ctypes.c_double * 3
        out = three()
        done = getattr(self._lib, f"openclare_surface_{name}")(
            self._handle, three(*point), three(*other), out
        )
        return tuple(out) if done else None

    def exp(self, point, tangent):
        """Where a handle `tangent` at `point` ends on the surface."""
        return self._walk("exp", point, tangent)

    def log(self, point, target):
        """The tangent at `point` whose end on the surface is `target`."""
        return self._walk("log", point, target)

    @staticmethod
    def _curve(curve, closed):
        """The add-on's `curve` as the engine takes it: points, tangents,
        corners, count, closed."""
        count = len(curve)
        floats = ctypes.c_double * (3 * count)
        points = floats(*(x for control in curve for x in control[0]))
        lefts = floats(*(h - p for control in curve for h, p in zip(control[1], control[0])))
        rights = floats(*(h - p for control in curve for h, p in zip(control[2], control[0])))
        corners = (ctypes.c_uint8 * count)(*(1 if control[3] else 0 for control in curve))
        return points, lefts, rights, corners, count, int(bool(closed))

    def at(self, curve, closed, segment, s, step):
        """The place `s` of the way (0 to 1, by length along its line laid
        with `step`) along segment `segment` of the add-on's `curve`: where
        the end of a T pin rests (docs/MESH_OVERLAY.md). None if it has no such
        segment."""
        if len(curve) < 2 or segment < 0:
            return None
        place = (ctypes.c_double * 3)()
        done = self._lib.openclare_surface_at(self._handle, *self._curve(curve, closed), segment, s, step, place)
        return tuple(place) if done else None

    def along(self, curve, closed, position, step):
        """The segment of the add-on's `curve` whose line passes nearest
        `position`, and how far along it (0 to 1, by length): `at`'s other
        way. None for fewer than two control points."""
        if len(curve) < 2:
            return None
        segment, s = ctypes.c_size_t(), ctypes.c_double()
        done = self._lib.openclare_surface_along(self._handle, *self._curve(curve, closed),
                                                 (ctypes.c_double * 3)(*position), step, ctypes.byref(segment),
                                                 ctypes.byref(s))
        return (segment.value, s.value) if done else None

    def lay(self, curve, closed, step):
        """The line of the add-on's `curve` on the surface, as points about
        `step` apart (a closed one does not repeat its first), and the
        indices of the segments that could not be laid."""
        if len(curve) < 2:
            return [], []
        laid = self._lib.openclare_surface_lay(self._handle, *self._curve(curve, closed), step)
        try:
            many = self._lib.openclare_laid_point_count(laid)
            line = (ctypes.c_double * (3 * many))()
            self._lib.openclare_laid_copy_points(laid, line)
            torn = (ctypes.c_uint32 * self._lib.openclare_laid_torn_count(laid))()
            self._lib.openclare_laid_copy_torn(laid, torn)
            return [tuple(line[3 * k:3 * k + 3]) for k in range(many)], list(torn)
        finally:
            self._lib.openclare_laid_free(laid)


def bake_height(positions, normals, triangles, uvs, source_positions, source_triangles, width, height, reach, padding=4):
    """Bakes the relief of a detailed surface onto the texture of a plainer
    one: how far the source is from the target along the normal of the
    target, signed, for each texel.

    The target is numpy arrays: `positions` and `normals` (three 32-bit
    floats per vertex), `triangles` (three unsigned 32-bit vertices per
    triangle) and `uvs` (two 32-bit floats per corner of each triangle,
    (0, 0) at the bottom left of the texture). The source is
    `source_positions` and `source_triangles`, likewise. The source is
    looked for no farther than `reach`; `padding` texels round the faces
    are filled from their neighbours.

    Returns the heights, a numpy array of `height` rows of `width` 32-bit
    floats from the bottom row up (not a number where no face lies), and
    what the engine says of the bake, as a dictionary.
    """
    vertices, faces = _count(positions), _count(triangles)
    source_vertices, source_faces = _count(source_positions), _count(source_triangles)
    arrays = [
        _flat(positions, numpy.float32, 3, vertices), _flat(normals, numpy.float32, 3, vertices),
        _flat(triangles, numpy.uint32, 3, faces), _flat(uvs, numpy.float32, 6, faces),
        _flat(source_positions, numpy.float32, 3, source_vertices),
        _flat(source_triangles, numpy.uint32, 3, source_faces),
    ]
    at = [array.ctypes.data for array in arrays]
    baked = library().openclare_bake_height(
        at[0], at[1], vertices, at[2], at[3], faces, at[4], source_vertices, at[5], source_faces,
        int(width), int(height), float(reach), int(padding),
    )
    return _baked(baked, (int(height), int(width)))


def bake_normal(positions, normals, triangles, uvs, corner_normals, source_positions, source_triangles, source_normals,
                width, height, reach, padding=4, corner_tangents=None, green_down=False, samples=1):
    """Bakes the normals of a detailed surface into a texture for a plainer
    one: a normal map in tangent space, in the frame of MikkTSpace.

    `positions`, `normals`, `triangles`, `uvs`, `source_positions`,
    `source_triangles`, `width`, `height`, `reach` and `padding` are those of
    `bake_height`: the source is looked for along `normals`, one per vertex.
    `corner_normals` and `source_normals` are what the two surfaces are
    shaded with, hard edges and flat faces included: three 32-bit floats per
    corner of each triangle, as `Mesh.corner_normals` has them.

    `corner_tangents` is, per corner of each triangle, the tangent and the
    sign of the bitangent (four 32-bit floats), as `Mesh.calc_tangents` leaves
    them on the loops; without it, they are those of MikkTSpace on
    `triangles`. The green looks up the texture (OpenGL: Blender, Unity), or
    down with `green_down` (DirectX: Unreal). Each texel holds the mean of
    `samples` readings a side of it, 1 to 8: 1 reads it once, at its centre.

    Returns the colours, a numpy array of `height` rows of `width` times red,
    green and blue, 32-bit floats from 0 to 1, from the bottom row up (not
    numbers where no face lies), and what the engine says of the bake, as a
    dictionary.
    """
    vertices, faces = _count(positions), _count(triangles)
    source_vertices, source_faces = _count(source_positions), _count(source_triangles)
    arrays = [
        _flat(positions, numpy.float32, 3, vertices), _flat(normals, numpy.float32, 3, vertices),
        _flat(triangles, numpy.uint32, 3, faces), _flat(uvs, numpy.float32, 6, faces),
        _flat(corner_normals, numpy.float32, 9, faces),
        _flat(source_positions, numpy.float32, 3, source_vertices),
        _flat(source_triangles, numpy.uint32, 3, source_faces), _flat(source_normals, numpy.float32, 9, source_faces),
    ]
    at = [array.ctypes.data for array in arrays]
    tangents = None if corner_tangents is None else _flat(corner_tangents, numpy.float32, 12, faces)
    baked = library().openclare_bake_normal(
        at[0], at[1], vertices, at[2], at[3], at[4], None if tangents is None else tangents.ctypes.data, faces,
        at[5], source_vertices, at[6], at[7], source_faces,
        int(width), int(height), float(reach), int(padding), int(bool(green_down)), int(samples),
    )
    return _baked(baked, (int(height), int(width), 3))


def _count(array):
    """How many vertices, or triangles, `array` has, three numbers each."""
    return len(array.reshape(-1)) // 3


def _flat(array, kind, per, count):
    """`array` as the engine reads it: `per` numbers for each of `count`."""
    array = numpy.ascontiguousarray(array, dtype=kind).reshape(-1)
    if len(array) != per * count:
        raise EngineError(f"{len(array)} numbers where {per} for each of {count} were expected")
    return array


def _baked(baked, shape):
    """The texture of the handle `baked`, as an array of `shape`, and what the
    engine says of it, as a dictionary; frees the handle."""
    lib = library()
    try:
        if not lib.openclare_baked_ok(baked):
            raise EngineError(lib.openclare_baked_error(baked).decode())
        report = dict(line.split(" = ", 1) for line in lib.openclare_baked_report(baked).decode().splitlines())
        texture = numpy.empty(shape, dtype=numpy.float32)
        lib.openclare_baked_copy(baked, texture.ctypes.data)
    finally:
        lib.openclare_baked_free(baked)
    return texture, report


def project_level(positions, quads, source_positions, source_triangles, crease_edges=None, crease_weights=None,
                  settings="", cage_face=None, cage_faces=0, previous_missing=None):
    """Places a subdivision level on its source, as the Multires of the PRO
    edition does after each subdivision: each vertex onto the side of the
    source that faces its way, no farther than its reach, a vertex inside a
    creased line onto the source's hard edges, faces that fold taken back.

    The level is numpy arrays: `positions` (three 32-bit floats per vertex)
    and `quads` (four unsigned 32-bit vertices per face), with its creased
    edges if any, `crease_edges` (two vertices each) and `crease_weights`
    (a 32-bit float each). The source is `source_positions` and
    `source_triangles`. `settings` is `key = value` lines (reach, far,
    stretch, hug, tilt, crease_angle, samples, seed, target, stall, stuck);
    `samples = 0` skips the measure.

    `cage_face`, for each face of the level the face of the cage it was
    subdivided from, of `cage_faces`, has the missing detail measured over
    each cage face too; `previous_missing` is what that gave for the level
    below, None for the first level.

    Returns the placed positions (vertices × 3, 32-bit floats), what became
    of each vertex (a byte each: 0 moved, 1 onto a hard edge, 2 stopped by
    the reach, 3 nothing found, 4 taken back, 5 held), and what the engine
    says, as a dictionary of texts (`advice`: done, more or denser). With
    `cage_face` and the level measured, the dictionary also holds
    `cage_missing`, what the level misses over each cage face (32-bit
    floats, % of the diagonal), and `cage_verdict`, what each calls for (a
    byte each: 0 below the target, 1 another level helps, 2 more quads round
    it in the cage).
    """
    def flat(array, kind, per):
        array = numpy.ascontiguousarray(array, dtype=kind).reshape(-1)
        if len(array) % per:
            raise EngineError(f"{len(array)} numbers, not a multiple of {per}")
        return array

    level, faces = flat(positions, numpy.float32, 3), flat(quads, numpy.uint32, 4)
    source, triangles = flat(source_positions, numpy.float32, 3), flat(source_triangles, numpy.uint32, 3)
    edges = flat(numpy.zeros(0) if crease_edges is None else crease_edges, numpy.uint32, 2)
    weights = flat(numpy.zeros(0) if crease_weights is None else crease_weights, numpy.float32, 1)
    if len(weights) != len(edges) // 2:
        raise EngineError(f"{len(edges) // 2} creased edges and {len(weights)} weights")
    vertices = len(level) // 3
    owners = None if cage_face is None else flat(cage_face, numpy.uint32, 1)
    if owners is not None and len(owners) != len(faces) // 4:
        raise EngineError(f"{len(owners)} cage faces named for {len(faces) // 4} faces")
    below = None if previous_missing is None else flat(previous_missing, numpy.float32, 1)
    if below is not None and (owners is None or len(below) != cage_faces):
        raise EngineError(f"the level below is measured over {len(below)} cage faces, not {cage_faces}")
    lib = library()
    placed = lib.openclare_project_level(
        level.ctypes.data, vertices, faces.ctypes.data, len(faces) // 4,
        edges.ctypes.data if len(edges) else None, weights.ctypes.data if len(weights) else None, len(weights),
        None if owners is None else owners.ctypes.data, cage_faces if owners is not None else 0,
        None if below is None else below.ctypes.data,
        source.ctypes.data, len(source) // 3, triangles.ctypes.data, len(triangles) // 3, settings.encode(),
    )
    try:
        if not lib.openclare_level_ok(placed):
            raise EngineError(lib.openclare_level_error(placed).decode())
        report = dict(line.split(" = ", 1) for line in lib.openclare_level_report(placed).decode().splitlines())
        out = numpy.empty(3 * vertices, dtype=numpy.float32)
        status = numpy.empty(vertices, dtype=numpy.uint8)
        lib.openclare_level_copy_positions(placed, out.ctypes.data)
        lib.openclare_level_copy_status(placed, status.ctypes.data)
        if owners is not None and "advice" in report:
            report["cage_missing"] = numpy.zeros(cage_faces, dtype=numpy.float32)
            report["cage_verdict"] = numpy.zeros(cage_faces, dtype=numpy.uint8)
            lib.openclare_level_copy_missing(placed, report["cage_missing"].ctypes.data)
            lib.openclare_level_copy_verdict(placed, report["cage_verdict"].ctypes.data)
    finally:
        lib.openclare_level_free(placed)
    return out.reshape(-1, 3), status, report


class Analysis:
    """What a shape calls for, measured once by the engine: how many quads a
    largest and a smallest quad make of it is then told at once, as often as
    wanted, in the units of the arrays it was given."""

    def __init__(self, positions, triangles, preset, settings, density=None):
        """`positions`: a numpy array of three 32-bit floats per vertex;
        `triangles`: three unsigned 32-bit vertices per triangle; `settings`
        maps setting names to values, on top of the `preset`; `density` is
        None or one 32-bit float per vertex."""
        self._lib = library()
        self._positions = numpy.ascontiguousarray(positions, dtype=numpy.float32).reshape(-1)
        self._triangles = numpy.ascontiguousarray(triangles, dtype=numpy.uint32).reshape(-1)
        self.vertices = len(self._positions) // 3
        if density is not None and (density.dtype != numpy.float32 or len(density) != self.vertices):
            raise EngineError(f"{len(density)} weights of type {density.dtype} for {self.vertices} vertices")
        lines = "".join(f"{key} = {value}\n" for key, value in settings.items())
        self._handle = self._lib.openclare_analyse(
            self._positions.ctypes.data, self.vertices, self._triangles.ctypes.data, len(self._triangles) // 3,
            preset.encode(), lines.encode(), None if density is None else density.ctypes.data,
        )
        if not self._lib.openclare_analysis_ok(self._handle):
            error = self._lib.openclare_analysis_error(self._handle).decode()
            self._lib.openclare_analysis_free(self._handle)
            self._handle = None
            raise EngineError(error)

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.openclare_analysis_free(self._handle)
            self._handle = None

    def thin(self, largest, smallest):
        """The share of the surface (0 to 1) on parts that ask for quads
        smaller than the largest to go round them, and the share of those
        that get the quads round them asked for."""
        share, served = ctypes.c_double(), ctypes.c_double()
        if not self._lib.openclare_analysis_thin(
            self._handle, float(largest), float(smallest), ctypes.byref(share), ctypes.byref(served)
        ):
            raise EngineError(f"quads from {smallest} to {largest}: thin parts cannot be told")
        return share.value, served.value

    def count(self, largest, smallest):
        """How many quads, and the share of the surface (0 to 1) that calls
        for quads smaller than the smallest."""
        quads, below = ctypes.c_double(), ctypes.c_double()
        if not self._lib.openclare_analysis_count(
            self._handle, float(largest), float(smallest), ctypes.byref(quads), ctypes.byref(below)
        ):
            raise EngineError(f"quads from {smallest} to {largest} cannot be counted")
        return quads.value, below.value

    def at_vertices(self, largest, smallest):
        """For each vertex: the edge its quads would have (not a number where
        nothing could be measured), and whether its shape calls for smaller
        ones than the smallest. Two numpy arrays."""
        sizes = numpy.empty(self.vertices, numpy.float32)
        coarser = numpy.empty(self.vertices, numpy.uint8)
        if not self._lib.openclare_analysis_vertices(
            self._handle, float(largest), float(smallest), sizes.ctypes.data, coarser.ctypes.data
        ):
            raise EngineError(f"quads from {smallest} to {largest} cannot be sized")
        return sizes, coarser.astype(bool)

    def at_vertices_for(self, quads):
        """For each vertex: the edge its quads would have with `quads` quads
        asked for, as a number and not as sizes (not a number where nothing
        could be measured). A numpy array."""
        sizes = numpy.empty(self.vertices, numpy.float32)
        if not self._lib.openclare_analysis_vertices_for(self._handle, float(quads), sizes.ctypes.data):
            raise EngineError(f"{quads} quads cannot be sized")
        return sizes
