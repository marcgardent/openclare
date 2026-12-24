# stonemill

An extra model; 14 942 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/stonemill__source.webp) | ![QuadriFlow (Blender)](img/stonemill__quadriflow.webp) | ![AutoRemesher](img/stonemill__autoremesher.webp) | ![openclare](img/stonemill__openclare.webp) |
| 14 942 triangles | 2 635 quads | 1 809 quads | 3 008 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 2 % | 5 % | 92 % | 0 % | 12 | 92 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 10 % | 2 % | 88 % | 0 % | 3 | 131 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 992 | **67** | 100 | 59 | 92 | 50 | 30 | 100 | 8 | 31 | 97 | 32 |
| **openclare** | 1003 | **61** | 100 | 49 | 54 | 48 | 41 | 42 | 8 | 57 | 99 | 8 |
| integer-grid | 858 | **37** | 0 | 56 | 88 | 15 | 20 | 68 | — | — | 43 | 26 |
| instant-meshes-jakob | 1062 | **34** | 0 | 50 | 91 | 6 | 20 | 37 | 2 | 33 | 75 | 97 |
| quadriflow | 938 | **33** | 0 | 51 | 73 | 12 | 33 | 9 | 1 | 44 | 75 | 100 |
| quadwild-bimdf | 18075 | **33** | 0 | 35 | 11 | 69 | 60 | 66 | 1 | 51 | 0 | 0 |
| instant-meshes | 738 | **25** | 0 | 43 | 81 | 0 | 10 | 34 | 0 | 45 | 0 | 100 |
| autoremesher | 703 | **22** | 0 | 37 | 77 | 0 | 5 | 46 | — | — | 0 | 100 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 3010 | **74** | 100 | 65 | 93 | 52 | 40 | 100 | 19 | 66 | 99 | 0 |
| openclare-uniform | 2995 | **72** | 100 | 64 | 100 | 55 | 27 | 100 | 27 | 49 | 99 | 19 |
| quadriflow | 2635 | **48** | 40 | 60 | 92 | 16 | 34 | 72 | 1 | 44 | 51 | 84 |
| instant-meshes-jakob | 3039 | **46** | 0 | 59 | 100 | 21 | 23 | 74 | — | — | 95 | 100 |
| integer-grid | 2607 | **44** | 0 | 58 | 89 | 33 | 23 | 100 | — | — | 48 | 21 |
| instant-meshes | 2664 | **39** | 20 | 57 | 91 | 0 | 13 | 57 | 3 | 52 | 55 | 100 |
| autoremesher | 1809 | **30** | 0 | 53 | 81 | 0 | 7 | 95 | — | — | 0 | 100 |
| quadwild-bimdf | 18102 | **28** | 0 | 30 | 13 | 56 | 37 | 66 | 1 | 51 | 0 | 0 |

Lines of the scene, as openclare reports them: 11 edges laid along the guide curves and the borders between materials, lines let go on 2 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8025 | **79** | 100 | 76 | 100 | 67 | 24 | 100 | 42 | 77 | 99 | 0 |
| **openclare** | 7924 | **78** | 100 | 78 | 100 | 72 | 27 | 100 | 27 | 65 | 96 | 0 |
| quadriflow | 6712 | **53** | 40 | 63 | 92 | 58 | 29 | 99 | 3 | 35 | 36 | 58 |
| instant-meshes-jakob | 8126 | **49** | 0 | 68 | 100 | 17 | 23 | 97 | — | — | 94 | 98 |
| instant-meshes | 7233 | **42** | 0 | 62 | 100 | 20 | 13 | 77 | 3 | 53 | 62 | 99 |
| integer-grid | 5539 | **37** | 0 | 52 | 73 | 41 | 24 | 100 | — | — | 0 | 0 |
| autoremesher | 4327 | **29** | 0 | 61 | 84 | 0 | 5 | 100 | — | 4 | 0 | 73 |
| quadwild-bimdf | 18981 | **24** | 0 | 32 | 25 | 28 | 14 | 70 | 1 | 50 | 0 | 0 |
