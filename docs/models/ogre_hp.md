# ogre_hp

An extra model; 4 686 394 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/ogre_hp__source.webp) | ![AutoRemesher](img/ogre_hp__autoremesher.webp) | ![openclare](img/ogre_hp__openclare.webp) |
| 4 686 394 triangles | 1 283 quads | 3 048 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | — | — | — | — | — | — |
| AutoRemesher | 10 % | 17 % | 73 % | 0 % | 12 | 51 |
| openclare | 19 % | 5 % | 76 % | 0 % | 8 | 122 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1001 | **79** | 100 | 58 | 100 | 51 | 37 | 100 | 61 | 100 | 100 | 0 |
| **openclare** | 1012 | **65** | 100 | 37 | 92 | 61 | 46 | 39 | 28 | 47 | 95 | 0 |
| quadwild-bimdf | 1097 | **55** | 100 | 37 | 67 | 0 | 16 | 100 | 43 | 57 | 61 | 4 |
| integer-grid | 754 | **53** | 100 | 52 | 80 | 25 | 13 | 98 | 24 | 33 | 2 | 0 |
| instant-meshes | 940 | **45** | 80 | 20 | 86 | 0 | 39 | 31 | 3 | 37 | 76 | 0 |
| instant-meshes-jakob | 1020 | **38** | 0 | 26 | 93 | 0 | 41 | 51 | 11 | 57 | 92 | 4 |
| autoremesher | 334 | **16** | 0 | 25 | 59 | 0 | 0 | 36 | — | 17 | 0 | 38 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 9 edges laid along the guide curves and the borders between materials, 6 along the sharp curves, lines let go on 1 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 3003 | **79** | 100 | 62 | 100 | 51 | 44 | 100 | 39 | 95 | 100 | 0 |
| **openclare** | 3039 | **78** | 100 | 75 | 100 | 69 | 27 | 89 | 36 | 77 | 95 | 0 |
| integer-grid | 2412 | **59** | 100 | 54 | 91 | 16 | 48 | 100 | 20 | 31 | 22 | 0 |
| quadwild-bimdf | 2988 | **56** | 100 | 42 | 63 | 0 | 1 | 100 | 52 | 50 | 98 | 5 |
| instant-meshes | 2836 | **46** | 60 | 28 | 100 | 0 | 7 | 73 | 4 | 53 | 78 | 0 |
| instant-meshes-jakob | 3024 | **41** | 0 | 36 | 100 | 12 | 25 | 82 | 6 | 47 | 97 | 3 |
| autoremesher | 1283 | **28** | 0 | 39 | 86 | 19 | 2 | 82 | — | 18 | 0 | 37 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 8086 | **82** | 100 | 88 | 100 | 90 | 13 | 100 | 34 | 80 | 96 | 0 |
| openclare-uniform | 8087 | **79** | 100 | 73 | 100 | 75 | 21 | 100 | 44 | 82 | 96 | 0 |
| integer-grid | 6468 | **63** | 99 | 66 | 93 | 50 | 13 | 100 | — | 32 | 23 | 0 |
| quadwild-bimdf | 7746 | **54** | 100 | 40 | 56 | 0 | 2 | 100 | 57 | 50 | 87 | 2 |
| instant-meshes-jakob | 8063 | **45** | 0 | 38 | 100 | 50 | 29 | 100 | 1 | 31 | 97 | 5 |
| instant-meshes | 7700 | **41** | 0 | 38 | 100 | 20 | 15 | 92 | 3 | 49 | 85 | 0 |
| autoremesher | 4422 | **39** | 0 | 59 | 100 | 33 | 11 | 100 | — | — | 0 | 33 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |
