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
kept in the file; all are off at first.

| Checkbox | Draws, outside the tools |
|---|---|
| Poles | the poles of the last result, on it; not while a tool of the curves is active, where they would be taken for its points |
| Curves | the curves, on the object and its results |
| Seam, Hard, Soft | among those, the curves marked Seam, marked Sharp, or neither; a curve with both marks is drawn while either is ticked |
| Helices | the edges of the mesh the active object shows that are on helices, in red, and how many |
| Patches | the T-mesh of the last remesh, on the object: its rectangles, the patches the quads are laid in, each in a soft colour, with their borders and the cuts of the layout, as the run showed them; kept in the file, on the object, so that a file opened again shows them: some 35 KB for a Suzanne of 800 quads, its lines thinned to a thousandth of its size |
| Symmetry | the cut of the mirror of the curves on the object |

## Helices

A helix is an edge loop that comes back beside itself, the same way round, along a whole turn,
however many quads apart: the loops the measure *Helix loop edges* counts
([GLOSSARY.md](GLOSSARY.md)). The engine finds them on any mesh of quads
(`openclare::metrics::helix_edges`, `openclare_helix_edges` in the C interface), once per shape: on
the model of the remesh the object shows, or on its own mesh, an applied result included. A mesh of
triangles has none and is not handed over.

## Code

- `blender/openclare/base/inspect.py`: the checkboxes, and the active tool.
- `blender/openclare/bridge/inspect.py`: the panel; the curves sorted by their marks
  (`curve_inspected`) and the end of the project (`ended`), given to the curves by their hooks.
- `blender/openclare/mesh_overlay/overlay.py`: `parts_drawn`, the curves and the cut.
- `blender/openclare/remesh/poles.py`: `drawn`.
- `blender/openclare/remesh/helices.py`, `blender/openclare/remesh/tmesh.py` (the T-mesh kept by `watching.stop`).
- Test: `blender/test_inspect.py`.
