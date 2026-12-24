# venturi

An extra model; 40 764 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/venturi__source.webp) | ![AutoRemesher](img/venturi__autoremesher.webp) | ![openclare](img/venturi__openclare.webp) |
| 40 764 triangles | 4 046 quads | 3 828 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | — | — | — | — | — | — |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 16 % | 18 % | 65 % | 0 % | 53 | 94 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 997 | **64** | 100 | 83 | 50 | 50 | 20 | 0 | 51 | 73 | 99 | 46 |
| **openclare** | 953 | **54** | 92 | 74 | 70 | 37 | 28 | 0 | — | 13 | 81 | 0 |
| instant-meshes-jakob | 1002 | **31** | 0 | 63 | 52 | 17 | 8 | 0 | — | — | 99 | 100 |
| integer-grid | 769 | **30** | 0 | 59 | 64 | 37 | 10 | 0 | — | 57 | 8 | 38 |
| quadwild-bimdf | 7265 | **30** | 0 | 85 | 0 | 61 | 47 | 0 | — | — | 0 | 0 |
| autoremesher | 2390 | **20** | 0 | 96 | 0 | 18 | 5 | 0 | — | — | 0 | 98 |
| instant-meshes | 639 | **20** | 0 | 66 | 43 | 11 | 10 | 0 | 28 | 15 | 0 | 100 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 0 edges laid along the guide curves and the borders between materials, 369 faces left across a border, lines let go on 6 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2852 | **71** | 97 | 85 | 92 | 45 | 46 | 78 | — | 31 | 80 | 28 |
| **openclare** | 2905 | **65** | 97 | 73 | 80 | 44 | 44 | 56 | — | 21 | 87 | 15 |
| integer-grid | 2729 | **65** | 97 | 73 | 91 | 34 | 10 | 80 | — | 49 | 64 | 28 |
| instant-meshes-jakob | 3017 | **35** | 0 | 65 | 70 | 11 | 2 | 28 | — | — | 98 | 100 |
| instant-meshes | 2489 | **33** | 0 | 74 | 66 | 31 | 7 | 0 | 41 | 47 | 32 | 100 |
| quadwild-bimdf | 7839 | **28** | 0 | 83 | 0 | 72 | 24 | 2 | — | — | 0 | 0 |
| autoremesher | 4046 | **17** | 0 | 74 | 0 | 26 | 3 | 0 | — | — | 0 | 95 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 12 edges laid along the guide curves and the borders between materials, 668 faces left across a border, lines let go on 4 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 7942 | **77** | 98 | 89 | 100 | 47 | 40 | 100 | — | 40 | 97 | 0 |
| integer-grid | 7234 | **73** | 97 | 81 | 100 | 61 | 40 | 100 | — | 30 | 62 | 0 |
| **openclare** | 8236 | **70** | 98 | 82 | 89 | 48 | 40 | 84 | — | 24 | 88 | 0 |
| instant-meshes-jakob | 7990 | **52** | 0 | 87 | 100 | 32 | 8 | 89 | — | — | 100 | 91 |
| instant-meshes | 7693 | **45** | 0 | 78 | 86 | 57 | 10 | 23 | 45 | 50 | 85 | 91 |
| quadwild-bimdf | 10870 | **33** | 0 | 90 | 9 | 81 | 5 | 46 | — | — | 0 | 0 |
| autoremesher | 7212 | **28** | 0 | 85 | 0 | 34 | 20 | 0 | — | — | 61 | 90 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 16 edges laid along the guide curves and the borders between materials, 1137 faces left across a border, lines let go on 7 pieces.
