"""Runs the molecule prototype on one case and writes the mesh, the measures and pictures.

    python3 prototypes/molecules/run.py --case sphere --arms 4 --points 1500 --out OUT
    python3 prototypes/molecules/run.py --mesh path/to/source.obj --arms 6 --points 3000 --out OUT

Cases with a known answer: sphere (quads: 8 valence-3 points at best; triangles: 12 valence-5),
torus (no irregular point needed), cube (quads: 8 corners of valence 3, edges on the sharp edges).
"""

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import molecules as m  # noqa: E402
import patches  # noqa: E402
import render  # noqa: E402


def build(case, mesh, min_vertices):
    if mesh:
        v, f = m.load_obj(mesh)
        v = v - v.mean(0)
        v /= np.abs(v).max()
    elif case == "sphere":
        v, f = m.icosphere(5)
    elif case == "torus":
        v, f = m.torus()
    elif case == "hairpin":
        v, f = m.hairpin()
    elif case == "cube":
        v, f = m.cube(48)
    else:
        raise SystemExit(f"unknown case {case}")
    while len(v) < min_vertices:
        v, f = m.subdivide_linear(v, f)
    return m.Surface(v, f)


def orient(points, normals, faces):
    out = []
    for f in faces:
        p = points[f]
        c = p.mean(0)
        n = sum(np.cross(p[k] - c, p[(k + 1) % len(f)] - c) for k in range(len(f)))
        out.append(f if np.dot(n, normals[f].mean(0)) >= 0 else f[::-1])
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default=None)
    parser.add_argument("--mesh", default=None)
    parser.add_argument("--name", default=None)
    parser.add_argument("--arms", type=int, default=4, choices=(0, 4, 6))
    parser.add_argument("--points", type=int, default=1500)
    parser.add_argument("--iterations", type=int, default=1500)
    parser.add_argument("--neighbours", default="geodesic", choices=("geodesic", "euclidean"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--sharp", type=float, default=0.0,
                        help="dihedral angle (degrees) above which an edge is sharp; 0: no affinity")
    parser.add_argument("--temperature", type=float, default=0.15)
    parser.add_argument("--heal", type=int, default=3, help="rounds of vacancy filling")
    parser.add_argument("--scheme", default="geodesic", choices=("geodesic", "patches"),
                        help="patches: random spread, then flat jobs by patch, edge and vertex")
    parser.add_argument("--seeding", default="geodesic", choices=("geodesic", "random", "collapse"))
    parser.add_argument("--passes", default="faces,edges,vertices")
    parser.add_argument("--rounds", type=int, default=40)
    parser.add_argument("--free-ghosts", action="store_true",
                        help="patches: let the molecules a job does not own move too")
    parser.add_argument("--out", required=True)
    parser.add_argument("--views", default="30,15;210,15")
    args = parser.parse_args()

    name = args.name or args.case or os.path.splitext(os.path.basename(args.mesh))[0]
    os.makedirs(args.out, exist_ok=True)
    surface = build(args.case, args.mesh, 3 * args.points)
    print(f"{name}: {len(surface.vertices)} vertices, area {surface.area:.4f}, arms {args.arms}, "
          f"{args.points} points, {args.neighbours} neighbours")
    features = m.Features(surface, args.sharp) if args.sharp > 0 else None
    scheme_info = {}
    if args.scheme == "geodesic":
        state = m.relax(surface, args.points, args.arms, geodesic=args.neighbours == "geodesic",
                        iterations=args.iterations, seed=args.seed, features=features,
                        temperature=args.temperature, seeding=args.seeding)
    else:
        rng = np.random.default_rng(args.seed)
        state = m.seed_state(surface, args.points, args.arms, rng, features, seeding="random")
        state["tangent"] = state["tangent"]  # random, set by seed_state
        patches.FROZEN_GHOSTS = not args.free_ghosts
        scheme = patches.Scheme(surface, state, seed=args.seed, passes=tuple(args.passes.split(",")))
        patches.relax_by_patches(surface, state, scheme, rounds=args.rounds, temperature=args.temperature,
                                 seed=args.seed + 1, features=features)
        scheme_info = dict(patches=int(scheme.face_patch.max() + 1),
                           jobs={k: len(v) for k, v in scheme.domains.items()},
                           folded_triangles=scheme.folded, unfolded_triangles=scheme.faces_total,
                           passes=args.passes, rounds=args.rounds, frozen_ghosts=not args.free_ghosts)
        # how close to a patch border the defects are, against the share of area that close
        state["border_distance"] = scheme.border_distance
    def read_back(st):
        return m.extract_delaunay(st) if args.arms == 0 else m.extract(st)

    edges, faces = read_back(state)
    before = m.measure(surface, state, edges, faces, args.arms, features=features, geodesic_check=False)
    healed = []
    rng = np.random.default_rng(args.seed + 1000)
    for _ in range(args.heal):
        faces, trials = m.heal(surface, state, faces, features, args.neighbours == "geodesic", rng, read_back)
        healed += trials
        if not any(t["accepted"] for t in trials):
            break
    edges, faces = read_back(state)
    faces = orient(state["points"], state["normal"], faces)
    measures = m.measure(surface, state, edges, faces, args.arms, features=features)
    measures.update(name=name, arms=args.arms, neighbours=args.neighbours, iterations=args.iterations,
                    seed=args.seed, source_vertices=len(surface.vertices),
                    energy_history=state["history"], healed=healed,
                    before_healing={k: before[k] for k in ("good_face_share", "irregular_vertices", "points")},
                    timings=state["timings"], scheme=args.scheme, **scheme_info)
    tag = ("-" + args.seeding if args.seeding != "geodesic" and args.scheme == "geodesic" else "") + ("-sharp" if features else "") + ("" if args.scheme == "geodesic" else "-patches-" + args.passes.replace(",", "+") + ("-free" if args.free_ghosts else ""))
    stem = os.path.join(args.out, f"{name}-k{args.arms}-{args.neighbours}{tag}")
    m.write_obj(stem + ".obj", state["points"], faces)
    m.save_json(stem + ".json", measures)
    views = [tuple(float(x) for x in v.split(",")) for v in args.views.split(";")]
    good = 4 if args.arms == 4 else 3
    render.picture(stem + ".png", state["points"], faces, good, views=views, normals=state["normal"],
                   title=f"{name}, k = {args.arms}, {args.neighbours}")
    # the seeds before relaxation, as points
    np.save(stem + "-seeds.npy", surface.vertices[state["seeds"]])
    shown = {k: measures[k] for k in ("faces_by_sides", "good_face_share", "good_area_share",
                                      "irregular_vertices", "corner_angle_deviation_mean",
                                      "edge_length_cv", "bridges", "corners", "sharp_length_covered",
                                      "corner_valences", "healed", "points") if k in measures}
    print(shown)


if __name__ == "__main__":
    main()
