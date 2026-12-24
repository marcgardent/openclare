# watermill

An extra model; 14 934 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/watermill__source.webp) | ![QuadriFlow (Blender)](img/watermill__quadriflow.webp) | ![AutoRemesher](img/watermill__autoremesher.webp) | ![openclare](img/watermill__openclare.webp) |
| 14 934 triangles | 2 721 quads | 709 quads | 2 242 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 2 % | 7 % | 89 % | 3 % | 27 | 76 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | — | — | — | — | — | — |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 26365 | **35** | 0 | 46 | 12 | 67 | 81 | 65 | 5 | 38 | 0 | 0 |
| integer-grid | 793 | **23** | 0 | 40 | 56 | 20 | 21 | 8 | — | — | 17 | 33 |
| **openclare** | 756 | **22** | 0 | 41 | 56 | 21 | 22 | 7 | — | — | 2 | 19 |
| openclare-uniform | 756 | **21** | 0 | 41 | 56 | 21 | 22 | 3 | — | — | 2 | 22 |
| quadriflow | 763 | **21** | 0 | 43 | 53 | 2 | 22 | 0 | 2 | 42 | 5 | 100 |
| instant-meshes | 472 | **17** | 0 | 36 | 25 | 4 | 10 | 0 | 6 | 54 | 0 | 100 |
| instant-meshes-jakob | 1277 | **14** | 0 | 35 | 27 | 1 | 19 | 14 | — | — | 0 | 100 |
| autoremesher | 225 | **4** | 0 | 22 | 0 | 0 | 1 | 0 | — | — | 0 | 90 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadriflow | 2675 | **35** | 0 | 54 | 79 | 19 | 31 | 37 | 3 | 39 | 57 | 82 |
| integer-grid | 2484 | **33** | 0 | 48 | 81 | 23 | 21 | 53 | — | — | 31 | 10 |
| quadwild-bimdf | 26476 | **32** | 0 | 44 | 12 | 64 | 63 | 65 | 6 | 39 | 0 | 0 |
| openclare-uniform | 2499 | **32** | 0 | 47 | 73 | 26 | 21 | 48 | — | — | 33 | 0 |
| **openclare** | 2496 | **32** | 0 | 46 | 73 | 25 | 21 | 47 | — | — | 33 | 0 |
| instant-meshes-jakob | 3434 | **27** | 0 | 45 | 56 | 0 | 23 | 42 | — | — | 42 | 100 |
| instant-meshes | 1784 | **20** | 0 | 42 | 46 | 7 | 12 | 0 | 6 | 55 | 0 | 100 |
| autoremesher | 709 | **7** | 0 | 19 | 22 | 0 | 3 | 0 | — | — | 0 | 82 |

Lines of the scene, as openclare reports them: 4 edges laid along the guide curves and the borders between materials.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| integer-grid | 7458 | **46** | 0 | 60 | 92 | 28 | 31 | 87 | — | — | 73 | 0 |
| **openclare** | 7363 | **44** | 0 | 59 | 88 | 27 | 29 | 85 | — | — | 68 | 0 |
| openclare-uniform | 7363 | **44** | 0 | 59 | 88 | 28 | 30 | 84 | — | — | 68 | 0 |
| quadriflow | 7305 | **41** | 0 | 63 | 93 | 27 | 35 | 62 | 4 | 28 | 65 | 56 |
| instant-meshes-jakob | 8583 | **36** | 0 | 55 | 73 | 1 | 24 | 63 | — | — | 71 | 94 |
| quadwild-bimdf | 27216 | **30** | 0 | 43 | 16 | 61 | 40 | 67 | 6 | 39 | 0 | 0 |
| instant-meshes | 5504 | **27** | 0 | 54 | 65 | 16 | 12 | 13 | 11 | 53 | 0 | 93 |
| autoremesher | 2507 | **11** | 0 | 40 | 22 | 0 | 4 | 0 | — | — | 0 | 54 |

Lines of the scene, as openclare reports them: 17 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.
