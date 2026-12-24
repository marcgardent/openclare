# rose

An organic model; 140 336 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/rose__source.webp) | ![QuadriFlow (Blender)](img/rose__quadriflow.webp) | ![AutoRemesher](img/rose__autoremesher.webp) | ![openclare](img/rose__openclare.webp) |
| 140 336 triangles | 2 208 quads | 636 quads | 3 624 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 3 % | 18 % | 80 % | 1 % | 82 | 38 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 3 % | 27 % | 70 % | 0 % | 566 | 39 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 26848 | **30** | 0 | 38 | 23 | 56 | 77 | 55 | 12 | 11 | 0 | 0 |
| instant-meshes | 543 | **19** | 0 | 22 | 26 | 0 | 4 | 100 | 8 | 37 | 0 | 89 |
| **openclare** | 1493 | **15** | 0 | 58 | 0 | 4 | 30 | 0 | — | — | 0 | 0 |
| instant-meshes-jakob | 1151 | **15** | 0 | 16 | 17 | 16 | 11 | 0 | 20 | 32 | 40 | 85 |
| openclare-uniform | 1467 | **14** | 0 | 69 | 0 | 0 | 28 | 0 | — | 1 | 0 | 0 |
| quadriflow | 494 | **10** | 0 | 26 | 37 | 0 | 7 | 0 | 8 | 4 | 0 | 83 |
| integer-grid | 271 | **9** | 0 | 29 | 20 | 0 | 4 | 0 | — | — | 0 | 23 |
| autoremesher | 157 | **5** | 0 | 29 | 0 | 0 | 1 | 0 | — | — | 0 | 100 |

Lines of the scene, as openclare reports them: 2 edges laid along the guide curves and the borders between materials, lines let go on 9 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 3267 | **28** | 0 | 48 | 19 | 54 | 35 | 0 | — | 16 | 64 | 0 |
| quadwild-bimdf | 26871 | **27** | 0 | 38 | 22 | 52 | 56 | 56 | 12 | 11 | 0 | 0 |
| instant-meshes-jakob | 3076 | **22** | 0 | 20 | 53 | 13 | 12 | 0 | — | — | 90 | 91 |
| **openclare** | 3481 | **19** | 0 | 47 | 0 | 37 | 35 | 0 | — | 3 | 36 | 0 |
| integer-grid | 2204 | **18** | 0 | 35 | 65 | 14 | 10 | 0 | — | — | 0 | 11 |
| instant-meshes | 2219 | **18** | 0 | 25 | 56 | 4 | 8 | 0 | 11 | 56 | 0 | 91 |
| quadriflow | 2085 | **14** | 0 | 29 | 50 | 11 | 11 | 0 | 10 | 9 | 0 | 83 |
| autoremesher | 636 | **4** | 0 | 21 | 0 | 0 | 1 | 0 | — | — | 0 | 94 |

Lines of the scene, as openclare reports them: 3 edges laid along the guide curves and the borders between materials, lines let go on 18 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8157 | **44** | 0 | 56 | 66 | 74 | 40 | 64 | 23 | 16 | 92 | 0 |
| **openclare** | 8256 | **38** | 0 | 62 | 46 | 75 | 38 | 0 | 18 | 25 | 87 | 0 |
| integer-grid | 6775 | **32** | 0 | 45 | 79 | 14 | 18 | 58 | — | — | 39 | 0 |
| instant-meshes-jakob | 8157 | **27** | 0 | 25 | 74 | 6 | 14 | 17 | 8 | 31 | 92 | 81 |
| quadwild-bimdf | 27486 | **24** | 0 | 37 | 26 | 44 | 35 | 58 | 12 | 14 | 0 | 0 |
| instant-meshes | 6927 | **22** | 0 | 27 | 74 | 2 | 9 | 0 | 7 | 40 | 46 | 85 |
| quadriflow | 6758 | **19** | 0 | 30 | 60 | 6 | 18 | 14 | 3 | 10 | 38 | 78 |
| autoremesher | 3828 | **12** | 0 | 29 | 42 | 0 | 4 | 5 | — | — | 0 | 79 |

Lines of the scene, as openclare reports them: 3 edges laid along the guide curves and the borders between materials, lines let go on 29 pieces.
