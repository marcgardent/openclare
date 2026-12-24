# ogre

An organic model; 199 764 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/ogre__source.webp) | ![QuadriFlow (Blender)](img/ogre__quadriflow.webp) | ![AutoRemesher](img/ogre__autoremesher.webp) | ![openclare](img/ogre__openclare.webp) |
| 199 764 triangles | 3 049 quads | 1 081 quads | 2 965 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 2 % | 10 % | 89 % | 0 % | 14 | 250 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 18 % | 9 % | 73 % | 0 % | 21 | 122 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 997 | **82** | 100 | 78 | 98 | 47 | 43 | 100 | 58 | 100 | 99 | 51 |
| **openclare** | 984 | **72** | 100 | 77 | 92 | 65 | 37 | 49 | 33 | 53 | 94 | 5 |
| instant-meshes | 928 | **47** | 80 | 25 | 91 | 0 | 17 | 42 | 8 | 50 | 71 | 82 |
| integer-grid | 742 | **45** | 0 | 72 | 79 | 17 | 18 | 99 | 46 | 100 | 0 | 51 |
| quadriflow | 891 | **37** | 60 | 11 | 64 | 0 | 24 | 78 | 0 | 27 | 56 | 76 |
| autoremesher | 311 | **36** | 87 | 37 | 69 | 0 | 0 | 34 | — | 15 | 0 | 96 |
| instant-meshes-jakob | 989 | **32** | 0 | 34 | 96 | 0 | 20 | 42 | 5 | 21 | 96 | 100 |
| quadwild-bimdf | 2845 | **30** | 0 | 40 | 23 | 78 | 37 | 83 | 13 | 10 | 0 | 0 |

Lines of the scene, as openclare reports them: 3 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 2972 | **79** | 100 | 71 | 100 | 67 | 54 | 100 | 36 | 61 | 96 | 0 |
| openclare-uniform | 3048 | **74** | 100 | 60 | 100 | 47 | 59 | 100 | 27 | 46 | 94 | 3 |
| integer-grid | 2661 | **67** | 100 | 58 | 97 | 11 | 61 | 100 | 32 | 58 | 55 | 30 |
| instant-meshes-jakob | 3030 | **60** | 100 | 33 | 100 | 11 | 30 | 89 | 4 | 40 | 96 | 83 |
| quadwild-bimdf | 3818 | **53** | 100 | 43 | 51 | 79 | 14 | 100 | 20 | 17 | 0 | 1 |
| instant-meshes | 2876 | **51** | 80 | 26 | 100 | 4 | 14 | 79 | 3 | 44 | 83 | 85 |
| quadriflow | 2935 | **41** | 20 | 22 | 76 | 13 | 39 | 100 | 3 | 37 | 83 | 73 |
| autoremesher | 1081 | **30** | 0 | 43 | 86 | 19 | 8 | 72 | — | — | 0 | 97 |

Lines of the scene, as openclare reports them: 21 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8034 | **87** | 100 | 70 | 100 | 79 | 77 | 100 | 40 | 89 | 98 | 0 |
| **openclare** | 8086 | **86** | 100 | 74 | 98 | 88 | 74 | 100 | 36 | 78 | 96 | 0 |
| integer-grid | 6846 | **70** | 100 | 70 | 94 | 50 | 66 | 100 | 24 | 36 | 42 | 0 |
| quadwild-bimdf | 8168 | **63** | 100 | 47 | 72 | 75 | 12 | 100 | 23 | 24 | 92 | 1 |
| instant-meshes-jakob | 8042 | **45** | 0 | 38 | 100 | 43 | 30 | 100 | 2 | 35 | 98 | 83 |
| instant-meshes | 7836 | **44** | 0 | 33 | 100 | 32 | 26 | 95 | 2 | 53 | 92 | 82 |
| quadriflow | 7763 | **43** | 0 | 33 | 79 | 51 | 40 | 100 | 5 | 28 | 88 | 65 |
| autoremesher | 4622 | **41** | 0 | 66 | 100 | 22 | 27 | 100 | — | 38 | 0 | 72 |

Lines of the scene, as openclare reports them: 12 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.
