"""Runs the vertices -> edges -> faces scheme on one case: a mesh of quads only, its checks, its
measures and pictures.

    python3 prototypes/molecules/run_vef.py --case cube --points 600 --sharp 40 --out OUT
    python3 prototypes/molecules/run_vef.py --mesh assets/ogre.obj --points 2500 --out OUT
"""

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import molecules as m  # noqa: E402
import render  # noqa: E402
import run  # noqa: E402
import vef  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default=None)
    parser.add_argument("--mesh", default=None)
    parser.add_argument("--name", default=None)
    parser.add_argument("--points", type=int, default=1500)
    parser.add_argument("--patch-atoms", type=int, default=60, help="atoms per patch, about")
    parser.add_argument("--sharp", type=float, default=0.0)
    parser.add_argument("--layout", default="count", choices=("count", "adaptive"),
                        help="count: about points / patch-atoms patches; adaptive: patches split only while "
                             "too large (patch-atoms is then the most per patch), not disks or too stretched")
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--tag", default="")
    parser.add_argument("--out", required=True)
    parser.add_argument("--views", default="30,15;210,15")
    args = parser.parse_args()
    name = args.name or args.case or os.path.splitext(os.path.basename(args.mesh))[0]
    os.makedirs(args.out, exist_ok=True)
    surface = run.build(args.case, args.mesh, 3 * args.points)
    print(f"{name}: {len(surface.vertices)} vertices, {args.points} atoms, about {args.patch_atoms} per patch")
    features = m.Features(surface, args.sharp) if args.sharp > 0 else None
    rng = np.random.default_rng(args.seed)
    vef.ADAPTIVE_LAYOUT = args.layout == "adaptive"
    positions, quads, patch_of_face, label, chains, stats = vef.remesh(
        surface, args.points, rng, args.patch_atoms, features, iterations=args.iterations, temperature=args.temperature)
    check = vef.check_mesh(surface, positions, quads)
    measures = vef.quad_measures(positions, quads, stats["spacing"])
    if features:
        stats["sharp_corners"] = int(len(features.corners))
    result = dict(name=name, points_asked=args.points, patch_atoms=args.patch_atoms, layout=args.layout, sharp=args.sharp,
                  seed=args.seed, source_vertices=len(surface.vertices), check=check, measures=measures,
                  **stats)
    tag = ("-sharp" if features else "") + ("-adaptive" if args.layout == "adaptive" else "") + f"-p{args.patch_atoms}" + args.tag
    stem = os.path.join(args.out, f"{name}-vef{tag}")
    m.write_obj(stem + ".obj", positions, quads)
    m.save_json(stem + ".json", result)
    faces_arr = np.array(quads)
    edges = np.unique(np.sort(np.concatenate([faces_arr[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1), axis=0)
    valence = np.bincount(edges.ravel(), minlength=len(positions))
    _, projected, bary = surface.locate(positions)
    normals = surface.normal_at(*surface.locate(positions)[::2])
    views = [tuple(float(x) for x in v.split(",")) for v in args.views.split(";")]
    render.picture_quads(stem + ".png", positions, quads, patch_of_face, valence, views=views, normals=normals,
                         title=f"{name}: vertices, edges, faces ({stats['patches']} patches)")
    print({k: check[k] for k in ("valid", "all_quads", "faces_by_sides", "euler", "source_euler",
                                  "non_manifold_vertices", "open_edges", "faces_turned_over", "max_distance_to_source")})
    print({k: measures[k] for k in ("faces", "irregular_vertices", "corner_angle_deviation_mean",
                                     "corners_beyond_45", "edge_length_cv")})
    print({k: stats[k] for k in ("patches", "collapsed", "parity_toggles", "leftover_triangles", "midpoints",
                                  "centred_hexagons", "cleanup_operations", "global_operations", "before_global_cleanup", "not_simple_polygons", "failed_inserts", "unused_atoms",
                                  "timings")})


if __name__ == "__main__":
    main()
