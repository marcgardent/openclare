# bridge

An organic model, with open borders; 164 064 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/bridge__source.webp) | ![AutoRemesher](img/bridge__autoremesher.webp) | ![openclare](img/bridge__openclare.webp) |
| 164 064 triangles | 1 893 quads | 2 971 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | — | — | — | — | — | — |
| AutoRemesher | 19 % | 8 % | 62 % | 10 % | 4 | 70 |
| openclare | 26 % | 0 % | 40 % | 34 % | 1 | 94 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 990 | **96** | 100 | 100 | 100 | 80 | — | 100 | 74 | 100 | 96 | 62 |
| integer-grid | 990 | **96** | 100 | 98 | 100 | 81 | — | 100 | 76 | 100 | 96 | 67 |
| openclare-uniform | 1019 | **95** | 100 | 100 | 100 | 78 | — | 100 | 76 | 100 | 92 | 63 |
| quadwild-bimdf | 2318 | **60** | 100 | 62 | 34 | 84 | — | 75 | 24 | 33 | 0 | 0 |
| instant-meshes | 817 | **49** | 40 | 58 | 96 | 3 | — | 59 | 41 | 61 | 27 | 89 |
| instant-meshes-jakob | 987 | **47** | 0 | 56 | 100 | 0 | — | 72 | 36 | 59 | 95 | 87 |
| autoremesher | 748 | **42** | 0 | 79 | 47 | 35 | — | 78 | — | 70 | 0 | 100 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2997 | **97** | 100 | 98 | 100 | 86 | — | 100 | 81 | 100 | 100 | 58 |
| **openclare** | 2971 | **96** | 100 | 100 | 100 | 81 | — | 100 | 83 | 100 | 96 | 60 |
| integer-grid | 2864 | **92** | 100 | 96 | 100 | 86 | — | 100 | 82 | 78 | 82 | 48 |
| instant-meshes-jakob | 3023 | **80** | 100 | 65 | 100 | 67 | — | 100 | 30 | 54 | 97 | 100 |
| autoremesher | 1893 | **80** | 93 | 92 | 100 | 70 | — | 100 | — | 72 | 0 | 84 |
| instant-meshes | 2903 | **73** | 80 | 70 | 100 | 47 | — | 94 | 33 | 51 | 87 | 75 |
| quadwild-bimdf | 3563 | **70** | 100 | 73 | 62 | 87 | — | 100 | 26 | 33 | 25 | 0 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8092 | **92** | 100 | 91 | 100 | 87 | 66 | 100 | 74 | 100 | 95 | 25 |
| openclare-uniform | 7892 | **89** | 100 | 85 | 100 | 87 | 48 | 100 | 77 | 100 | 95 | 31 |
| integer-grid | 7220 | **79** | 100 | 85 | 100 | 86 | 26 | 100 | 82 | 57 | 61 | 0 |
| instant-meshes-jakob | 7991 | **74** | 100 | 59 | 100 | 87 | 13 | 100 | 32 | 55 | 100 | 100 |
| autoremesher | 4954 | **74** | 97 | 83 | 100 | 82 | 14 | 100 | — | 82 | 0 | 75 |
| instant-meshes | 7874 | **70** | 80 | 60 | 100 | 76 | 17 | 100 | 39 | 60 | 94 | 84 |
| quadwild-bimdf | 8226 | **54** | 0 | 73 | 77 | 86 | 56 | 100 | 30 | 19 | 89 | 0 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.
