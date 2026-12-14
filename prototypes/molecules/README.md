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
