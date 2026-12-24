# bob

An organic model; 102 756 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/bob__source.webp) | ![QuadriFlow (Blender)](img/bob__quadriflow.webp) | ![AutoRemesher](img/bob__autoremesher.webp) | ![openclare](img/bob__openclare.webp) |
| 102 756 triangles | 2 871 quads | 1 583 quads | 2 968 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 1 % | 35 % | 65 % | 0 % | 9 | 309 |
| AutoRemesher | 45 % | 11 % | 44 % | 0 % | 3 | 172 |
| openclare | 74 % | 0 % | 26 % | 0 % | 0 | 122 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 997 | **98** | 100 | 100 | 100 | 93 | — | 100 | 78 | 100 | 99 | 84 |
| openclare-uniform | 1019 | **97** | 100 | 100 | 100 | 89 | — | 100 | 86 | 100 | 92 | 76 |
| quadwild-bimdf | 1031 | **96** | 100 | 100 | 100 | 85 | — | 100 | 90 | 98 | 88 | 42 |
| integer-grid | 849 | **82** | 100 | 100 | 100 | 63 | — | 100 | 74 | 50 | 40 | 64 |
| autoremesher | 576 | **81** | 100 | 100 | 91 | 78 | — | 100 | 78 | 56 | 0 | 100 |
| instant-meshes | 1046 | **65** | 100 | 17 | 100 | 57 | — | 74 | 0 | 46 | 82 | 98 |
| quadriflow | 972 | **64** | 100 | 17 | 100 | 75 | — | 100 | 1 | 0 | 89 | 95 |
| instant-meshes-jakob | 996 | **64** | 100 | 22 | 100 | 72 | — | 84 | 0 | 0 | 98 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2968 | **99** | 100 | 100 | 100 | 97 | — | 100 | 92 | 100 | 96 | 65 |
| openclare-uniform | 2967 | **99** | 100 | 100 | 100 | 96 | — | 100 | 93 | 100 | 96 | 79 |
| quadwild-bimdf | 2979 | **93** | 100 | 100 | 100 | 83 | — | 100 | 88 | 71 | 97 | 43 |
| integer-grid | 2757 | **93** | 100 | 100 | 100 | 95 | — | 100 | 88 | 75 | 68 | 57 |
| autoremesher | 1583 | **85** | 100 | 100 | 100 | 92 | — | 100 | 66 | 75 | 0 | 97 |
| instant-meshes | 3028 | **73** | 100 | 20 | 100 | 87 | — | 100 | 0 | 47 | 96 | 92 |
| instant-meshes-jakob | 2964 | **71** | 100 | 17 | 100 | 85 | — | 100 | 0 | 41 | 95 | 89 |
| quadriflow | 2928 | **67** | 100 | 22 | 100 | 86 | — | 100 | 1 | 3 | 90 | 88 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8034 | **98** | 100 | 100 | 100 | 98 | — | 100 | 97 | 87 | 98 | 42 |
| quadwild-bimdf | 8101 | **93** | 100 | 100 | 100 | 91 | — | 100 | 92 | 66 | 95 | 34 |
| openclare-uniform | 8111 | **92** | 100 | 100 | 100 | 99 | — | 100 | 82 | 50 | 94 | 47 |
| autoremesher | 4012 | **83** | 100 | 100 | 100 | 97 | — | 100 | 67 | 50 | 0 | 83 |
| instant-meshes | 8068 | **74** | 100 | 20 | 100 | 93 | — | 100 | 0 | 50 | 97 | 96 |
| instant-meshes-jakob | 7884 | **74** | 100 | 19 | 100 | 94 | — | 100 | 0 | 50 | 94 | 97 |
| integer-grid | 6943 | **64** | 0 | 100 | 100 | 88 | — | 100 | 71 | 50 | 47 | 21 |
| quadriflow | 8263 | **61** | 60 | 36 | 100 | 94 | — | 100 | 0 | 0 | 87 | 71 |
