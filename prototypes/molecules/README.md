# Molecules on a surface (research prototype)

A study, apart from the openclare engine: points spread on the surface relax like the atoms of a
two-dimensional crystal, and the crystal is read back as a mesh. Python with numpy and scipy only;
it reads an OBJ and writes an OBJ, a JSON of measures and a picture, headless.

- Each molecule carries an orientation with k arms and a small lattice of its own (square for
  k = 4, hexagonal for k = 6). It pulls its neighbours onto the nodes of that lattice; a soft
  repulsion keeps the density even. Round atoms (k = 0, repulsion only) pack in triangles.
- Neighbours are those close along the surface (a bounded Dijkstra on the edges of the source), so
  the crystal never bonds across a gap.
- Points are seeded by geodesic farthest-point sampling (or at random by area). With `--sharp A`,
  corners get a fixed molecule each and every sharp line round(length / spacing) evenly spaced
  ones, with one arm along the line.
- The relaxation is an overdamped motion that cools down. Then the crystal exchanges molecules with
  a reservoir: vacancies are filled and dislocations tried both ways, each trial kept only if the
  faces get closer to the lattice.
- `--scheme patches` is a variant without geodesic distances: random spread by area, the surface
  cut into patches, each patch with its ring unfolded flat (least-squares conformal map) and
  relaxed in the plane, keeping only its own molecules; then the same on pairs of patches (their
  common border) and on stars of patches (the points where three or more meet).

```bash
python3 prototypes/molecules/run.py --case cube --arms 4 --points 600 --sharp 40 --out OUT
python3 prototypes/molecules/run.py --mesh assets/ogre.obj --arms 6 --points 2500 --out OUT
python3 prototypes/molecules/run.py --case sphere --arms 4 --points 600 --scheme patches --heal 0 --out OUT
sh prototypes/molecules/batch.sh               # every case of the study, four at a time
python3 prototypes/molecules/flat_demo.py OUT.png
python3 prototypes/molecules/figures.py RUNS OUT
```

Cases with a known answer: `sphere` (quads: 8 points of valence 3 at best; triangles: 12 of
valence 5), `torus` (no irregular point needed), `cube` (quads: the 8 corners of valence 3 and
nothing else), `hairpin` (a tube folded back on itself, its two halves almost touching).

## Vertices, then edges, then faces: quads only (`vef.py`, `run_vef.py`)

The molecules laid out element by element on a layout of patches, in the order of the classical
meshers, and read back as a mesh of quads only, valid by construction:

1. Layout: the surface is cut into patches that are topological disks, grown on the faces from
   seeds, the sharp edges acting as walls (`--layout count`: about points / patch-atoms patches;
   `--layout adaptive`: one patch per region between sharp edges, split only while it is not a
   disk, holds more than patch-atoms atoms or cannot be unfolded flat without stretching).
2. Vertex pass: an atom on every point where three patches meet and on every sharp corner; two
   such points closer than 0.4 spacing collapse into one.
3. Edge pass: every border gets round(length / spacing) segments, measured on a smoothed copy of
   the border, then the counts are changed along paths of patches until every patch has an even
   number of atoms on its boundary. An even boundary is what lets a disk be filled with quads.
4. Face pass, a job per patch: unfold flat (LSCM), seed the area budget, relax with the boundary
   frozen, triangulate (constrained Delaunay), pair the triangles into quads (greedy matching on
   quad quality, augmenting paths), pair the leftover triangles along paths of faces (Blossom-Quad's
   splitting), clean the valences (edge rotations, diagonal collapses, doublets, and zero-cost
   rotations that let defects glide until they cancel), smooth. Four fillings are tried per patch,
   the one with valences closest to ideal is kept.
5. A last clean-up on the whole mesh, on the surface, across the borders, then a smoothing
   projected on the source, then every quad pulled towards its closest square (rotation and size
   free, in its own plane), topology frozen, projected on the source.

Four-sided patches. A region between sharp edges that is a disk with exactly four sharp corners
is kept as one patch, never split; the edge pass makes its opposite sides equal (both brought to
the count of their mean length) and steers the parity toggles away from its sides; its face job
then fills it as a plain n x m grid (transfinite interpolation in the unfolding) instead of
relaxing atoms. Any other patch whose unfolded boundary turns by more than 50 degrees at exactly
four atoms, with equal opposite sides, gets the same grid. The last clean-up never changes the
connectivity of those grids. On the cube this gives 8 vertices of valence 3 and all the others of
valence 4, at every density tried.

Every vertex is anchored on the source (a source vertex, a point of a source edge, or a triangle and
its barycentrics). `check_mesh` verifies: quads only, no duplicate or degenerate face, every vertex a
disk or half-disk, as many border loops and the same Euler characteristic as the source, distance
to the source.

```bash
python3 prototypes/molecules/run_vef.py --case cube --points 600 --sharp 40 --out OUT
python3 prototypes/molecules/run_vef.py --mesh assets/ogre.obj --points 2500 --layout adaptive --patch-atoms 250 --out OUT
DATA=<clone with the models> OUT=<folder> LAYOUT="--layout adaptive --patch-atoms 250" sh prototypes/molecules/batch_vef.sh
```
