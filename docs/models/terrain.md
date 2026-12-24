# terrain

An extra model, with open borders; 543 557 triangles in the source.
Its licence does not allow passing it on: the model is not in the repository (`make blenderkit`).
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/terrain__source.webp) | ![QuadriFlow (Blender)](img/terrain__quadriflow.webp) | ![AutoRemesher](img/terrain__autoremesher.webp) | ![openclare](img/terrain__openclare.webp) |
| 543 557 triangles | 2 775 quads | 919 quads | 3 032 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 0 % | 53 % | 47 % | 0 | 46 |
| AutoRemesher | 0 % | 0 % | 68 % | 32 % | 0 | 27 |
| openclare | 3 % | 0 % | 76 % | 21 % | 0 | 107 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadriflow | 872 | **59** | 100 | 23 | 100 | 40 | 8 | 100 | 65 | 50 | 49 | 33 |
| **openclare** | 880 | **52** | 95 | 23 | 75 | 44 | 9 | 52 | — | 50 | 52 | 0 |
| integer-grid | 880 | **52** | 95 | 23 | 75 | 44 | 9 | 52 | — | 50 | 52 | 0 |
| openclare-uniform | 880 | **52** | 95 | 23 | 75 | 44 | 9 | 52 | — | 50 | 52 | 0 |
| instant-meshes | 573 | **48** | 100 | 24 | 97 | 5 | 3 | 78 | 31 | 50 | 0 | 54 |
| autoremesher | 308 | **9** | 0 | 1 | 0 | 0 | 1 | 53 | — | 34 | 0 | 85 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 3015 | **67** | 100 | 28 | 100 | 64 | 19 | 100 | 42 | 53 | 98 | 11 |
| openclare-uniform | 2978 | **66** | 100 | 23 | 100 | 55 | 13 | 100 | 68 | 50 | 97 | 17 |
| quadriflow | 2717 | **60** | 100 | 16 | 100 | 43 | 11 | 100 | 70 | 50 | 62 | 30 |
| autoremesher | 919 | **47** | 85 | 15 | 100 | 15 | 2 | 100 | — | 50 | 0 | 81 |
| instant-meshes | 1785 | **47** | 100 | 10 | 98 | 12 | 5 | 86 | 28 | 50 | 0 | 52 |
| integer-grid | 2417 | **36** | 0 | 34 | 80 | 51 | 11 | 90 | — | — | 22 | 0 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8029 | **68** | 100 | 29 | 100 | 74 | 20 | 100 | 20 | 51 | 99 | 0 |
| openclare-uniform | 7859 | **66** | 100 | 31 | 100 | 62 | 15 | 100 | 33 | 50 | 93 | 8 |
| quadriflow | 6963 | **59** | 100 | 10 | 100 | 49 | 12 | 100 | 70 | 50 | 48 | 29 |
| integer-grid | 6553 | **58** | 100 | 32 | 84 | 57 | 12 | 100 | 26 | 49 | 28 | 0 |
| autoremesher | 2975 | **49** | 88 | 11 | 100 | 26 | 4 | 100 | — | 50 | 0 | 64 |
| instant-meshes | 4698 | **35** | 40 | 6 | 100 | 4 | 6 | 91 | 25 | 50 | 0 | 49 |
