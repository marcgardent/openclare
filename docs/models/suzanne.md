# suzanne

An organic model, with open borders; 15 744 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/suzanne__source.webp) | ![QuadriFlow (Blender)](img/suzanne__quadriflow.webp) | ![AutoRemesher](img/suzanne__autoremesher.webp) | ![openclare](img/suzanne__openclare.webp) |
| 15 744 triangles | 3 012 quads | 1 255 quads | 2 987 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 2 % | 15 % | 80 % | 0 % | 12 | 233 |
| AutoRemesher | 9 % | 15 % | 77 % | 0 % | 8 | 82 |
| openclare | 17 % | 11 % | 60 % | 12 % | 5 | 174 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 994 | **84** | 100 | 75 | 100 | 78 | 65 | 100 | 46 | 69 | 98 | 59 |
| openclare-uniform | 990 | **83** | 100 | 70 | 100 | 75 | 59 | 100 | 51 | 82 | 96 | 71 |
| quadwild-bimdf | 1043 | **70** | 100 | 61 | 89 | 72 | 27 | 96 | 52 | 37 | 83 | 37 |
| integer-grid | 979 | **49** | 0 | 70 | 98 | 54 | 38 | 100 | 15 | 9 | 92 | 62 |
| quadriflow | 1005 | **44** | 0 | 47 | 90 | 45 | 28 | 83 | 1 | 38 | 96 | 100 |
| instant-meshes | 958 | **37** | 0 | 32 | 87 | 26 | 31 | 48 | 3 | 45 | 83 | 100 |
| instant-meshes-jakob | 989 | **35** | 0 | 34 | 88 | 9 | 14 | 39 | 5 | 52 | 96 | 100 |
| autoremesher | 357 | **22** | 0 | 29 | 54 | 0 | 4 | 83 | 0 | 40 | 0 | 100 |

Lines of the scene, as openclare reports them: 2 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2980 | **88** | 100 | 85 | 100 | 88 | 90 | 100 | 51 | 60 | 97 | 49 |
| openclare-uniform | 2957 | **88** | 100 | 82 | 100 | 87 | 93 | 100 | 41 | 63 | 94 | 50 |
| integer-grid | 2879 | **82** | 100 | 79 | 100 | 85 | 91 | 100 | 37 | 29 | 84 | 59 |
| quadwild-bimdf | 3005 | **77** | 100 | 64 | 100 | 73 | 30 | 100 | 54 | 58 | 99 | 35 |
| instant-meshes | 3070 | **53** | 40 | 38 | 100 | 58 | 20 | 81 | 2 | 51 | 91 | 100 |
| instant-meshes-jakob | 3008 | **48** | 0 | 31 | 100 | 63 | 42 | 92 | 5 | 43 | 99 | 100 |
| quadriflow | 3030 | **46** | 0 | 49 | 96 | 41 | 43 | 100 | 5 | 21 | 96 | 70 |
| autoremesher | 1255 | **36** | 0 | 64 | 82 | 38 | 3 | 95 | — | 30 | 0 | 99 |

Lines of the scene, as openclare reports them: 2 edges laid along the guide curves and the borders between materials.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8030 | **94** | 100 | 87 | 100 | 93 | 99 | 100 | 58 | 84 | 98 | 20 |
| openclare-uniform | 8082 | **91** | 100 | 82 | 100 | 92 | 99 | 100 | 66 | 70 | 96 | 41 |
| integer-grid | 7521 | **82** | 100 | 84 | 100 | 91 | 74 | 100 | 44 | 35 | 76 | 24 |
| quadwild-bimdf | 8101 | **81** | 100 | 58 | 100 | 86 | 52 | 100 | 61 | 70 | 95 | 31 |
| instant-meshes-jakob | 8156 | **75** | 100 | 48 | 100 | 90 | 52 | 100 | 5 | 52 | 92 | 100 |
| quadriflow | 7983 | **75** | 100 | 57 | 100 | 86 | 48 | 100 | 22 | 32 | 97 | 61 |
| instant-meshes | 8098 | **73** | 100 | 40 | 100 | 88 | 52 | 100 | 3 | 44 | 95 | 100 |
| autoremesher | 2647 | **42** | 0 | 72 | 92 | 36 | 43 | 100 | — | 17 | 0 | 83 |

Lines of the scene, as openclare reports them: 2 edges laid along the guide curves and the borders between materials.
