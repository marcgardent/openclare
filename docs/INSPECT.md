# Openclare Inspect

What the 3D viewport shows of a retopo project, and when.

## The rule

A tool shows what it edits while it is the active tool: Draw on Mesh draws every curve and the cut of
their mirror on the object it draws on, the Poles tool draws the poles on the result. Outside its
tool, each is drawn only while its checkbox in the panel *Openclare Inspect* is ticked. Once the
model shown is applied as the mesh of the object, the project has ended: the curves, the poles and
the cut are drawn by their tools alone, ticked or not.

## The panel

In the sidebar of the 3D viewport (N), tab *openclare*. The checkboxes belong to the scene and are
kept in the file; all are off at first, but Hard Edges, which belongs to the window manager and is
not saved. They come in two sections: the inputs of the remesh, what it reads on the object, and its
outputs, what it made.

| Section | Checkbox | Draws, outside the tools |
|---|---|---|
| Inputs | Curves | the curves, on the object and its results |
| Inputs | Strict, Loose | among those, the curves whose *Follow* is Strict, the quads keeping to them, or Loose, the quads following them where they can; their marks show in their colour |
| Inputs | Let Go | the curves the last remesh let go of, on a red band, whatever Strict and Loose say, and how many: the Strict ones it could not hold when it made nothing, or the Loose ones it made no edge along; on by default |
| Inputs | Symmetry | the cut of the mirror of the curves on the object |
| Inputs | Hard Edges | the hard edges sharper than its *Angle*, shown under it while ticked, that the quads asked for would follow (solid), and those left out as too small for them (faint), and how many: what *Convert to Mesh Overlay* would make curves of |
| Inputs | Marked Sharp | the edges of the mesh of the object marked sharp, in the colour of a curve marked Sharp |
| Inputs | Marked Seams | the edges marked as seams, in the colour of a curve marked Seam |
| Outputs | Poles | the poles of the last result, on it; not while a tool of the curves is active, where they would be taken for its points |
| Outputs | Helices | the edges of the mesh the active object shows that are on helices, in red, and how many |
| Outputs | Patches | the T-mesh of the last remesh, on the object: its rectangles, the patches the quads are laid in, each in a soft colour, with their borders and the cuts of the layout, as the run showed them; kept in the file, on the object, so that a file opened again shows them: some 35 KB for a Suzanne of 800 quads, its lines thinned to a thousandth of its size |

The marked edges are drawn in the colour of the curves *Convert to Mesh Overlay* makes of them.

## Convert to Mesh Overlay

The edges of the object reach the remesh only as curves the artist owns: seen, edited, dropped.
The settings *Hard Edges*, *Marked Sharp* and *Marked Seams*, which had the remesh read them
unseen, are gone; a file of before that had one on is told, in the block Input, that it is no
longer read. The button *Convert to Mesh Overlay*, in the panel *Mesh Overlays* of the Data tab,
under the list of overlays, opens a popup:

- **Source**, one of three: Hard Edges, the edges sharper than the *Angle* given in the popup that
  the quads asked for now would follow, found on the object with its modifiers; Marked Sharp;
  Marked Seams. The edges are joined into runs, one curve each, cut where they branch,
  with control points to edit it by: one at each end and at each corner, as many more as hold it.
- **Destination**: New Overlay, named after the source unless another name is typed; or a Mesh
  Overlay of the mesh, the curves added after its own (Append) or in their place (Replace).

Marked Sharp gives curves marked Sharp, Marked Seams curves marked Seam, Hard Edges plain curves:
the result carries only the Sharp marks the artist set. The curves are all *Strict*: the quads keep to
each, or the remesh says which one it could not follow, and the artist edits it or sets it *Loose*. With a mirror, only the curves that reach
the side drawn on are kept: the mirror gives the others. The overlay written into is followed by
the remesh at once.

*Enable Remesh Project* converts the same way the edges its answers follow, hard or marked sharp,
each into an overlay of its own. *Start Default* converts none: that is the artist's to do, and the
hard edges of a sculpt are thousands of details, sought for minutes. The questions seek them on a thread
of their own, the panel saying *Finding the hard edges…* meanwhile.

The remesh follows several overlays, a checkbox each in the block Input: unticked, an overlay is
kept and no longer read; deleted, its curves are gone. Hard edges converted are those of the size of
the quads at that moment: a later change of size does not convert them again.

## Forms

