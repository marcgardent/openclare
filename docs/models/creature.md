# creature

An organic model; 78 124 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/creature__source.webp) | ![QuadriFlow (Blender)](img/creature__quadriflow.webp) | ![AutoRemesher](img/creature__autoremesher.webp) | ![openclare](img/creature__openclare.webp) |
| 78 124 triangles | 2 779 quads | 1 991 quads | 3 041 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 31 % | 69 % | 0 % | 4 | 377 |
| AutoRemesher | 31 % | 34 % | 35 % | 0 % | 6 | 166 |
| openclare | 38 % | 6 % | 56 % | 0 % | 3 | 321 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 1011 | **97** | 100 | 100 | 100 | 92 | — | 100 | 62 | 100 | 96 | 89 |
| openclare-uniform | 1009 | **96** | 100 | 100 | 100 | 91 | — | 100 | 69 | 94 | 96 | 73 |
| instant-meshes-jakob | 1002 | **85** | 100 | 81 | 100 | 76 | — | 100 | 16 | 63 | 99 | 100 |
| integer-grid | 936 | **85** | 100 | 98 | 100 | 86 | — | 100 | 25 | 40 | 74 | 71 |
| instant-meshes | 994 | **78** | 100 | 73 | 100 | 62 | — | 100 | 17 | 35 | 94 | 98 |
| autoremesher | 604 | **77** | 100 | 79 | 100 | 82 | — | 100 | 49 | 50 | 0 | 100 |
| quadwild-bimdf | 932 | **75** | 100 | 77 | 86 | 80 | — | 100 | 24 | 14 | 73 | 46 |
| quadriflow | 812 | **50** | 80 | 53 | 73 | 19 | — | 100 | 0 | 0 | 25 | 90 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2953 | **96** | 100 | 100 | 100 | 96 | — | 100 | 71 | 89 | 94 | 61 |
| openclare-uniform | 2946 | **96** | 100 | 100 | 100 | 96 | — | 100 | 62 | 92 | 93 | 58 |
| instant-meshes-jakob | 3056 | **85** | 100 | 76 | 100 | 95 | — | 100 | 18 | 56 | 93 | 100 |
| quadwild-bimdf | 3016 | **84** | 100 | 82 | 100 | 91 | — | 100 | 29 | 32 | 98 | 43 |
| instant-meshes | 3070 | **81** | 100 | 72 | 100 | 93 | — | 100 | 7 | 33 | 91 | 100 |
| autoremesher | 1991 | **81** | 100 | 89 | 100 | 95 | — | 100 | 62 | 50 | 0 | 96 |
| quadriflow | 2667 | **71** | 100 | 66 | 100 | 84 | — | 100 | 0 | 0 | 56 | 98 |
| integer-grid | 2748 | **67** | 0 | 100 | 100 | 80 | — | 100 | 63 | 71 | 66 | 55 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 7939 | **97** | 100 | 100 | 100 | 98 | — | 100 | 77 | 89 | 97 | 33 |
| openclare-uniform | 8044 | **96** | 100 | 100 | 100 | 98 | — | 100 | 76 | 79 | 98 | 32 |
| quadwild-bimdf | 7982 | **86** | 100 | 78 | 97 | 94 | — | 100 | 36 | 50 | 99 | 41 |
| instant-meshes-jakob | 8100 | **85** | 100 | 76 | 100 | 97 | — | 100 | 15 | 53 | 95 | 92 |
| autoremesher | 6819 | **84** | 100 | 88 | 100 | 98 | — | 100 | 46 | 50 | 41 | 77 |
| instant-meshes | 8234 | **81** | 100 | 74 | 100 | 97 | — | 100 | 9 | 33 | 88 | 99 |
| quadriflow | 8170 | **70** | 80 | 61 | 100 | 94 | — | 100 | 0 | 0 | 92 | 61 |
| integer-grid | 6919 | **62** | 0 | 100 | 93 | 95 | — | 100 | 23 | 50 | 46 | 14 |
