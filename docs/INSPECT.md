# Openclare Inspect and Forms: requirements

*[Version française](INSPECT.fr.md)*

## What the view shows

- **INS-01** A tool always shows what it edits: *Draw on Mesh* the curves and the cut of their mirror, *Poles* the poles on the result.
- **INS-02** Outside its tool, each of these is drawn only while its checkbox of INS-05 is ticked.
- **INS-03** The poles are not drawn while a tool of the curves is active, whatever their checkbox says.
- **INS-04** Once the model shown is applied as the mesh of the object, the curves and the cut are drawn by their tools alone, and the poles no longer.

## The panel

- **INS-05** The panel *Openclare Inspect*, in the sidebar of the 3D viewport, tab *openclare*, holds the checkboxes of this table.

| Section | Checkbox | Draws |
|---|---|---|
| Inputs | Curves | the curves, on the object and its results |
| Inputs | Strict, Loose | among the curves, those of that *Follow* |
| Inputs | Let Go | the curves of INS-37 and INS-39 on a red band, whatever Strict and Loose say, and their number |
| Inputs | Symmetry | the cut of the mirror of the curves |
| Inputs | Hard Edges | the edges sharper than the *Angle* set under it, solid when quads of the size asked for can follow them, faint when they are too small for them, and their number |
| Inputs | Marked Sharp, Marked Seams | the edges of the object's own mesh with that mark, in the colour of a curve with that mark |
| Outputs | Poles | the poles of the last result, on it |
| Outputs | Helices | the edges of INS-40, in red, and their number |
| Outputs | Patches | the rectangles of the T-mesh of the last remesh, each in a soft colour, with their borders and the cuts of the layout |

- **INS-06** The checkboxes belong to the scene and are saved, but *Hard Edges*, which belongs to the session.
- **INS-07** All are off at first, but *Strict*, *Loose* and *Let Go*, which show only while *Curves* is ticked.
- **INS-08** The T-mesh is saved on the object, its lines thinned to a thousandth of the size of the model.

## Edges made curves

- **INS-09** The remesh follows the edges of the object only through curves.
- **INS-10** The panel *Computed Mesh Overlay* makes them curves, by CPT-01 to CPT-17 of [MESH_OVERLAY.md](MESH_OVERLAY.md) and OCP-01 to OCP-17 of [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md); INS-11 to INS-16 are those of the curves of INS-17.
- **INS-11** The hard edges are those the quads asked for now can follow, found on the object with its modifiers; a later change of size does not convert them again.
- **INS-12** The edges are joined into runs, one curve each, cut where they branch, with a control point at each end and corner and as many more as hold the line.
- **INS-13** The curves go to a new overlay for each source, named after it: *Hard Edges*, *Marked Sharp*.
- **INS-14** The curves are *Strict*; those of *Marked Sharp* are marked Sharp, those of *Hard Edges* have no mark.
- **INS-15** With a mirror, only the curves that reach the drawn side are kept.
- **INS-16** The remesh follows the overlay written at once.
- **INS-17** The questions of *Enable Remesh Project* write as curves the edges their answers name; *Start Default* writes none.
- **INS-18** A file whose old settings had the remesh read the edges directly is told that they are no longer read.

## Forms

- **INS-19** The **Forms** are the shape of the object without the details smaller than *Detail Size*; at 0, the default, there are none.
- **INS-20** A face whose shortest edge is at least the Detail Size keeps its place, measured on the faces of the object and not on their triangles.
- **INS-21** Hard edges stay sharp in the Forms, each as a line of edges.
- **INS-22** The Forms stay within the thickness of the grain around the object, and within half the Detail Size.
- **INS-23** An object with no detail smaller than the Detail Size is its own Forms.
- **INS-24** Setting the Detail Size makes nothing; *Make Forms* makes them without blocking Blender, then shows them.
- **INS-25** *Stop Forms*, or another Detail Size, stops the engine, and the Forms made before stay.
- **INS-26** Forms made of another shape, scale or Detail Size are said to be out of date; they can be shown, and nothing reads them.
- **INS-27** With a Detail Size, and the Forms turned on (OCP-11 of [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md)), the remesh, the *Degrees* of the computed overlay (OCP-03), the questions of *Enable Remesh Project* and the *Hard Edges* of the panel read the Forms.
- **INS-28** They make the Forms when there are none, except the *Hard Edges* of the panel, which ask for them.
- **INS-29** The remesh reads no hard edge on the Forms by its angle; painted density, materials, curves and poles are carried over from the object.
- **INS-30** The quads made on the Forms are laid on the object, each vertex at the nearest point whose face looks the same way.
- **INS-31** The command line takes the Detail Size as `--detail-size`, a length or a share of the diagonal such as `0.5%`.

### Sculpting the Forms

- **INS-32** *Edit Forms* hides the object and opens a copy of its Forms in Sculpt Mode, where every tool of Blender works.
- **INS-33** *Done*, or another object made active, stores the copy as the Forms; *Cancel*, or the copy deleted, stores nothing.
- **INS-34** The mesh of the object is never changed.
- **INS-35** Sculpted Forms are kept and read whatever becomes of the object and of the Detail Size, against INS-26, and the panel says that the object changed since.
- **INS-36** *Make Forms Again* replaces them, after asking.

## Curves let go

- **INS-37** A remesh that cannot hold its Strict curves makes nothing, and names them in the panel with what to do: more quads or smaller ones, or simpler curves.
- **INS-38** The names stay until the next remesh.
- **INS-39** A remesh that makes a mesh says how many Loose curves no edge follows.

## Helices

- **INS-40** A helix is an edge loop that comes back beside itself, the same way round, along a whole turn, as in [GLOSSARY.md](GLOSSARY.md).
- **INS-41** Helices are sought on the model shown or on the object's own mesh, once per shape, and only on a manifold mesh.
