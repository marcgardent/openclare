# jerry

An organic model, with open borders; 39 856 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/jerry__source.webp) | ![QuadriFlow (Blender)](img/jerry__quadriflow.webp) | ![AutoRemesher](img/jerry__autoremesher.webp) | ![openclare](img/jerry__openclare.webp) |
| 39 856 triangles | 3 015 quads | 1 102 quads | 3 012 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 1 % | 82 % | 17 % | 1 | 155 |
| AutoRemesher | 0 % | 13 % | 87 % | 0 % | 6 | 64 |
| openclare | 4 % | 0 % | 90 % | 6 % | 0 | 105 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1011 | **75** | 100 | 54 | 100 | 60 | 48 | 100 | 42 | 60 | 96 | 78 |
| **openclare** | 988 | **68** | 100 | 50 | 76 | 63 | 71 | 39 | 10 | 55 | 95 | 22 |
| integer-grid | 902 | **59** | 100 | 46 | 89 | 20 | 27 | 88 | 17 | 38 | 61 | 59 |
| quadriflow | 900 | **51** | 80 | 28 | 87 | 22 | 20 | 73 | 20 | 50 | 60 | 100 |
| instant-meshes | 900 | **43** | 80 | 18 | 84 | 10 | 9 | 37 | 1 | 50 | 60 | 100 |
| quadwild-bimdf | 2050 | **33** | 0 | 28 | 42 | 73 | 37 | 79 | 16 | 35 | 0 | 18 |
| instant-meshes-jakob | 953 | **28** | 0 | 13 | 75 | 17 | 5 | 35 | 1 | 51 | 81 | 100 |
| autoremesher | 305 | **20** | 48 | 14 | 38 | 0 | 1 | 42 | — | 0 | 0 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2986 | **80** | 100 | 55 | 100 | 73 | 82 | 100 | 22 | 59 | 98 | 67 |
| **openclare** | 3012 | **80** | 100 | 57 | 99 | 81 | 80 | 94 | 19 | 54 | 98 | 18 |
| integer-grid | 2698 | **65** | 99 | 50 | 92 | 38 | 57 | 100 | — | 16 | 60 | 41 |
| quadriflow | 3122 | **60** | 80 | 32 | 81 | 38 | 47 | 100 | 29 | 50 | 84 | 91 |
| instant-meshes | 2926 | **51** | 80 | 27 | 98 | 11 | 14 | 64 | 1 | 51 | 90 | 100 |
| quadwild-bimdf | 3325 | **43** | 0 | 36 | 72 | 65 | 22 | 100 | 27 | 54 | 57 | 18 |
| instant-meshes-jakob | 3123 | **39** | 0 | 26 | 99 | 28 | 21 | 67 | 2 | 52 | 84 | 100 |
| autoremesher | 1102 | **21** | 0 | 31 | 57 | 0 | 7 | 74 | — | 18 | 0 | 91 |

Lines of the scene, as openclare reports them: 5 edges laid along the guide curves and the borders between materials.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8040 | **84** | 100 | 69 | 100 | 87 | 90 | 100 | 18 | 55 | 98 | 0 |
| openclare-uniform | 7992 | **83** | 100 | 66 | 100 | 86 | 76 | 100 | 36 | 58 | 100 | 1 |
| integer-grid | 7348 | **71** | 99 | 62 | 99 | 63 | 46 | 100 | — | 26 | 67 | 0 |
| quadriflow | 7781 | **64** | 80 | 34 | 100 | 44 | 49 | 100 | 36 | 47 | 89 | 64 |
| quadwild-bimdf | 8047 | **63** | 100 | 38 | 83 | 51 | 21 | 100 | 34 | 31 | 98 | 17 |
| instant-meshes | 7962 | **46** | 20 | 31 | 100 | 25 | 27 | 88 | 1 | 51 | 98 | 100 |
| instant-meshes-jakob | 8112 | **45** | 0 | 33 | 100 | 40 | 28 | 97 | 3 | 50 | 94 | 94 |
| autoremesher | 2740 | **35** | 0 | 47 | 87 | 25 | 15 | 100 | — | — | 0 | 88 |

Lines of the scene, as openclare reports them: 11 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.
