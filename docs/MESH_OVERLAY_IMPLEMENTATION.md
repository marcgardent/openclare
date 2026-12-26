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

## Computed overlay

openclare follows CPT-01 to CPT-17. Marc decided on 25 December 2026 what it adds to them:

- **OCP-01** The computed overlay is a panel of its own, *Computed Mesh Overlay*, with the modifiers of the object, under their stack: *Add Modifier* adds it once the object is set up (OCP-15), and the cross of its header removes it.
- **OCP-02** *Curves from Edges* goes from the panel *Mesh Overlays*, with its choices *Destination*, *Append* and *Replace*.
- **OCP-03** The smoothed shape of CPT-03 is the Forms: *Measured On* offers *Source* and *Forms*, *Forms* at first. While the Forms are off (OCP-11), *Forms* is greyed out and the angle is measured on the source. *Compute* makes the Forms first if there are none up to date.
- **OCP-04** Each source has the *Follow* of its curves: *Strict* at first for *Marked Edges*, *Loose* for *Degrees* and *Materials*. A computed curve cannot be corrected by hand, and one *Strict* curve that cannot be held stops the remesh (CUR-05).
- **OCP-05** The list of the curves followed, in the block *Input*, has the computed overlay as its first row, with its checkbox and its number of curves.
- **OCP-06** A remesh that follows a computed overlay out of date computes it first. Stopped while it does, nothing is made, and the stop is said as a warning, not as an error: an error opens a popup over the viewport, which takes the clicks of the tools.
- **OCP-07** The questions of *Enable Remesh Project* add the panels their answers need, by this table, and write no overlay. They compute nothing: the first remesh does (OCP-06). An answer left unticked adds no panel; asked again, it turns the Forms off or unticks its source, and removes no panel. *Skip* on the first step adds neither.

| Answer | What it sets |
|---|---|
| *Smooth out small details*, a new question of the step *Size*, unticked at first | the panel *Forms*, turned on, at the *Detail Size* given with it |
| *Hard edges* | the panel *Computed Mesh Overlay*, with *Degrees* at the angle of the preset |
| *Edges marked Sharp* | the same panel, with *Marked Edges* on *Sharp* |
| *Materials* | the same panel, with *Materials* |
| *Curves drawn on the mesh* | the overlays of the mesh ticked in the block *Input*, as today |

- **OCP-18** The question *Materials* is offered, and ticked at first, for an object whose slots hold two materials or more.
- **OCP-19** Ticked, *Smooth out small details* shows its *Detail Size*, at first that of the object, or without one the size of its smallest quads.
- **OCP-20** For triangles (*3D print or collision*), neither the Forms nor the computed overlay is asked about, and their panels stay as they are.

- **OCP-08** Nothing reads or converts the data of 0.x, which openclare says are there and leaves as they are: compatibility starts with the versions 1.x.
- **OCP-09** On an object with a Remesh Project, *Degrees* leaves out the edges too small for the faces the panel *Density* asks for (INS-11); another size of quads makes the computed overlay out of date.
- **OCP-10** The Forms are a panel of their own, *Forms*, above *Density*, then *Computed Mesh Overlay*, then *openclare*: each reads only what is above it. *Add Modifier* adds it once the object is set up (OCP-15), and the cross of its header removes it. The *Detail Size* and the buttons of the Forms leave the block *Input* for it.
- **OCP-11** The checkbox of its header turns the Forms on and off. Off, they are kept and nothing reads them: *Degrees* and the remesh read the source.
- **OCP-12** *Marked Edges* and *Materials* always read the object, whose marks and materials the Forms do not have.
- **OCP-13** Turning the Forms on or off, or making or sculpting them again, makes a computed overlay whose *Degrees* are measured on them out of date.
- **OCP-14** Removing the panel lets the Forms go, after asking if they were sculpted.
- **OCP-15** Each cross removes its own panel only, but that of *openclare*, which takes *Density* with it (DEN-03). The menu *Add Modifier* then offers it again, with its first settings. On an object that is not set up, it lists *openclare* alone, which asks the questions (OCP-07); once set up, *Forms* and *Computed Mesh Overlay*, those the object does not have.
- **OCP-16** *Show openclare In* places these panels and *Density* together. Out of the tab of the modifiers, on the tab of the mesh or in the sidebar of the 3D viewport, a button *Add openclare Modifier* stands above them and opens a menu with the same entries, and *Add Modifier* has none of them.
- **OCP-17** That button is always shown there, greyed out while there is nothing to add; it replaces the panel *openclare* shown today on an object that does not use it.

## Curves from selected edges

openclare follows CAL-12 to CAL-16. Marc asked for them on 25 December 2026.

- **OEG-01** In Edit Mode, *New Overlay from Edges* and *Add Edges to Overlay* are in the menu *Edge* (Ctrl+E), and in the right click menu while edges are selected by edges.
- **OEG-02** Both are greyed out while no edge is selected, and on a result of the remesh; *Add Edges to Overlay* also by CAL-14, saying why.
- **OEG-03** Their curves are *Strict*, the edges being chosen by hand. A new overlay is named *Edges* and followed by the remesh; adding to one leaves whether it is followed.
- **OEG-04** The marks of CAL-13 are *Sharp* and *Seam*.
- **OEG-05** With several objects in Edit Mode, only the active one is read and written.
- **OEG-06** Both are greyed out before Blender 5.3, saying why: its undo in Edit Mode does not take the curves back, against CAL-16.
