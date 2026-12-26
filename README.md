# openclare

Automatic quad retopology for Blender: a mesh of triangles in, a mesh of quads out, its edges
following the shape. Open source, written in Rust. The aim: an open alternative to the commercial
remeshers, better than QuadriFlow, the one built into Blender.

> **openclare 1.0 is in beta.** Your data is stable: a file saved with any 1.x version will stay
> readable in every later 1.x version. The software itself is still settling, so bug hunting season
> is open! [Report a bug](https://github.com/marcgardent/openclare/issues)

**Try it** in the browser, with nothing to install: [openclare LITE](https://openclare.ludopant.com/try.html)
remeshes a `.blend`, an OBJ or an STL on your machine ([in French](https://openclare.ludopant.com/fr/try.html)).

## Three remeshers side by side

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dashboard/gallery-dark.webp">
  <img alt="openclare, QuadriFlow and AutoRemesher on the ogre, the pig, a mechanical part and a generated building, each with its number of quads and its mark out of 100" src="docs/images/dashboard/gallery-light.webp">
</picture>

Each row at the same number of quads, asked of every remesher. The mark weighs
validity, alignment on the shape, the shape of the quads, the distance to the model, the
irregular vertices and the speed.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dashboard/marks-dark.svg">
  <img alt="Average mark out of 100 of the three remeshers over the organic models, the mechanical parts and the assembled and generated models, at 1,000, 3,000 and 8,000 quads asked for" src="docs/images/dashboard/marks-light.svg">
</picture>

Every model, every remesher, in pictures: [docs/models](docs/models/README.md). The marks in
full: [SCORES.md](bench/results/SCORES.md).

## The Blender add-on

This is the Community edition of the add-on.

### Installing

One archive holds everything: the add-on and its engine, compiled. There is nothing else to
install, no Python package, no program beside it, and nothing is downloaded when it runs.

- **From Blender, with its updates.** In a [supported Blender](CONTRIBUTING.md#supported-blender-versions), online access allowed:
  *Edit > Preferences > Get Extensions*, *Repositories*, *+*, *Add Remote Repository*, and paste
  `https://openclare.ludopant.com/extensions/index.json`. Then install *openclare* from *Get Extensions*: Blender takes the archive of its own
  system, and offers each new release. The [page of the repository](https://openclare.ludopant.com/extensions/) says which version
  it holds.
- **Or from an archive.** Take the archive of your system from the
  [releases](https://github.com/marcgardent/openclare/releases) (`openclare-<version>-<platform>.zip`,
  the platform being `linux-x64`, `windows-x64`, `macos-arm64` or `macos-x64`), or build it
  ([CONTRIBUTING.md](CONTRIBUTING.md)). Then *Edit > Preferences > Get Extensions*, the arrow at
  the top right, *Install from Disk*, and pick the archive. Blender does not update an add-on
  installed this way. To move to the repository, remove it first, or Blender keeps both copies.

This README describes the add-on of the main branch, whose version is in
`blender/openclare/blender_manifest.toml`: the latest release can be older.

On the tab of the modifiers, in the Properties editor, *openclare*, at the bottom of *Add Modifier*, opens its panel above the stack and asks five questions (*Skip* answers none).
The Linux build runs wherever Blender does (glibc 2.28 or later). The Windows build has been
installed and run in a Blender for Windows. The macOS builds pass the tests of the C interface
there but have not yet been run in a Blender; they are signed ad hoc, not notarized.

Each release also has `openclare-capi-<version>-<platform>.tar.gz`: the engine as a C library,
with its header, for other programs ([crates/openclare-capi/README.md](crates/openclare-capi/README.md)).

### Using it

Select a mesh, set what follows, press *Remesh to Quads*. The mesh of the object is left as it
is: the modifier *openclare Show*, last in its stack, shows the result, and *Source*, *Draft* and
*Refined*, in the panel, switch between the object and the results it holds. Applying the modifier
makes the one shown the mesh of the object. What is remeshed is the object as it is seen, its
other modifiers applied. The engine runs in the background and Blender stays
free: the panel shows a bar of its progress, with a button to stop it (Esc stops it too), and
the status bar each stage as it begins. It takes about eight seconds for the 200,000 triangles
of the ogre at 3000 quads.

Each setting and tool is stable or experimental: [docs/FEATURES.md](docs/FEATURES.md) says which,
and what an experimental one lacks.

*Setup Wizard* asks five questions and sets the object up: it picks a preset, the size of the quads
and the symmetry, and adds the panels *Forms* and *Computed Mesh Overlay* when the answers need
them. It computes nothing: the first remesh does. *Skip* on the first step asks nothing and adds neither.

The panel *Density* says which faces are made, how many or how large, and where they are smaller
([docs/DENSITY.md](docs/DENSITY.md)). Under it, the panel *openclare* has two blocks, and the
button under them: *Input*, the curves the remesh follows; *Remesh*, what the engine does
(symmetry, curvature, poles, volume). Last, the panel *Shading* says how the faces of the result
are shaded ([docs/SHADING.md](docs/SHADING.md)).

| Setting | What it does |
|---|---|
| Type | The menu in the header of *Density*: which faces are made, asked for by their number (*Polycount*) or by the size of their edges (*Size*). *Quads*; *Triangles* close to equilateral, for simulation; *Decimate*, Blender's own in *Collapse* mode, which keeps closest to the shape at the same number of triangles, for printing and collision meshes; *N-gons* (experimental): quads, and each flat part as a few faces of many sides, creased all round, which a Subdivision Surface subdivides as it does the quads, so a cube comes out as its 6 faces; *SubD Cage* (experimental): a low cage for a Subdivision Surface. *Follow Curvature*, *Fewer Irregular Vertices* and *Volume Fit* are for quads alone. *Decimate* reads the number, the symmetry and the density painted, and follows no hard edge, curve or material. How the two kinds of triangles compare: [docs/TRIANGLES.md](docs/TRIANGLES.md) |
| Quads, Triangles | By number: the number of faces asked for, and beside it the same as a percentage of the faces of the object, the two tied. A part that is thin all along (a ring, a strap, a wire) is given the quads its thickness calls for out of that number |
| Largest, Smallest | By size, with *Adaptive* on: the edge of the largest faces, in the units of the scene, and the smallest as a length and as a percentage of it, the two tied (12.5 % at first). Flat and thick parts get the largest; thin parts and tight bends get smaller ones, down to the smallest. With *Adaptive* off there is one *Size*. The eyedropper beside *Largest* picks it on the object: press on a face, drag to size a square, release to keep it. The run says how many quads the shape called for |
| Flat Parts Angle | With *N-gons*: an edge sharper than it bounds a flat part, and is never inside one face |
| Adaptive | On: faces smaller where the shape calls for them (*Auto*), or where a vertex group is painted (*Manual*). Off: one size everywhere |
| Show Density | Shows on the object the size aimed at, in the colours of Weight Paint: blue where the faces are largest, red where they are smallest |
| Make Editable | Writes the density of *Auto* into a new vertex group, *Density*, and goes to *Manual*, to paint on top with *Weight Paint*. The arrow beside it picks a vertex group the object has already. *Back to Auto* goes back to the shape, and leaves the group on the object |
| Vertex Group | In *Manual*: the group painted in Weight Paint. Faces are smallest where the weight is 1, largest where it is 0 |
| Factor | In *Manual*, by number: how many times more faces a weight of 1 gets than a weight of 0, for the same area |
| Symmetry | *None*, *X*, *Y* or *Z*: the quads come out the same on both sides of the plane through the origin of the object across that axis, in the object's own axes, with a loop of edges on the plane. The object must be the same on both sides; one that is not is refused, and said why |
| Presets | The menu in the header of the *openclare* panel saves with *+* the settings of the shape (Adaptive, Adaptive Size, Quads per Turn, Quads Around Thin Parts, Flat Parts Angle, Follow Curvature, Fewer Irregular Vertices, Volume Fit, Shading and its Angle), and sets them back from a preset saved there; a saved preset can be removed. The add-on ships *Default*, which sets them all back to their defaults, and one for each kind of object: *Organic* (sculpts, characters), *Hard Surface* (mechanical parts), *Animation* (meshes meant to deform), *Scan* (noisy scans) and *Low Poly* (game assets); each differs from *Default* in a setting that is not experimental |
| Adaptive Size | In *Auto*, by number: how much the size of the faces follows the curvature: at 0 % the bends of the shape do not count; towards 100 % the faces get smaller where the shape bends and larger where it is flat |
| Quads per Turn | In *Auto*, by size: the quads that go round a cylinder, whatever its radius: where the shape bends, the quads are as small as it takes for that many to go round, between the largest and the smallest. 0 does not look at how the shape bends |
| Quads Around Thin Parts | The fewest quads that go round a thin part, a finger, for it to keep its volume. 0 does not look at thickness |
| Curves | The *Mesh Overlays* of the mesh, in a list, the active one highlighted: a checkbox, the name and the number of curves. The remesh follows the curves of every overlay ticked, several at once; an overlay unticked is kept and can be ticked again. The edges of the object, hard, marked sharp or marked as seams, or between two materials, are read only once made curves by *Computed Mesh Overlay* (*Add Modifier*), the first row of the list |
| Follow Curvature | How strongly the edges are drawn along the directions in which the shape bends, against how smoothly they flow |
| Fewer Irregular Vertices | Irregular vertices closer than this many quads to one of the opposite kind are cancelled with it: fewer of them, for meshes meant to deform |
| Volume Fit | How far the vertices leave the surface at the very end, for the mesh to keep the volume of the shape |
| Shading | The menu in the header of *Shading*: how the faces of the draft and of the refined mesh are shaded, seen at once, with no other remesh. *By Angle* (the default): smooth, but sharp across the edges sharper than its *Angle*, so a sculpt stays smooth and a mechanical part keeps its edges crisp. *Smooth*: every face smooth. *Flat*: every face flat. Applying the modifier writes the shading into the mesh: with *By Angle*, the edges sharper than *Angle* are then marked sharp |

Each face of the result takes the material of the surface it lies on. The edges along a curve
marked *Sharp* are marked sharp, those along one marked *Seam* are seams, and no other: a mark, or a
border between two materials, is followed once *Computed Mesh Overlay* has made a curve of it. No
crease weight is given.

An object scaled differently along its axes is remeshed as it is seen: its quads come out
square in the scene.

Some features are experimental: they run, but are not tested enough yet, or have a known issue.
They carry the icon of a flask, *Experimental* starts their tooltip, and an option of the
add-on's preferences, *Experimental Features* (on by default), hides them all: their settings,
the *Poles* block and the tool *Poles*. Hidden,
a remesh gives their settings the default values, makes quads in place of *N-gons* and of a
*SubD Cage*, and follows no pole placed by hand.

### Mesh Overlays: curves drawn on the model

Curves drawn on the model give the result a line of edges along each: a curve round an eye, a
limb, a muscle. Each curve also says what to mark the edges along it with: *Sharp*, a *Seam*. With no mark, it is a
line of edges and nothing more. The curves are kept in the mesh, as Bezier curves laid on its
surface, in a **Mesh Overlay**. A mesh may have several, listed on its Object Data tab: the tools
draw in the active one, and the *Mesh Overlay* setting of the openclare panel names the one the
remesh follows ([docs/MESH_OVERLAY.md](docs/MESH_OVERLAY.md));
[docs/CURVE_EDITING.md](docs/CURVE_EDITING.md) says what the remesh makes of them.

- **Draw on Mesh**, one tool in the toolbar of the 3D viewport (T) in Object Mode. Its first mode,
  *Select*, lit when the tool is taken, edits the curves with the keys of Blender's curves: click
  and Shift+click to choose points, a lasso, A; G, R, S on the surface; E and Ctrl+click extrude;
  X cuts a curve at the points chosen, Ctrl+X dissolves them; V sets the handles. A drag selects
  what it moves, as Blender's tweak. 1, 2 and 3 choose what a click or a lasso takes: points,
  whole curves or pins, as Vertex, Edge and Face in Edit Mode. *Curve* > *Mark* in the header, or
  Ctrl E, marks the curves chosen *Sharp* or *Seam*. *Shortcuts* lists every key.
- The other modes, in a column beside the toolbar, are for a pen, grouped by what they act on:
  the curves (*Draw Curve*, *Edit Curve*, *Ring Curve*, *Slide Curve*, *Pull to Hard Edges*, *Simplify Curve*, *Delete Curve*),
  the points (*Add Point*, *Extrude Point*, *Delete Point*), the pins (*Pin*, *Split*).
- **Draw Curve** draws on the active mesh, selected: hold the left button and draw. Going back along the stroke undoes it; letting
  go at its start closes it; pressing near an end of a curve takes it up again. Esc or the right
  button drops the stroke under way. The header of the tool sets the marks of the curves to come,
  the rope that steadies the hand, and *Snap to Hard Edges*, which keeps the stroke to the hard
  edges near it, within a radius, and turns at their corners; experimental Alpha, it heaps points and
  slows Blender down yet.
- **Pull to Hard Edges** is a brush: dragged over curves already drawn, it pulls them onto the
  hard edges, a little at each pass.
- **Ring Curve** draws a straight line across a limb: the curve goes round it, the hidden side
  too, shown while the line is drawn.
- **Pins** hold curves together where they meet: P then a lasso, the *Pin* mode, or a stroke that
  ends on a curve; F joins two ends ([docs/MESH_OVERLAY.md](docs/MESH_OVERLAY.md)).
- The curves are anchored on the faces of the mesh: they follow a sculpt and an edit, and faces
  deleted cut the curves that ran over them. The eye of an overlay in the list hides its curves,
  their points and their pins; *Mirror* X, Y or Z mirrors all its curves.
- The *Curves* panel, under *Mesh Overlays*, lists the curves of the active overlay as the outliner
  lists collections: a checkbox takes one out of the remesh, an eye hides it. The *Curve* panel
  below sets the curve chosen: its marks, *Follow* (*Strict*: the quads keep to it, or nothing is made and it is named; *Loose*: they follow it where they can), and *Mirror* X, Y, Z.

openclare 1.x does not read what 0.x kept in a `.blend` (settings, overlays, poles, models). Such a
file is said to hold it as it is opened and in the panels of the objects concerned, and nothing of it
is changed: to go on with that work, use the version of openclare that made it.

Under the settings, the panel says how the last run went: how many quads, and, as a warning, what
did not go as asked (far fewer quads than asked for, a part that could not be meshed, hard edges
let go, halves of a symmetric result that meet across their quads).
A *SubD Cage* is shown subdivided twice. Applying the modifier gives the cage itself, with a
*Subdivision Surface* modifier of Blender at the same two levels.

## Further

- [USAGE.md](USAGE.md): the command line, sizes and their analysis, the library, the C interface
  for other hosts, and watching the chain at work.
- [CONTRIBUTING.md](CONTRIBUTING.md): building, testing, the bench, the layout of the code.
- [ALGORITHM.md](ALGORITHM.md): what it does, stage by stage.
- [docs/FEATURES.md](docs/FEATURES.md): every feature, stable or experimental.
- [ROADMAP.md](ROADMAP.md): what is left to do, feature by feature. Tickets are the
  [issues](https://github.com/marcgardent/openclare/issues).
- [CREDITS.md](CREDITS.md): the authors, sources and licences of the 3D models and tools used.

## Licence

The code: GPL-3.0-or-later, see [LICENSE](LICENSE), except the Blender
file reader, [blendfile](https://github.com/marcgardent/blendfile), a repository of its own under MIT OR Apache-2.0. The 3D models by the author of the project
(the ogre, the car): CC BY-SA 4.0. Those by others each keep their licence, all listed in
[CREDITS.md](CREDITS.md).

<p align="center">
  <a href="https://ludopant.com/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="site/assets/brand/ludopant-white.svg">
      <img src="site/assets/brand/ludopant.svg" alt="Ludopant Creative Studio" width="120">
    </picture>
  </a>
  <br>
  A product of <a href="https://ludopant.com/">Ludopant Creative Studio</a>.
</p>