The hard edges of a sculpt are its forms and its grain at once: the steps of a voxel remesh, the
pores, the scratches are edges sharper than the angle too. *Detail Size*, in the block Input, is the
size under which a detail is grain: set, the hard edges are sought on the **Forms** of the object,
its shape with the details smaller than that smoothed out, and what is found there is laid back on
the object. 0, the default, leaves the object as it is.

A face whose shortest edge is as long as the Detail Size or longer cannot carry a smaller detail: it
stays as it is, measured on the faces of the object, quads and n-gons, not on their triangles. A cube
of six faces is its own forms; a sculpt, all of small faces, is smoothed all over within its grain,
and a mesh dense everywhere with no grain is its own forms too, as said below. The engine makes the forms of the rest
(`openclare::forms`), held at its rim by the large faces: decimated, then remeshed evenly on itself
to edges of a third of the Detail Size, as the work mesh of a remesh is made, then smoothed by a
guided filter of its normals, as mesh denoising does. Each face takes as its guide the mean normal of
the evenest patch of half the Detail Size around it, its normal becomes the mean of those within the
Detail Size whose guide turns little from its own, and the vertices are moved to fit the normals. The
steps and the grain average out in every patch; an edge larger than the patches keeps an even patch
on each side, and stays sharp. Heat, tried first, rounded every edge, those of a cube included.

Where an edge of the object does not run along the triangles of the forms, the filter leaves a band
one triangle wide turned halfway: two folds of half the angle side by side, each found as a hard
edge, and edges cut into pieces. So the creases are then read, each as the line where the planes of
its two sides meet, three at a corner; they are cut into the forms as lines of edges, as a curve is
into the work mesh, and the forms are remeshed once more on their shape with the bands folded sharp,
the lines held on the creases. On a grainy cube, the short pieces of curve went from 35 to 42 down to
2 to 9.

Last, the forms are brought back into an envelope round the object, as thick as its grain
(`preprocess::envelope`). Round each point, the faces within half the Detail Size are split by their
normals into one, two or three sides, a hard edge apart, as at a face, an edge or a corner; each side
is fitted by a quadric, and the thickness is how far the highest corner lies above its fit and the
lowest below, no more than half the Detail Size. A form larger than the detail, flat or curved, a hard
edge, a corner, fits its quadrics: its thickness is nought, and the forms keep to it. An object with
no grain anywhere is its own forms, its own triangles: a clean cube or sphere, where the filter alone
cut the corners of the cube by 0.029 at a Detail Size of 0.2. Over the twelve models of the bench, at
0.5 and 1 % of the diagonal, the farthest a vertex of the forms strays from the object went down every
time, to between 0.4 and 0.98 of what it was, to nought on the model part at 0.5 %; the forms of a grainy cube or sphere were inside already. The
forms are brought back once they are made: brought back after each pass of the filter, the vertices
round a corner came together onto it and their triangles turned over.

Each vertex of the forms keeps the point of the object nearest to it, where the edges found are drawn
and made curves. The forms are held as a model of the object, as the draft and the refined mesh are:
the menu *Show* of its modifier offers them between Source and Draft.

Setting the Detail Size makes nothing. The button *Make Forms* under it, or *Forms*, before *Draft*
under the settings, makes the forms, on a thread of their own, Blender free meanwhile, and shows them once made. While they are
made it becomes *Stop Forms*, which interrupts the engine: the forms made before, if any, stay.
Another Detail Size set meanwhile stops them too, and starts none. Under the Detail Size, the block
Input counts the time while they are made, then says how long they took, with *Show Forms* and *Show
Source* beside; it says when there are none yet, or when those held are out of date, made of another
shape, scale or Detail Size: those can still be shown, and nothing reads them. The smaller the Detail
Size, the longer: half the size is up to four times the triangles. The eyedropper beside the Detail
Size picks it on the object, as the Quad Picker picks the Largest: a disc dragged on a face, as wide
as the details to smooth out.

Convert to Mesh Overlay, the questions of *Enable Remesh Project* and the Hard Edges of Openclare
Inspect read the forms when the Detail Size is set. The first two make them when none are held. The
Hard Edges of Openclare Inspect never do: they say to make the Forms, and show once these are made.
The density painted on the object is not read there.

