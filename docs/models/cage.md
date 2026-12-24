# cage

An organic model; 26 656 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/cage__source.webp) | ![QuadriFlow (Blender)](img/cage__quadriflow.webp) | ![AutoRemesher](img/cage__autoremesher.webp) | ![openclare](img/cage__openclare.webp) |
| 26 656 triangles | 2 885 quads | 4 039 quads | 3 021 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 18 % | 38 % | 42 % | 0 % | 20 | 86 |
| AutoRemesher | 4 % | 30 % | 66 % | 0 % | 24 | 110 |
| openclare | 77 % | 0 % | 23 % | 0 % | 0 | 44 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 981 | **95** | 100 | 100 | 100 | 78 | 100 | 100 | 82 | 91 | 92 | 76 |
| **openclare** | 1014 | **95** | 100 | 100 | 100 | 76 | 100 | 100 | 84 | 89 | 94 | 69 |
| integer-grid | 1008 | **88** | 100 | 100 | 100 | 60 | 77 | 100 | 62 | 70 | 97 | 52 |
| quadriflow | 1043 | **82** | 100 | 100 | 100 | 57 | 95 | 100 | 31 | 27 | 83 | 100 |
| quadwild-bimdf | 1030 | **82** | 100 | 100 | 94 | 27 | 42 | 100 | 82 | 92 | 88 | 47 |
| instant-meshes-jakob | 1006 | **75** | 100 | 89 | 94 | 49 | 72 | 61 | 17 | 38 | 98 | 100 |
| instant-meshes | 974 | **73** | 100 | 85 | 92 | 43 | 73 | 43 | 20 | 51 | 90 | 100 |
| autoremesher | 1720 | **40** | 0 | 94 | 85 | 0 | 32 | 100 | — | 25 | 0 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2999 | **98** | 100 | 100 | 100 | 89 | 100 | 100 | 95 | 100 | 100 | 64 |
| openclare-uniform | 3051 | **97** | 100 | 100 | 100 | 82 | 100 | 100 | 94 | 100 | 93 | 62 |
| quadwild-bimdf | 2981 | **90** | 100 | 100 | 100 | 72 | 62 | 100 | 92 | 88 | 97 | 38 |
| integer-grid | 2994 | **89** | 100 | 100 | 100 | 81 | 81 | 100 | 80 | 50 | 99 | 44 |
| instant-meshes-jakob | 2980 | **89** | 100 | 100 | 100 | 80 | 84 | 100 | 34 | 62 | 97 | 100 |
| instant-meshes | 2944 | **83** | 100 | 100 | 100 | 71 | 83 | 93 | 21 | 37 | 93 | 100 |
| quadriflow | 2891 | **83** | 100 | 99 | 100 | 77 | 80 | 100 | 33 | 31 | 85 | 95 |
| autoremesher | 4039 | **49** | 0 | 94 | 94 | 73 | 41 | 100 | — | 6 | 0 | 71 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 7980 | **99** | 100 | 100 | 100 | 95 | 100 | 100 | 97 | 100 | 99 | 48 |
| openclare-uniform | 7963 | **99** | 100 | 100 | 100 | 93 | 100 | 100 | 98 | 100 | 98 | 53 |
| integer-grid | 7793 | **92** | 100 | 100 | 100 | 92 | 100 | 100 | 85 | 54 | 90 | 23 |
| quadwild-bimdf | 7841 | **84** | 100 | 100 | 100 | 75 | 38 | 100 | 87 | 58 | 92 | 39 |
| quadriflow | 7932 | **81** | 100 | 99 | 100 | 87 | 66 | 100 | 8 | 18 | 97 | 69 |
| instant-meshes-jakob | 8024 | **81** | 100 | 100 | 100 | 84 | 63 | 100 | 18 | 15 | 99 | 100 |
| autoremesher | 5928 | **79** | 99 | 100 | 100 | 85 | 57 | 100 | — | 50 | 0 | 78 |
| instant-meshes | 8050 | **79** | 100 | 94 | 100 | 80 | 66 | 100 | 11 | 10 | 98 | 100 |
