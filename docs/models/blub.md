# blub

An organic model; 106 640 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/blub__source.webp) | ![QuadriFlow (Blender)](img/blub__quadriflow.webp) | ![AutoRemesher](img/blub__autoremesher.webp) | ![openclare](img/blub__openclare.webp) |
| 106 640 triangles | 2 770 quads | 1 343 quads | 2 981 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 33 % | 64 % | 0 % | 13 | 225 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 45 % | 7 % | 49 % | 0 % | 2 | 227 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1014 | **95** | 100 | 98 | 100 | 85 | — | 100 | 59 | 100 | 94 | 75 |
| **openclare** | 1011 | **92** | 100 | 88 | 100 | 82 | — | 100 | 55 | 91 | 96 | 42 |
| quadwild-bimdf | 992 | **81** | 100 | 78 | 87 | 74 | — | 100 | 36 | 47 | 97 | 34 |
| integer-grid | 940 | **77** | 96 | 91 | 100 | 36 | — | 100 | — | 30 | 76 | 64 |
| instant-meshes | 982 | **64** | 100 | 37 | 100 | 27 | — | 82 | 6 | 31 | 93 | 94 |
| quadriflow | 847 | **51** | 60 | 43 | 88 | 31 | — | 100 | 7 | 19 | 39 | 94 |
| instant-meshes-jakob | 1022 | **40** | 0 | 37 | 100 | 8 | — | 77 | 7 | 34 | 91 | 98 |
| autoremesher | 604 | **35** | 0 | 55 | 86 | 18 | — | 54 | — | 42 | 0 | 86 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2949 | **94** | 100 | 98 | 100 | 85 | 80 | 100 | 75 | 100 | 93 | 48 |
| **openclare** | 3021 | **91** | 100 | 99 | 100 | 86 | 59 | 100 | 76 | 87 | 97 | 46 |
| integer-grid | 2883 | **80** | 100 | 96 | 100 | 75 | 37 | 100 | 41 | 51 | 84 | 50 |
| quadwild-bimdf | 3015 | **76** | 100 | 82 | 95 | 69 | 26 | 100 | 31 | 50 | 98 | 37 |
| instant-meshes | 3044 | **69** | 100 | 49 | 100 | 66 | 30 | 100 | 6 | 43 | 94 | 100 |
| instant-meshes-jakob | 3094 | **69** | 100 | 52 | 100 | 57 | 45 | 100 | 5 | 36 | 87 | 94 |
| autoremesher | 1343 | **51** | 0 | 82 | 93 | 65 | 44 | 100 | — | — | 0 | 95 |
| quadriflow | 2698 | **47** | 60 | 45 | 84 | 13 | 40 | 100 | 4 | 0 | 60 | 90 |

Lines of the scene, as openclare reports them: 2 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 7918 | **96** | 100 | 100 | 100 | 96 | 86 | 100 | 77 | 95 | 96 | 22 |
| openclare-uniform | 8003 | **92** | 100 | 100 | 100 | 95 | 87 | 100 | 81 | 52 | 100 | 26 |
| integer-grid | 7212 | **84** | 100 | 100 | 98 | 88 | 72 | 100 | 47 | 50 | 61 | 6 |
| autoremesher | 3438 | **77** | 98 | 100 | 100 | 83 | 42 | 100 | — | 54 | 0 | 80 |
| instant-meshes-jakob | 7946 | **77** | 100 | 60 | 100 | 87 | 59 | 100 | 2 | 40 | 97 | 93 |
| quadwild-bimdf | 7910 | **77** | 100 | 79 | 92 | 85 | 21 | 100 | 43 | 50 | 96 | 36 |
| instant-meshes | 8116 | **76** | 100 | 53 | 100 | 88 | 58 | 100 | 2 | 44 | 94 | 94 |
| quadriflow | 7229 | **44** | 0 | 50 | 86 | 56 | 42 | 100 | 13 | 19 | 61 | 76 |
