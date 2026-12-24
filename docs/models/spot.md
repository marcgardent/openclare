# spot

An organic model; 100 250 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/spot__source.webp) | ![QuadriFlow (Blender)](img/spot__quadriflow.webp) | ![AutoRemesher](img/spot__autoremesher.webp) | ![openclare](img/spot__openclare.webp) |
| 100 250 triangles | 2 964 quads | 1 284 quads | 3 008 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 23 % | 77 % | 0 % | 10 | 299 |
| AutoRemesher | 10 % | 6 % | 84 % | 0 % | 3 | 90 |
| openclare | 27 % | 0 % | 73 % | 0 % | 0 | 219 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 1013 | **90** | 100 | 94 | 100 | 78 | — | 91 | 40 | 84 | 95 | 64 |
| openclare-uniform | 1012 | **88** | 100 | 87 | 100 | 70 | — | 95 | 38 | 81 | 95 | 52 |
| integer-grid | 938 | **73** | 100 | 84 | 94 | 37 | — | 95 | 24 | 28 | 75 | 57 |
| quadwild-bimdf | 1096 | **73** | 100 | 67 | 81 | 74 | — | 95 | 35 | 30 | 62 | 34 |
| quadriflow | 1024 | **65** | 100 | 29 | 100 | 50 | — | 97 | 6 | 19 | 89 | 95 |
| instant-meshes-jakob | 1012 | **62** | 100 | 32 | 100 | 53 | — | 70 | 0 | 0 | 95 | 92 |
| instant-meshes | 1012 | **60** | 100 | 32 | 100 | 10 | — | 59 | 9 | 37 | 92 | 100 |
| autoremesher | 404 | **50** | 80 | 38 | 92 | 8 | — | 53 | — | 45 | 0 | 99 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2952 | **96** | 100 | 97 | 100 | 94 | — | 100 | 54 | 100 | 94 | 61 |
| openclare-uniform | 2980 | **94** | 100 | 89 | 100 | 89 | — | 100 | 50 | 99 | 97 | 40 |
| quadwild-bimdf | 3049 | **84** | 100 | 77 | 100 | 80 | — | 100 | 46 | 50 | 93 | 34 |
| integer-grid | 2733 | **78** | 100 | 86 | 98 | 82 | — | 100 | 13 | 23 | 64 | 47 |
| instant-meshes-jakob | 3050 | **72** | 100 | 42 | 100 | 72 | — | 100 | 0 | 30 | 93 | 100 |
| autoremesher | 1284 | **69** | 100 | 72 | 95 | 33 | — | 100 | 20 | 65 | 0 | 88 |
| instant-meshes | 3022 | **66** | 100 | 37 | 100 | 38 | — | 100 | 1 | 22 | 97 | 100 |
| quadriflow | 2964 | **61** | 100 | 30 | 100 | 32 | — | 100 | 2 | 0 | 95 | 91 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8054 | **95** | 100 | 100 | 100 | 93 | 89 | 100 | 69 | 90 | 97 | 23 |
| openclare-uniform | 8011 | **92** | 100 | 96 | 100 | 95 | 84 | 100 | 68 | 70 | 99 | 21 |
| integer-grid | 7188 | **86** | 100 | 94 | 95 | 94 | 96 | 100 | 47 | 50 | 59 | 2 |
| quadwild-bimdf | 8156 | **78** | 100 | 75 | 100 | 91 | 24 | 100 | 51 | 50 | 92 | 32 |
| autoremesher | 2895 | **76** | 97 | 87 | 100 | 88 | 43 | 100 | — | 59 | 0 | 87 |
| instant-meshes-jakob | 8076 | **73** | 100 | 45 | 100 | 89 | 52 | 100 | 1 | 30 | 96 | 100 |
| instant-meshes | 8160 | **67** | 100 | 38 | 100 | 80 | 15 | 100 | 2 | 37 | 92 | 90 |
| quadriflow | 7874 | **64** | 80 | 39 | 100 | 89 | 47 | 100 | 1 | 4 | 94 | 72 |
