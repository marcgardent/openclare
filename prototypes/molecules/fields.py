"""Continuous fields on the source, measured at the scale of a quad.

sharpness: for every source vertex, the spread of the normals in a disk the size of a quad, as the
eigenvalues l1 >= l2 >= l3 of the area-weighted normal tensor (they sum to 1). A flat disk has one
direction (l2 = l3 = 0), a disk across an edge has two (l2 > 0), a disk on a corner three (l3 > 0).
Noise smaller than the disk averages out. The eigenvector of l3 is the direction along which the
normal changes least: along an edge, or along the line of least curvature.

cross field: one direction per face, up to quarter turns, stored as z = exp(4i angle) in a frame of
the face. It is the smoothest such field (Knoppel et al. 2013) pulled towards the least-change
direction of each vertex, with the weight (l2 - l3) / l1: about 1/2 on a right-angled edge, small on
a gentle anisotropic curvature, 0 on a flat or on an umbilic (a sphere). No angle threshold anywhere.
"""

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import eigsh, splu
from scipy.spatial import cKDTree


def normal_tensor(surface, radius):
    """Per vertex: eigenvalues (n, 3) descending and eigenvectors (n, 3, 3), columns matching."""
    centroid = surface.vertices[surface.faces].mean(1)
    tree = cKDTree(centroid)
    near = tree.query_ball_point(surface.vertices, radius)
    nf = surface.face_normals
    area = surface.face_areas
    outer = nf[:, :, None] * nf[:, None, :] * area[:, None, None]
    T = np.zeros((len(surface.vertices), 3, 3))
    for v, fs in enumerate(near):
        if not fs:
            continue
        T[v] = outer[fs].sum(0) / area[fs].sum()
    values, vectors = np.linalg.eigh(T)  # ascending
    return values[:, ::-1], vectors[:, :, ::-1]


def sharpness(values):
    """edge-ness l2 / l1, corner-ness l3 / l1, anisotropy (l2 - l3) / l1, all in 0..1."""
    l1 = np.maximum(values[:, 0], 1e-30)
    return dict(edge=values[:, 1] / l1, corner=values[:, 2] / l1, anisotropy=(values[:, 1] - values[:, 2]) / l1)


def face_frames(surface):
    p = surface.vertices[surface.faces]
    e1 = p[:, 1] - p[:, 0]
    e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
    e2 = np.cross(surface.face_normals, e1)
    return e1, e2


def cross_field(surface, half, radius, strength=1.0, iterations=30):
    """Returns (z per face, unit complex, 4-fold; e1, e2 frames; per-vertex measures)."""
    values, vectors = normal_tensor(surface, radius)
    sharp = sharpness(values)
    e1, e2 = face_frames(surface)
    nfaces = len(surface.faces)
    # smoothness: one term per interior edge, the shared edge giving each face's angle offset
    h = np.where((half.twin >= 0) & (np.arange(len(half.u)) < half.twin))[0]
    f, g = half.face[h], half.face[half.twin[h]]
    ev = surface.vertices[half.v[h]] - surface.vertices[half.u[h]]
    af = np.arctan2((ev * e2[f]).sum(1), (ev * e1[f]).sum(1))
    ag = np.arctan2((ev * e2[g]).sum(1), (ev * e1[g]).sum(1))
    w = (ev * ev).sum(1) / (surface.face_areas[f] + surface.face_areas[g])
    rf, rg = np.exp(-4j * af), np.exp(-4j * ag)
    rows = np.concatenate([f, g, f, g])
    cols = np.concatenate([f, g, g, f])
    vals = np.concatenate([w, w, -w * np.conj(rf) * rg, -w * np.conj(rg) * rf])
    L = coo_matrix((vals, (rows, cols)), shape=(nfaces, nfaces)).tocsc()
    # alignment: the least-change direction of the face's vertices, in the face's frame, 4-fold
    u = vectors[:, :, 2]  # eigenvector of l3
    # how much more the normals turn across than along, as a share of the disk: large on an edge,
    # small on a gentle anisotropic curvature, nothing on a flat or a sphere (and no noise ratio)
    weight_v = (values[:, 1] - values[:, 2]) / np.maximum(values[:, 0], 1e-30)
    acc = np.zeros(nfaces, complex)
    for k in range(3):
        uv = u[surface.faces[:, k]]
        phi = np.arctan2((uv * e2).sum(1), (uv * e1).sum(1))
        acc += weight_v[surface.faces[:, k]] * np.exp(4j * phi)
    acc /= 3
    wf = np.abs(acc)
    target = np.where(wf > 0, acc / np.maximum(wf, 1e-30), 0)
    mass = surface.face_areas / surface.face_areas.mean()
    W = diags(strength * wf * mass)
    shift = 1e-3 * w.mean()
    A = (L + W + diags(shift * mass)).tocsc()
    lu = splu(A)
    # start from the smoothest field of all (smallest eigenvector), so that a surface with no
    # alignment at all (a sphere) still gets its smoothest cross field
    _, vec = eigsh((L + diags(shift * mass)).tocsc(), k=1, M=diags(mass).tocsc(), sigma=0, which="LM")
    z = vec[:, 0] / np.maximum(np.abs(vec[:, 0]), 1e-30)
    for _ in range(iterations):
        z = lu.solve(strength * wf * mass * target + shift * mass * z)
        z /= np.maximum(np.abs(z), 1e-30)
    return z, e1, e2, dict(values=values, vectors=vectors, **sharp, face_weight=wf)


def field_direction(z, e1, e2):
    """One of the four directions of the cross, as a 3D unit vector per face."""
    a = np.angle(z) / 4
    return np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2


def singularities(surface, half, z, e1, e2):
    """Index of the field around every interior vertex, in quarter turns (0 regular, +1 valence 3,
    -1 valence 5)."""
    nv = len(surface.vertices)
    turn = np.zeros(nv)
    # around each vertex, sum the 4-fold angle jumps between consecutive faces, plus the angle defect
    h = np.where(half.twin >= 0)[0]
    f, g = half.face[h], half.face[half.twin[h]]
    ev = surface.vertices[half.v[h]] - surface.vertices[half.u[h]]
    af = np.arctan2((ev * e2[f]).sum(1), (ev * e1[f]).sum(1))
    ag = np.arctan2((ev * e2[g]).sum(1), (ev * e1[g]).sum(1))
    # field angle in f, carried to g, compared with g's
    jump = np.angle(z[g] * np.conj(z[f]) * np.exp(-4j * (ag - af)))  # in 4-fold units
    # each half-edge u->v of face f: f is followed by g around u when turning; count once per vertex
    np.add.at(turn, half.u[h], jump)
    # angle defect: 2 pi minus the corner angles around the vertex
    p = surface.vertices[surface.faces]
    defect = np.full(nv, 2 * np.pi)
    for k in range(3):
        a = p[:, (k + 1) % 3] - p[:, k]
        b = p[:, (k + 2) % 3] - p[:, k]
        ang = np.arccos(np.clip((a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1), -1, 1))
        np.add.at(defect, surface.faces[:, k], -ang)
    index = (4 * defect - turn) / (2 * np.pi)
    boundary = np.zeros(nv, bool)
    boundary[half.u[half.twin < 0]] = True
    index[boundary] = 0
    return np.round(index).astype(int), index
