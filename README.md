# openclare

Automatic quad retopology for Blender: a mesh of triangles in, a mesh of quads out, its edges
following the shape. Open source, written in Rust. The aim: an open alternative to the commercial
remeshers, better than QuadriFlow, the one built into Blender.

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

- **From Blender, with its updates.** In Blender 4.2 or later, online access allowed:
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

A panel named *openclare* appears in the Properties editor, on the tab of the modifiers, above the stack.
The Linux build runs wherever Blender does (glibc 2.28 or later). The Windows build has been
installed and run in a Blender for Windows. The macOS builds pass the tests of the C interface
there but have not yet been run in a Blender; they are signed ad hoc, not notarized.

Each release also has `openclare-capi-<version>-<platform>.tar.gz`: the engine as a C library,
with its header, for other programs ([crates/openclare-capi/README.md](crates/openclare-capi/README.md)).

### Using it

Select a mesh, set what follows, press *Remesh to Quads*. The result is a new object,
`<name>.quads`, at the same place as the original, which is left as it is. What is remeshed is
the object as it is seen, modifiers applied. The engine runs in the background and Blender stays
free: the panel shows a bar of its progress, with a button to stop it (Esc stops it too), and
the status bar each stage as it begins. It takes about eight seconds for the 200,000 triangles
of the ogre at 3000 quads.

Each setting and tool is stable or experimental: [docs/FEATURES.md](docs/FEATURES.md) says which,
and what an experimental one lacks.

The panel has three blocks, and the button under them: *Input*, what is read on the object (its
hard edges, the density painted on it, the curves drawn on it, the poles kept); *Remesh*, what
the engine does (symmetry, adaptive size, thin parts, curvature); *Output*, what comes out
(quads or triangles, how many, the materials and marks they carry, the shading).

| Setting | What it does |
|---|---|
| Output | *Quads* (the default), or *Triangles*: triangles close to equilateral, of one size or as the shape asks, for simulation, 3D printing and collision meshes. The same settings apply but those of quads alone (Follow Curvature, Fewer Irregular Vertices, Volume Fit); the result says how many triangles cut through another one, which a printer cannot make sense of. How they compare with Blender's *Decimate*: [docs/TRIANGLES.md](docs/TRIANGLES.md). *N-gons* (experimental): quads, and each flat part as a few faces of many sides, creased all round, which a Subdivision Surface subdivides as it does the quads; a flat part one face can stand for takes no quads at all, so a cube comes out as its 6 faces and the quads asked for a cylinder all go round it. The creases are always set on the result |
| For | With *Triangles*: *Simulation* (the default), the triangles of openclare, close to equilateral; or *Shape*, Blender's own *Decimate* in *Collapse* mode, which keeps closest to the shape at the same number of triangles and is the better one for printing and collision meshes: openclare uses it rather than make a worse one. Decimate reads the number, the symmetry and the painted density (kept denser); hard edges, curves and materials are not followed, and their settings are greyed |
| Ask For | *Number*: a number of quads, kept; the shape says where they are smaller. *Sizes*: the largest and the smallest quad; the shape says which where, and the number of quads is what that makes |
| Quads | With *Number*: the number of quads asked for, and beside it the same as a percentage of the faces of the object, the two tied. A part that is thin all along (a ring, a strap, a wire) is given the quads its thickness calls for out of that number |
| Largest, Smallest | With *Sizes*: the edge of the largest quads, in the units of the scene, and the smallest as a length and as a percentage of it, the two tied (12.5 % at first). Flat and thick parts get the largest; thin parts and tight bends get smaller ones, down to the smallest. Picking *Sizes* with *Largest* at 0 writes in it the edge of as many equal squares as *Quads*. The eyedropper beside *Largest* picks it on the object: press on a face, drag to size a square, release to keep it. The run says how many quads the shape called for |
| Density | A vertex group of the object, painted in Weight Paint: quads are smallest where the weight is 1, largest where it is 0 |
| Factor | How many times more quads a weight of 1 gets than a weight of 0, for the same area |
| Density from Shape | Writes the density the shape calls for (Adaptive Size or Quads per Turn, thin parts) as a vertex group, to paint on top in Weight Paint. The group becomes the *Density*, and *Adaptive Size* and *Quads per Turn* are switched off so that the shape does not count twice |
| Carry: Materials | Each quad gets the material of the surface it lies on, and the borders between materials are kept as lines of edges where that can be done |
| Carry: Sharp | On by default. The edges of the result along an edge marked sharp on the object, and along a curve marked *Sharp*, are marked sharp: the marks you made, and no other. A hard edge found by its angle is followed, not marked. No crease weight is given: the result is the low poly, not a cage to subdivide |
| Symmetry | *None*, *X*, *Y* or *Z*: the quads come out the same on both sides of the plane through the origin of the object across that axis, in the object's own axes, with a loop of edges on the plane. The object must be the same on both sides; one that is not is refused, and said why |
| Presets | The menu in the header of the *openclare* panel saves with *+* the settings of the shape (Hard Edges, Marked Sharp, Adaptive Size, Quads per Turn, Quads Around Thin Parts, Follow Curvature, Fewer Irregular Vertices, Volume Fit, Shading), and sets them back from a preset saved there; a saved preset can be removed. The add-on ships *Default*, which sets them all back to their defaults, and one for each kind of object: *Organic* (sculpts, characters), *Hard Surface* (mechanical parts), *Animation* (meshes meant to deform), *Scan* (noisy scans) and *Low Poly* (game assets); each differs from *Default* in a setting that is not experimental |
| Adaptive Size | With a number asked for, how much the size of the quads follows the curvature: at 0 % they are all the same size; towards 100 % they get smaller where the shape bends and larger where it is flat |
| Quads per Turn | With sizes asked for, the quads that go round a cylinder, whatever its radius: where the shape bends, the quads are as small as it takes for that many to go round, between the largest and the smallest. 0 does not look at how the shape bends |
| Quads Around Thin Parts | The fewest quads that go round a thin part, a finger or the tip of an ear, for it to keep its volume. 0 does not look at thickness |
| Hard Edges | On by default. Edges of the object sharper than the angle, and still sharp at the size of the quads asked for, are followed by the quads wherever they can, and kept crisp; the fine creases of a sculpt are not |
| Show Hard Edges (eye beside the angle) | Shows over the object in the 3D viewport what *Hard Edges* does: in solid cyan the edges the quads will follow, in faint orange those sharper than the angle that are left out, too small for the quads asked for. Found by the engine's own code at the size of the quads asked for, again a moment after a setting or the object changes; nothing is written into the mesh or the file. While a change is being computed the lines are dimmed and a ring turns beside the eye; once they are up to date, a tick, and below it how many edges are followed and left out |
| Marked Sharp | Off by default. The edges marked sharp on the object (*Mark Sharp*, or a *Smooth by Angle* modifier) are followed by the quads and kept as hard edges, whatever their angle and size |
| Follow Curvature | How strongly the edges are drawn along the directions in which the shape bends, against how smoothly they flow |
| Fewer Irregular Vertices | Irregular vertices closer than this many quads to one of the opposite kind are cancelled with it: fewer of them, for meshes meant to deform |
| Volume Fit | How far the vertices leave the surface at the very end, for the mesh to keep the volume of the shape |
| Shading | How the faces of the result are shaded. *By Angle* (the default): smooth, but sharp across the edges sharper than the angle of *Hard Edges*, so a sculpt stays smooth and a mechanical part keeps its edges crisp. *Smooth*: every face smooth. *Flat*: every face flat |

