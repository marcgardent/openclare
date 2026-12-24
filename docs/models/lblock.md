# lblock

A mechanical model, with hard edges; 4 032 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/lblock__source.webp) | ![QuadriFlow (Blender)](img/lblock__quadriflow.webp) | ![AutoRemesher](img/lblock__autoremesher.webp) | ![openclare](img/lblock__openclare.webp) |
| 4 032 triangles | 2 928 quads | 1 328 quads | 2 972 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 78 % | 14 % | 8 % | 0 % | 1 | 86 |
| AutoRemesher | 26 % | 62 % | 11 % | 0 % | 5 | 58 |
| openclare | 93 % | 0 % | 7 % | 0 % | 0 | 45 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 994 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 100 | 98 | 96 |
| **openclare** | 994 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 100 | 98 | 100 |
| quadwild-bimdf | 960 | **99** | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 100 | 84 | 60 |
| instant-meshes-jakob | 960 | **96** | 100 | 100 | 100 | 80 | 98 | 100 | 99 | 100 | 84 | 100 |
| integer-grid | 992 | **94** | 100 | 100 | 100 | 73 | 74 | 100 | 97 | 100 | 97 | 77 |
| instant-meshes | 932 | **92** | 100 | 100 | 100 | 100 | 100 | 100 | 84 | 58 | 73 | 100 |
| quadriflow | 930 | **91** | 100 | 100 | 100 | 81 | 99 | 100 | 91 | 68 | 72 | 100 |
| autoremesher | 588 | **71** | 100 | 100 | 100 | 42 | 11 | 100 | 78 | 74 | 0 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 3060 | **99** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 92 | 92 |
| **openclare** | 3060 | **99** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 92 | 72 |
| quadwild-bimdf | 2886 | **99** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 85 | 55 |
| instant-meshes-jakob | 2968 | **99** | 100 | 100 | 100 | 91 | 100 | 100 | 100 | 100 | 96 | 100 |
| integer-grid | 2800 | **98** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 73 | 31 |
| instant-meshes | 2806 | **91** | 100 | 100 | 100 | 100 | 100 | 100 | 74 | 50 | 74 | 100 |
| quadriflow | 2928 | **89** | 80 | 100 | 100 | 79 | 99 | 100 | 97 | 67 | 90 | 98 |
| autoremesher | 1328 | **77** | 100 | 100 | 100 | 77 | 58 | 100 | 53 | 50 | 0 | 100 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 8016 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 99 | 43 |
| integer-grid | 8064 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 97 | 50 |
| openclare-uniform | 8064 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 97 | 57 |
| **openclare** | 8064 | **100** | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 97 | 54 |
| instant-meshes-jakob | 8064 | **100** | 100 | 100 | 100 | 99 | 100 | 100 | 100 | 100 | 97 | 100 |
| instant-meshes | 7958 | **93** | 100 | 100 | 100 | 100 | 100 | 100 | 79 | 50 | 97 | 100 |
| quadriflow | 8016 | **81** | 20 | 100 | 100 | 99 | 100 | 100 | 95 | 74 | 98 | — |
| autoremesher | 3035 | **80** | 99 | 100 | 100 | 89 | 62 | 100 | — | 50 | 0 | 90 |
