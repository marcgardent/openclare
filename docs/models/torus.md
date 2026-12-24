# torus

A calibration model; 9 216 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/torus__source.webp) | ![QuadriFlow (Blender)](img/torus__quadriflow.webp) | ![AutoRemesher](img/torus__autoremesher.webp) | ![openclare](img/torus__openclare.webp) |
| 9 216 triangles | 2 855 quads | 2 672 quads | 2 952 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 44 % | 56 % | 0 % | 7 | 411 |
| AutoRemesher | 0 % | 100 % | 0 % | 0 % | 6 | 0 |
| openclare | 100 % | 0 % | 0 % | 0 % | 0 | 0 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 1008 | **99** | 100 | 100 | 100 | 97 | — | 100 | 100 | 100 | 97 | 100 |
| openclare-uniform | 1008 | **99** | 100 | 100 | 100 | 97 | — | 100 | 100 | 100 | 97 | 95 |
| quadwild-bimdf | 990 | **99** | 100 | 100 | 100 | 93 | — | 100 | 100 | 100 | 96 | 57 |
| integer-grid | 920 | **97** | 100 | 100 | 100 | 97 | — | 100 | 100 | 100 | 68 | 100 |
| autoremesher | 728 | **90** | 100 | 100 | 100 | 89 | — | 100 | 100 | 100 | 0 | 100 |
| instant-meshes-jakob | 1020 | **84** | 100 | 100 | 100 | 94 | — | 80 | 15 | 30 | 92 | 100 |
| instant-meshes | 1038 | **83** | 100 | 100 | 97 | 92 | — | 73 | 15 | 39 | 85 | 100 |
| quadriflow | 1028 | **74** | 100 | 61 | 100 | 94 | — | 100 | 1 | 0 | 89 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2952 | **99** | 100 | 100 | 100 | 99 | — | 100 | 100 | 100 | 94 | 85 |
| openclare-uniform | 2952 | **99** | 100 | 100 | 100 | 99 | — | 100 | 100 | 100 | 94 | 70 |
| quadwild-bimdf | 3042 | **99** | 100 | 100 | 100 | 97 | — | 100 | 100 | 100 | 94 | 61 |
| integer-grid | 2720 | **97** | 100 | 100 | 100 | 99 | — | 100 | 100 | 100 | 63 | 88 |
| autoremesher | 2672 | **80** | 100 | 84 | 100 | 97 | — | 100 | 100 | 0 | 56 | 92 |
| instant-meshes-jakob | 3028 | **77** | 100 | 74 | 100 | 97 | — | 100 | 0 | 0 | 96 | 100 |
| instant-meshes | 3122 | **76** | 100 | 59 | 100 | 97 | — | 100 | 1 | 18 | 84 | 100 |
| quadriflow | 2976 | **60** | 20 | 85 | 87 | 96 | — | 100 | 0 | 0 | 97 | 93 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8024 | **100** | 100 | 100 | 100 | 99 | — | 100 | 100 | 100 | 99 | 65 |
| openclare-uniform | 8024 | **100** | 100 | 100 | 100 | 99 | — | 100 | 100 | 100 | 99 | 62 |
| quadwild-bimdf | 8001 | **100** | 100 | 100 | 100 | 98 | — | 100 | 100 | 100 | 100 | 55 |
| autoremesher | 7544 | **98** | 100 | 100 | 100 | 98 | — | 100 | 100 | 100 | 77 | 79 |
| integer-grid | 7280 | **97** | 100 | 100 | 100 | 99 | — | 100 | 100 | 100 | 64 | 61 |
| instant-meshes | 7964 | **84** | 100 | 100 | 100 | 99 | — | 100 | 0 | 17 | 96 | 100 |
| instant-meshes-jakob | 8038 | **83** | 100 | 100 | 100 | 99 | — | 100 | 4 | 3 | 98 | 100 |
| quadriflow | 9147 | **60** | 40 | 76 | 100 | 99 | — | 100 | 1 | 0 | 43 | 62 |