The remesh is decided on the forms too (`RemeshConfig::remesh_on_forms`): the chain runs on them, so
the sizes from the shape and the directions of the rows are read there, not on the grain. No edge of
the forms is read by its angle: the hard edges reach the remesh only as the curves drawn on the
object, those found on the forms once converted. What was painted or drawn on the object is carried
over: the density at the point of the object nearest to each vertex of the forms, the material of
the triangle of the object nearest to each of their triangles; the curves and the poles are points,
laid on the forms as on any surface. The quads made are then laid on the object, each vertex at the
nearest point of it whose face looks the same way, so that a vertex is not pulled through a thin
wall; a bake of normals or of displacement reads the sculpt, not its forms. Remesh makes the forms
when none are held, and holds them; stopped meanwhile, by its button or Esc, it stops them. On a ball of blocks, the quads decided on the forms have 8 poles,
those decided on the blocks 12. The command line takes the same as `--detail-size`, a length or a
share of the diagonal of the box round the model, as `0.5%`.

### Sculpting the Forms

The artist finishes by hand what the filter left: a patch of grain kept, an edge rounded, a bump the
remesh should not follow. Under *Show Forms*, **Edit Forms** copies the forms into an object of
their own, *Forms of* and the name of the object, where the object is; it hides the object and
enters Sculpt Mode on the copy. Every tool of Blender works there, Dyntopo and Voxel Remesh included,
and its undo. **Done**, in the panel of the copy or the header of the viewport, or another object
made active, stores the copy as the forms of the object: cut into triangles, each vertex given the
point of the object nearest to it again, the copy removed and the object shown again with its forms.
**Cancel**, or the copy deleted, stores nothing. The mesh of the object is never touched
(`remesh/forms_sculpt.py`).

Sculpted forms belong to the artist: they are never made again by themselves. A sculpt of the
object leaves them as they are, the panel saying *Forms sculpted; the source changed since*, and the
points where they land on the object are sought again when they are next read. Another Detail Size,
or none, leaves them too. **Make Forms Again** smooths the object anew at the Detail Size of now,
after asking, since the sculpt is lost. The button Forms of the row Source, Forms, Draft, Refined
takes the icon of Sculpt Mode while the forms are sculpted. Everything that reads the forms reads the
sculpted ones; the quads are still laid on the object.

## Curves let go

A remesh that cannot hold its Strict curves makes nothing and names them. The names stay on the
curves (the ID property `openclare_let_go`) until the next remesh, and the block Input of the
openclare panel says so in a box: *Too many constraints for this quad size*, then *Make the quads
smaller*, or *Ask for more quads* when a number is asked for, *or simplify the curves let go*, with
their names, and that *Openclare Inspect > Let Go* shows them. A remesh that makes a mesh marks
instead the Loose curves it made no edge along, and the box says how many.

## Helices

A helix is an edge loop that comes back beside itself, the same way round, along a whole turn,
however many quads apart: the loops the measure *Helix loop edges* counts
([GLOSSARY.md](GLOSSARY.md)). The engine finds them on any mesh of quads
(`openclare::metrics::helix_edges`, `openclare_helix_edges` in the C interface), once per shape: on
the model of the remesh the object shows, or on its own mesh, an applied result included. A mesh of
triangles has none and is not handed over.

## Code

- `blender/openclare/base/inspect.py`: the checkboxes, and the active tool.
- `blender/openclare/bridge/inspect.py`: the panel, Inputs and Outputs; the curves sorted by their marks
  (`curve_inspected`) and the end of the project (`ended`), given to the curves by their hooks.
- `blender/openclare/mesh_overlay/overlay.py`: `parts_drawn`, the curves and the cut.
- `blender/openclare/remesh/preview.py`: the hard edges; `blender/openclare/remesh/marked_drawn.py`: the
  marked edges.
- `blender/openclare/remesh/forms.py`: the forms, made, held and read;
  `crates/openclare/src/on_forms.rs`: the remesh decided on them and laid on the source.
- `blender/openclare/remesh/convert.py`: the edges a source gives, joined into runs;
  `blender/openclare/mesh_overlay/convert.py`: the popup, and the curves written into the overlay,
  from the sources `blender/openclare/bridge/__init__.py` gives it by the hook `convert_sources`.
- `blender/openclare/remesh/poles.py`: `drawn`.
- `blender/openclare/remesh/helices.py`, `blender/openclare/remesh/tmesh.py` (the T-mesh kept by `watching.stop`).
- Tests: `blender/test_inspect.py`, `blender/test_convert_overlay.py`.
