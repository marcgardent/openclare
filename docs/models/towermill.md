# towermill

An extra model; 14 998 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/towermill__source.webp) | ![QuadriFlow (Blender)](img/towermill__quadriflow.webp) | ![AutoRemesher](img/towermill__autoremesher.webp) | ![openclare](img/towermill__openclare.webp) |
| 14 998 triangles | 2 755 quads | 1 088 quads | 2 304 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 1 % | 11 % | 88 % | 0 % | 20 | 61 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | — | — | — | — | — | — |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 21313 | **40** | 0 | 47 | 27 | 76 | 87 | 73 | 7 | 39 | 0 | 0 |
| quadriflow | 866 | **31** | 0 | 63 | 62 | 27 | 27 | 0 | 2 | 33 | 46 | 100 |
| integer-grid | 751 | **30** | 0 | 66 | 64 | 30 | 20 | 30 | — | — | 0 | 48 |
| openclare-uniform | 751 | **30** | 0 | 66 | 64 | 30 | 20 | 30 | — | — | 0 | 38 |
| **openclare** | 751 | **30** | 0 | 66 | 64 | 30 | 20 | 30 | — | — | 0 | 31 |
| instant-meshes | 482 | **18** | 0 | 44 | 12 | 15 | 12 | 0 | 6 | 54 | 0 | 100 |
| instant-meshes-jakob | 1165 | **13** | 0 | 31 | 11 | 8 | 15 | 1 | — | — | 34 | 100 |
| autoremesher | 405 | **6** | 0 | 30 | 0 | 0 | 4 | 0 | — | — | 0 | 93 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 3015 | **62** | 100 | 57 | 68 | 30 | 21 | 100 | 12 | 44 | 98 | 0 |
| **openclare** | 2360 | **39** | 0 | 63 | 83 | 36 | 19 | 83 | — | — | 15 | 1 |
| integer-grid | 2360 | **39** | 0 | 63 | 83 | 36 | 19 | 83 | — | — | 15 | 19 |
| quadwild-bimdf | 21458 | **37** | 0 | 43 | 28 | 73 | 73 | 73 | 7 | 42 | 0 | 0 |
| quadriflow | 2724 | **35** | 0 | 64 | 77 | 34 | 33 | 11 | 2 | 26 | 63 | 85 |
| instant-meshes-jakob | 3121 | **29** | 0 | 46 | 45 | 4 | 19 | 39 | — | — | 84 | 100 |
| instant-meshes | 1904 | **19** | 0 | 43 | 33 | 16 | 12 | 0 | 0 | 49 | 0 | 100 |
| autoremesher | 1088 | **13** | 0 | 43 | 33 | 0 | 5 | 0 | — | — | 0 | 86 |

Lines of the scene, as openclare reports them: 4 edges laid along the guide curves and the borders between materials.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| integer-grid | 7106 | **50** | 0 | 71 | 90 | 51 | 27 | 100 | — | — | 55 | 0 |
| openclare-uniform | 7106 | **50** | 0 | 71 | 90 | 51 | 27 | 100 | — | — | 55 | 0 |
| **openclare** | 7103 | **50** | 0 | 71 | 90 | 51 | 27 | 100 | — | — | 55 | 0 |
| quadriflow | 7180 | **43** | 0 | 76 | 92 | 49 | 43 | 63 | 3 | 5 | 59 | 54 |
| quadwild-bimdf | 22444 | **35** | 0 | 46 | 35 | 70 | 47 | 77 | 7 | 37 | 0 | 0 |
| instant-meshes-jakob | 9083 | **34** | 0 | 61 | 68 | 5 | 26 | 63 | — | — | 46 | 94 |
| instant-meshes | 5696 | **27** | 0 | 59 | 57 | 26 | 14 | 0 | 5 | 58 | 0 | 100 |
| autoremesher | 2664 | **21** | 0 | 56 | 39 | 10 | 3 | 40 | — | — | 0 | 65 |

Lines of the scene, as openclare reports them: 26 edges laid along the guide curves and the borders between materials.
