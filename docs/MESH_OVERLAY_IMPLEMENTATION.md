# Mesh Overlay: requirements openclare does not follow

By decision of Marc, openclare does as Blender does on these requirements of
[MESH_OVERLAY.md](MESH_OVERLAY.md), which stay the recommendation.

| Requirement | What openclare does | Why |
|---|---|---|
| CAL-05 | an overlay is cleared or removed at once | so does the minus button of Blender's lists, and undo brings it back |
| GES-15 | a change of selection is not an undo step | the selection is not in the file |
| OUT-02 | the tool is not greyed out, and the cursor shows that it cannot act | Blender's toolbar greys out no tool |
| OUT-04 | Esc outside a gesture does not go back to *Select* | Esc leaves no tool in Blender |
| RAC-12 | Shift L only takes the curve out of the selection, and L adds it | those are Blender's keys |
| GRA-01 to GRA-03 | the curves are not given to Geometry Nodes | they are kept where Geometry Nodes cannot read them |

## Computed overlay: decided, not written yet

openclare has none of CPT-01 to CPT-17 yet: until it does, *Curves from Edges* writes curves straight into an overlay
([INSPECT.md](INSPECT.md), INS-09 to INS-18). Marc decided on 25 December 2026 what openclare adds to them:

- **OCP-01** The computed overlay is a panel of its own, *Computed Mesh Overlay*, with the modifiers of the object, under their stack: *Add Modifier* adds it, the cross of its header removes it, and it needs no Remesh Project.
- **OCP-02** *Curves from Edges* goes from the panel *Mesh Overlays*, with its choices *Destination*, *Append* and *Replace*.
- **OCP-03** The smoothed shape of CPT-03 is the Forms: *Measured On* offers *Source* and *Forms*, *Forms* greyed out without a *Detail Size*. *Compute* makes the Forms if there are none.
- **OCP-04** Each source has the *Follow* of its curves: *Strict* at first for *Marked Edges*, *Loose* for *Degrees* and *Materials*. A computed curve cannot be corrected by hand, and one *Strict* curve that cannot be held stops the remesh (CUR-05).
- **OCP-05** The list of the curves followed, in the block *Input*, has the computed overlay as its first row, with its checkbox and its number of curves.
- **OCP-06** A remesh that follows a computed overlay out of date computes it first.
- **OCP-07** The questions of *Enable Remesh Project* add the panel, with the sources their answers name ticked, and write no overlay.
- **OCP-08** Nothing converts the files of before: compatibility starts with the versions 1.x.
- **OCP-09** On an object with a Remesh Project, *Degrees* leaves out the edges too small for the quads asked for, as *Curves from Edges* does (INS-11); another size of quads makes the computed overlay out of date.
