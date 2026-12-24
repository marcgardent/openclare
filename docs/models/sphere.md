# sphere

A calibration model; 5 120 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/sphere__source.webp) | ![QuadriFlow (Blender)](img/sphere__quadriflow.webp) | ![AutoRemesher](img/sphere__autoremesher.webp) | ![openclare](img/sphere__openclare.webp) |
| 5 120 triangles | 3 253 quads | 2 086 quads | 2 990 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 6 % | 70 % | 15 % | 0 % | 5 | 276 |
| AutoRemesher | 2 % | 74 % | 24 % | 0 % | 6 | 298 |
| openclare | 96 % | 0 % | 4 % | 0 % | 0 | 23 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1012 | **99** | 100 | — | 100 | 98 | — | 100 | 99 | 100 | 95 | 96 |
| **openclare** | 1014 | **99** | 100 | — | 100 | 98 | — | 100 | 99 | 100 | 94 | 24 |
| quadwild-bimdf | 908 | **94** | 100 | — | 93 | 95 | — | 100 | 99 | 100 | 63 | 56 |
| integer-grid | 1025 | **90** | 100 | — | 100 | 98 | — | 100 | 93 | 50 | 90 | 79 |
| instant-meshes | 1072 | **80** | 100 | — | 100 | 97 | — | 100 | 0 | 30 | 71 | 100 |
| quadriflow | 950 | **76** | 100 | — | 100 | 97 | — | 100 | 1 | 0 | 80 | 100 |
| instant-meshes-jakob | 950 | **76** | 100 | — | 100 | 97 | — | 100 | 0 | 0 | 80 | 100 |
| autoremesher | 768 | **68** | 100 | — | 100 | 94 | — | 100 | 0 | 0 | 7 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2990 | **100** | 100 | — | 100 | 99 | — | 100 | 100 | 100 | 99 | 76 |
| **openclare** | 2990 | **100** | 100 | — | 100 | 99 | — | 100 | 100 | 100 | 99 | 91 |
| quadwild-bimdf | 2946 | **99** | 100 | — | 100 | 98 | — | 100 | 99 | 100 | 93 | 57 |
| integer-grid | 3032 | **91** | 100 | — | 100 | 99 | — | 100 | 97 | 50 | 96 | 71 |
| instant-meshes-jakob | 3018 | **86** | 100 | — | 100 | 99 | — | 100 | 0 | 50 | 98 | 100 |
| instant-meshes | 3084 | **82** | 100 | — | 100 | 99 | — | 100 | 0 | 30 | 89 | 100 |
| quadriflow | 3107 | **80** | 100 | — | 100 | 99 | — | 100 | 12 | 12 | 86 | 91 |
| autoremesher | 2086 | **70** | 100 | — | 100 | 97 | — | 100 | 4 | 12 | 0 | 100 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8056 | **100** | 100 | — | 100 | 99 | — | 100 | 100 | 100 | 97 | 41 |
| quadwild-bimdf | 8118 | **99** | 100 | — | 100 | 98 | — | 100 | 99 | 100 | 94 | 50 |
| integer-grid | 7873 | **91** | 100 | — | 100 | 99 | — | 100 | 97 | 50 | 94 | 31 |
| instant-meshes | 8186 | **86** | 100 | — | 100 | 99 | — | 100 | 0 | 50 | 91 | 100 |
| instant-meshes-jakob | 8140 | **80** | 100 | — | 100 | 99 | — | 100 | 0 | 11 | 93 | 100 |
| **openclare** | 7991 | **79** | 100 | — | 100 | 99 | — | 100 | 0 | 0 | 100 | 0 |
| autoremesher | 6520 | **72** | 100 | — | 100 | 98 | — | 100 | 4 | 8 | 26 | 83 |
| quadriflow | 7736 | **67** | 60 | — | 100 | 99 | — | 100 | 0 | 0 | 87 | 67 |
