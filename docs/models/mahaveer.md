# mahaveer

An extra model, with open borders; 418 472 triangles in the source.
Its licence does not allow passing it on: the model is not in the repository (`make blenderkit`).
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/mahaveer__source.webp) | ![AutoRemesher](img/mahaveer__autoremesher.webp) | ![openclare](img/mahaveer__openclare.webp) |
| 418 472 triangles | 1 325 quads | 3 322 quads |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| integer-grid | 670 | **62** | 82 | 93 | 72 | 25 | 17 | 78 | — | 86 | 0 | 33 |
| instant-meshes | 530 | **22** | 0 | 72 | 53 | 0 | 12 | 0 | 19 | 28 | 0 | 61 |
| openclare-uniform | 1993 | **22** | 0 | 87 | 0 | 0 | 30 | 0 | 74 | 19 | 0 | 0 |
| autoremesher | 636 | **19** | 0 | 94 | 0 | 0 | 17 | 0 | — | — | 0 | 98 |
| **openclare** | 1837 | **14** | 0 | 43 | 0 | 0 | 29 | 0 | 69 | 13 | 0 | 0 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 4 edges laid along the guide curves and the borders between materials, lines let go on 3 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| integer-grid | 2070 | **70** | 86 | 100 | 92 | 36 | 13 | 100 | — | 99 | 0 | 2 |
| instant-meshes | 1680 | **33** | 0 | 85 | 91 | 0 | 1 | 48 | 23 | 41 | 0 | 62 |
| **openclare** | 3215 | **30** | 0 | 96 | 1 | 14 | 31 | 0 | — | — | 71 | 0 |
| openclare-uniform | 1810 | **19** | 0 | 56 | 0 | 14 | 31 | 0 | 69 | 19 | 0 | 0 |
| autoremesher | 1325 | **19** | 0 | 91 | 0 | 9 | 7 | 0 | — | — | 0 | 92 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 4 edges laid along the guide curves and the borders between materials, lines let go on 4 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| integer-grid | 5713 | **68** | 92 | 100 | 97 | 34 | 20 | 100 | — | 64 | 0 | 0 |
| openclare-uniform | 7925 | **58** | 0 | 100 | 91 | 40 | 47 | 84 | — | 50 | 96 | 0 |
| **openclare** | 7765 | **50** | 0 | 85 | 66 | 39 | 38 | 79 | — | — | 88 | 0 |
| instant-meshes | 5308 | **40** | 0 | 90 | 98 | 15 | 3 | 72 | 28 | 55 | 0 | 57 |
| autoremesher | 2996 | **25** | 0 | 91 | 30 | 14 | 10 | 10 | — | — | 0 | 80 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 24 edges laid along the guide curves and the borders between materials, lines let go on 3 pieces.
