# cube

A mechanical model, with hard edges; 3 072 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/cube__source.webp) | ![QuadriFlow (Blender)](img/cube__quadriflow.webp) | ![AutoRemesher](img/cube__autoremesher.webp) | ![openclare](img/cube__openclare.webp) |
| 3 072 triangles | 2 904 quads | 1 260 quads | 2 992 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 95 % | 0 % | 5 % | 0 % | 0 | 22 |
| AutoRemesher | 83 % | 0 % | 17 % | 0 % | 0 | 58 |
| openclare | 96 % | 0 % | 4 % | 0 % | 0 | 23 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 1014 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 100 | 94 | 71 |
| openclare-uniform | 1014 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 100 | 94 | 88 |
| **openclare** | 1014 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 100 | 94 | 100 |
| quadriflow | 1014 | **99** | 100 | 100 | 100 | 95 | 100 | 100 | 99 | 100 | 94 | 100 |
| instant-meshes-jakob | 1038 | **97** | 100 | 100 | 100 | 91 | 100 | 100 | 93 | 94 | 85 | 100 |
| instant-meshes | 900 | **93** | 100 | 100 | 100 | 100 | 100 | 100 | 81 | 70 | 60 | 100 |
| autoremesher | 573 | **80** | 93 | 100 | 100 | 53 | 57 | 100 | — | 100 | 0 | 100 |
| integer-grid | 999 | **77** | 100 | 100 | 100 | 49 | 83 | 100 | 0 | 0 | 100 | 75 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2992 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 86 |
| **openclare** | 2992 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 73 |
| quadwild-bimdf | 2904 | **99** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 87 | 58 |
| quadriflow | 2904 | **98** | 100 | 100 | 100 | 90 | 100 | 100 | 100 | 100 | 87 | 100 |
| instant-meshes | 2974 | **98** | 100 | 100 | 100 | 100 | 100 | 100 | 91 | 87 | 96 | 100 |
| instant-meshes-jakob | 2956 | **96** | 100 | 100 | 100 | 97 | 100 | 100 | 95 | 70 | 94 | 100 |
| integer-grid | 2992 | **90** | 100 | 100 | 100 | 82 | 91 | 100 | 63 | 50 | 99 | 61 |
| autoremesher | 1260 | **83** | 100 | 100 | 100 | 78 | 45 | 100 | 97 | 100 | 0 | 94 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8066 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 97 | 52 |
| **openclare** | 8066 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 97 | 54 |
| quadriflow | 7920 | **99** | 100 | 100 | 100 | 98 | 100 | 100 | 100 | 100 | 96 | 73 |
| quadwild-bimdf | 8214 | **99** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 89 | 47 |
| instant-meshes-jakob | 8110 | **98** | 100 | 100 | 100 | 98 | 100 | 100 | 99 | 92 | 94 | 100 |
| instant-meshes | 7802 | **96** | 100 | 100 | 100 | 100 | 100 | 100 | 95 | 72 | 90 | 100 |
| integer-grid | 8028 | **81** | 100 | 100 | 100 | 89 | 84 | 100 | 0 | 0 | 99 | 0 |
| autoremesher | 2774 | **77** | 99 | 100 | 100 | 90 | 35 | 100 | — | 50 | 0 | 78 |