An object scaled differently along its axes is remeshed as it is seen: its quads come out
square in the scene.

Some features are experimental: they run, but are not tested enough yet, or have a known issue.
They carry the icon of a flask, *Experimental* starts their tooltip, and an option of the
add-on's preferences, *Experimental Features* (on by default), hides them all: their settings,
the *Poles* block, the *Reflection Check* panel, and the tool *Poles*. Hidden,
a remesh gives their settings the default values, asks for a number of quads, makes triangles
with Blender's *Decimate*, and follows no pole placed by hand.

### Mesh Overlays: curves drawn on the model

Curves drawn on the model give the result a line of edges along each: a curve round an eye, a
limb, a muscle. Each curve also says what to mark the edges along it with: *Sharp*, a *Seam*. With no mark, it is a
line of edges and nothing more. The curves are kept in the mesh, as Bezier curves laid on its
surface, in a **Mesh Overlay**. A mesh may have several, listed on its Object Data tab: the tools
draw in the active one, and the *Mesh Overlay* setting of the openclare panel names the one the
remesh follows ([docs/MESH_OVERLAY.md](docs/MESH_OVERLAY.md));
[docs/CURVE_EDITING.md](docs/CURVE_EDITING.md) says each tool.

- **Draw on Mesh**, one tool in the toolbar of the 3D viewport (T) in Object Mode. Its first mode,
  *Select*, lit when the tool is taken, edits the curves with the keys of Blender's curves: click
  and Shift+click to choose points, a lasso, A; G, R, S on the surface; E and Ctrl+click extrude;
  X cuts a curve at the points chosen, Ctrl+X dissolves them; V sets the handles. A drag selects
  what it moves, as Blender's tweak. 1, 2 and 3 choose what a click or a lasso takes: points,
  whole curves or pins, as Vertex, Edge and Face in Edit Mode. *Curve* > *Mark* in the header, or
  Ctrl E, marks the curves chosen *Sharp* or *Seam*. *Shortcuts* lists every key.
