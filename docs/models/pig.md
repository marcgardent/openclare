# pig

An organic model; 100 062 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/pig__source.webp) | ![QuadriFlow (Blender)](img/pig__quadriflow.webp) | ![AutoRemesher](img/pig__autoremesher.webp) | ![openclare](img/pig__openclare.webp) |
| 100 062 triangles | 2 675 quads | 1 808 quads | 3 027 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 10 % | 90 % | 0 % | 12 | 218 |
| AutoRemesher | 11 % | 6 % | 84 % | 0 % | 5 | 113 |
| openclare | 23 % | 6 % | 70 % | 0 % | 9 | 179 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 981 | **83** | 100 | 80 | 100 | 79 | 61 | 77 | 40 | 78 | 92 | 36 |
| openclare-uniform | 997 | **83** | 100 | 70 | 100 | 61 | 64 | 100 | 45 | 84 | 99 | 47 |
| integer-grid | 884 | **66** | 100 | 64 | 95 | 29 | 36 | 100 | 44 | 43 | 54 | 52 |
| quadwild-bimdf | 1525 | **39** | 0 | 50 | 48 | 74 | 43 | 95 | 29 | 35 | 0 | 27 |
| instant-meshes-jakob | 951 | **35** | 0 | 50 | 98 | 0 | 9 | 44 | — | — | 80 | 98 |
| instant-meshes | 936 | **33** | 0 | 44 | 91 | 0 | 8 | 59 | 3 | 39 | 74 | 100 |
| autoremesher | 548 | **29** | 0 | 55 | 76 | 5 | 7 | 24 | — | 65 | 0 | 97 |
| quadriflow | 861 | **25** | 0 | 36 | 56 | 0 | 18 | 62 | 2 | 20 | 44 | 94 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2996 | **89** | 100 | 90 | 100 | 86 | 60 | 100 | 43 | 88 | 99 | 25 |
| openclare-uniform | 2963 | **84** | 100 | 79 | 100 | 81 | 54 | 100 | 55 | 71 | 95 | 34 |
| integer-grid | 2746 | **73** | 97 | 75 | 99 | 57 | 31 | 100 | — | 49 | 66 | 50 |
| quadwild-bimdf | 3093 | **67** | 100 | 57 | 70 | 74 | 19 | 100 | 30 | 36 | 88 | 22 |
| autoremesher | 1808 | **61** | 85 | 77 | 95 | 21 | 17 | 95 | — | 65 | 0 | 89 |
| instant-meshes | 3048 | **52** | 40 | 44 | 100 | 44 | 15 | 86 | 5 | 47 | 94 | 100 |
| instant-meshes-jakob | 2994 | **47** | 0 | 46 | 100 | 39 | 29 | 92 | 10 | 45 | 99 | 100 |
| quadriflow | 2675 | **32** | 0 | 35 | 63 | 5 | 21 | 100 | 2 | 33 | 57 | 83 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8001 | **94** | 100 | 95 | 100 | 90 | 85 | 100 | 56 | 91 | 100 | 5 |
| openclare-uniform | 7886 | **90** | 100 | 88 | 100 | 81 | 82 | 100 | 60 | 86 | 94 | 9 |
| integer-grid | 7441 | **80** | 99 | 87 | 99 | 77 | 47 | 100 | — | 50 | 72 | 0 |
| instant-meshes | 8092 | **68** | 80 | 53 | 100 | 69 | 39 | 100 | 4 | 43 | 95 | 96 |
| instant-meshes-jakob | 8094 | **54** | 0 | 58 | 100 | 62 | 48 | 100 | 8 | 45 | 95 | 100 |
| quadwild-bimdf | 8056 | **49** | 0 | 56 | 74 | 61 | 23 | 100 | 21 | 50 | 97 | 27 |
| autoremesher | 4682 | **48** | 0 | 78 | 100 | 68 | 40 | 100 | — | 20 | 0 | 58 |
| quadriflow | 6973 | **32** | 0 | 46 | 80 | 0 | 31 | 100 | 2 | 6 | 49 | 77 |

Lines of the scene, as openclare reports them: 5 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.
