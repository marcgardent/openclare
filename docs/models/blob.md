# blob

An organic model; 124 004 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/blob__source.webp) | ![QuadriFlow (Blender)](img/blob__quadriflow.webp) | ![AutoRemesher](img/blob__autoremesher.webp) | ![openclare](img/blob__openclare.webp) |
| 124 004 triangles | 2 796 quads | 1 165 quads | 3 047 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 15 % | 85 % | 0 % | 3 | 321 |
| AutoRemesher | 17 % | 32 % | 51 % | 0 % | 7 | 120 |
| openclare | 40 % | 12 % | 48 % | 0 % | 2 | 324 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1002 | **94** | 100 | 100 | 100 | 79 | — | 100 | 71 | 88 | 99 | 82 |
| **openclare** | 1010 | **94** | 100 | 100 | 100 | 84 | — | 100 | 61 | 86 | 96 | 67 |
| quadwild-bimdf | 976 | **86** | 100 | 95 | 99 | 71 | — | 100 | 70 | 50 | 90 | 39 |
| integer-grid | 835 | **77** | 100 | 100 | 90 | 73 | — | 100 | 20 | 29 | 34 | 62 |
| instant-meshes-jakob | 998 | **70** | 100 | 57 | 100 | 62 | — | 98 | 0 | 0 | 99 | 100 |
| autoremesher | 400 | **70** | 100 | 94 | 74 | 66 | — | 100 | 21 | 31 | 0 | 100 |
| instant-meshes | 1036 | **69** | 100 | 32 | 100 | 70 | — | 84 | 0 | 34 | 86 | 96 |
| quadriflow | 941 | **59** | 80 | 31 | 93 | 71 | — | 100 | 0 | 0 | 76 | 89 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2971 | **95** | 100 | 100 | 100 | 94 | — | 100 | 64 | 82 | 96 | 63 |
| **openclare** | 3047 | **94** | 100 | 100 | 100 | 95 | — | 100 | 72 | 73 | 94 | 68 |
| quadwild-bimdf | 2966 | **86** | 100 | 93 | 97 | 83 | — | 100 | 36 | 50 | 95 | 39 |
| autoremesher | 1165 | **80** | 97 | 100 | 91 | 87 | — | 100 | — | 50 | 0 | 95 |
| instant-meshes-jakob | 3058 | **79** | 100 | 70 | 100 | 81 | — | 100 | 0 | 32 | 92 | 100 |
| instant-meshes | 3090 | **76** | 100 | 47 | 100 | 80 | — | 100 | 1 | 49 | 88 | 88 |
| integer-grid | 2429 | **60** | 0 | 100 | 100 | 80 | — | 100 | 41 | 50 | 24 | 50 |
| quadriflow | 2781 | **59** | 60 | 35 | 96 | 83 | — | 100 | 3 | 15 | 71 | 75 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8093 | **90** | 100 | 100 | 100 | 96 | — | 100 | 50 | 50 | 95 | 40 |
| openclare-uniform | 8126 | **90** | 100 | 100 | 100 | 97 | — | 100 | 47 | 50 | 94 | 45 |
| quadwild-bimdf | 7983 | **89** | 100 | 99 | 100 | 92 | — | 100 | 35 | 50 | 99 | 32 |
| autoremesher | 2795 | **82** | 100 | 100 | 93 | 94 | — | 100 | 58 | 56 | 0 | 82 |
| instant-meshes-jakob | 8152 | **81** | 100 | 70 | 100 | 91 | — | 100 | 0 | 46 | 92 | 98 |
| integer-grid | 7529 | **80** | 100 | 100 | 100 | 95 | — | 100 | 0 | 0 | 76 | 31 |
| instant-meshes | 8164 | **79** | 100 | 51 | 100 | 90 | — | 100 | 0 | 49 | 92 | 91 |
| quadriflow | 7590 | **63** | 60 | 53 | 100 | 90 | — | 100 | 2 | 3 | 80 | 68 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials.