- The other modes, in a column beside the toolbar, are for a pen, grouped by what they act on:
  the curves (*Draw Curve*, *Edit Curve*, *Ring Curve*, *Slide Curve*, *Simplify Curve*, *Delete Curve*),
  the points (*Add Point*, *Extrude Point*, *Delete Point*), the pins (*Pin*, *Split*).
- **Draw Curve** draws on the active mesh, selected: hold the left button and draw. Going back along the stroke undoes it; letting
  go at its start closes it; pressing near an end of a curve takes it up again. Esc or the right
  button drops the stroke under way. The header of the tool sets the marks of the curves to come,
  the rope that steadies the hand, and a snap that keeps the stroke to a ridge or a valley near
  it, within a radius that F sets. S opens the menu of the snaps; V and R switch Valley and Ridge
  on and off, in the middle of a stroke too.
- **Ring Curve** draws a straight line across a limb: the curve goes round it, the hidden side
  too, shown while the line is drawn.
- **Pins** hold curves together where they meet: P then a lasso, the *Pin* mode, or a stroke that
  ends on a curve; F joins two ends ([docs/PINS.md](docs/PINS.md)).
- The curves are anchored on the faces of the mesh: they follow a sculpt and an edit, and faces
  deleted cut the curves that ran over them. The eye of an overlay in the list hides its curves,
  their points and their pins; *Mirror* X, Y or Z mirrors all its curves.
- The *Curves* panel, under *Mesh Overlays*, lists the curves of the active overlay as the outliner
  lists collections: a checkbox takes one out of the remesh, an eye hides it. The *Curve* panel
  below sets the curve chosen: its marks, *Locked*, and *Mirror* X, Y, Z. Curve objects drawn by an
  older openclare are told there, and *Convert Old Curves* makes them curves of the overlay.

With the result selected, the same panel says what it was remeshed from and how the run went:
how many quads, and, as a warning, what did not go as asked (far fewer quads than asked for, a
part that could not be meshed, hard edges let go, halves of a symmetric result that meet across
their quads).
The arrow beside the name of the original selects it; *Remesh Again* remeshes the original with
the settings it has now, in place of the result, which keeps its name and place.

### Reflection check

For a cage that will be subdivided, a car body say, the *Reflection Check* panel (experimental) lists in
Edit Mode, under a Catmull-Clark *Subdivision Surface*, what will make a reflection pinch or wobble,
the worst first, and draws the N worst in the viewport: n-gons off their plane, triangles and n-gons on a
curved zone whose border is not creased, poles on a curved zone, corner quads that fold or are thin. Each
fault is ranked by an angle, and an icon says whether moving vertices mends it or the topology must
change; a click on a row selects the face or the vertex and frames the view on it. The angles are measured
on the cage, not on the subdivided surface: they rank the faults, they are not the wobble itself. The
creases count unless the modifier's *Use Creases* is off. `openclare measure` gives the same score.

*Repair in Place*, in the same panel, cleans a hand-made cage up without changing its topology: it
flattens the n-gons off their plane, straightens the corner quads that fold or are thin, and proposes
creases on edges that are already sharp edges of the shape (set only with *Apply the Proposed Creases*).
Each repair is kept only if the score of the check gets better, and no vertex moves further than *Bound*,
a share of its shortest edge. It works on the selected faces, or on the whole cage when none is selected,
in one undo step, and the panel then shows the score before and after per kind, and what is left and why:
an n-gon or a pole on a curved zone needs a change of topology, and is listed, not flattened. "Repaired"
means by the check, whose angles are measured on the cage. `openclare repair` does the same on a file.

## Further

- [USAGE.md](USAGE.md): the command line, sizes and their analysis, the library, the C interface
  for other hosts, and watching the chain at work.
- [CONTRIBUTING.md](CONTRIBUTING.md): building, testing, the bench, the layout of the code.
- [ALGORITHM.md](ALGORITHM.md): how it works, stage by stage, and what each milestone delivered.
- [docs/FEATURES.md](docs/FEATURES.md): every feature, stable or experimental.
- [ROADMAP.md](ROADMAP.md): what is left to do, feature by feature. Tickets are the
  [issues](https://github.com/marcgardent/openclare/issues).
- [CREDITS.md](CREDITS.md): the authors, sources and licences of the 3D models and tools used.

## Licence

The code: GPL-3.0-or-later, see [LICENSE](LICENSE), except the crate
[`crates/blendfile`](crates/blendfile), the Blender file reader, published on its own under MIT OR
Apache-2.0. The 3D models by the author of the project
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
