# Density: requirements

*[Version française](DENSITY.fr.md)*

Decided by Marc on 25 December 2026, not written yet: until it is, the settings of the panel *openclare* described in the
[README](../README.md) apply.

## The panel

- **DEN-01** *Density* is a panel of its own, below *Forms* and above *Computed Mesh Overlay*: it says which faces are made, how many or how large, and where they are smaller.
- **DEN-02** Each panel reads only those above it: *Density* reads the Forms while they are turned on, else the object; *Computed Mesh Overlay* reads the size of the faces in *Density*; *openclare* reads the three.
- **DEN-03** The panel comes with *openclare* and goes with it. It has no cross, and *Add Modifier* does not list it.
- **DEN-04** A setting that has no effect with the type and the mode chosen is not shown.
- **DEN-05** *Ask For*, the choice of the *Output* and *For*, the numbers, the sizes, *Density*, *Factor*, *Adaptive Size*, *Quads per Turn* and *Quads Around Thin Parts* leave the panel *openclare* for this one. The *Angle* that cuts the N-gons does too, as *Flat Parts Angle* (DEN-28). The curves followed, *Symmetry* and the other settings of the block *Remesh* stay there; *Carry* and *Shading* go by [SHADING.md](SHADING.md).

## The type

- **DEN-06** A menu in the header, where the other panels have their cross, picks the type of this table.

| Section | Type | What is asked for | Level |
|---|---|---|---|
| Quads | *Quad Polycount* | a number of quads | stable |
| Quads | *Quad Size* | the edge of the quads | stable |
| Triangles | *Triangle Polycount* | a number of triangles, made by openclare | stable |
| Triangles | *Triangle Size* | the edge of the triangles, made by openclare | stable |
| Triangles | *Decimate* | a number of triangles, made by Blender's *Decimate* (Collapse) | stable |
| N-gons | *N-gon Polycount* | a number of quads, before the flat parts are merged | Beta |
| N-gons | *N-gon Size* | the edge of these quads | Beta |
| SubD Cage | *Cage Polycount* | a number of quads | Alpha |
| SubD Cage | *Cage Size* | the edge of the quads | Alpha |

- **DEN-07** A type is listed while the preferences show its level. An object whose type is hidden is remeshed as quads, as today.
- **DEN-08** By number, the panel shows the number and the same as a share of the faces of the object, the two tied.
- **DEN-09** By size, it shows one *Size* while *Adaptive* is off, and *Largest* and *Smallest* while it is on. *Size* and *Largest* are the same value, with the same eyedropper.
- **DEN-28** With the types *N-gon*, the panel shows *Flat Parts Angle*: an edge sharper than it bounds a flat part, and is never inside one face. The *Hard Edges* of *Inspect* and *Snap to Hard Edges* read the same value, whatever the type.
- **DEN-29** The result of *SubD Cage* is shown in the object as every other result, subdivided twice by openclare. It makes no object of its own, and puts no *Subdivision Surface* among the modifiers.
- **DEN-30** *Apply*, that of Blender on the modifier *openclare Show*, gives the object the cage itself, not subdivided, with a *Subdivision Surface* modifier of Blender at the same two levels. The shape seen does not change, and one undo takes it all back.

## Adaptive

- **DEN-10** *Adaptive* is a checkbox. Off, one size is aimed at everywhere: neither the bends of the shape, nor its thin parts, nor any paint count. Their settings are kept for when it is ticked again.
- **DEN-11** On, the panel is in *Auto*, where the shape says where the faces are smaller, or in *Manual*, where a vertex group does. It starts in *Auto*, and shows the settings of this table.

| Setting | *Auto* | *Manual* |
|---|---|---|
| *Adaptive Size* | by number | no |
| *Quads per Turn* | by size | no |
| *Quads Around Thin Parts* | yes | yes |
| *Vertex Group* | no | yes |
| *Factor* | no | by number |

- **DEN-12** In *Auto*, each remesh reads the shape: there is nothing to compute beforehand, and nothing out of date but the Forms, which the panel then says.
- **DEN-13** *Show Density* shows on the object the size aimed at, in the colours of Weight Paint, blue where the faces are largest and red where they are smallest. It is measured without blocking Blender, and again when the object or a setting changes.
- **DEN-14** With *Decimate*, *Adaptive* on is Blender's *Decimate*, which always follows the shape: *Auto* has no setting, and *Manual* adds the *Vertex Group*. *Show Density* is not offered. *Adaptive* off gives triangles of one size made by openclare, as *Triangle Polycount* does.
- **DEN-15** With *SubD Cage*, *Adaptive* is not shown: a cage has one size.

## Auto and Manual

- **DEN-16** *Make Editable* writes the density of *Auto* into a new vertex group of the object, *Density*, makes it the active one and goes to *Manual*. It replaces no group and changes nothing else in the mesh.
- **DEN-17** The arrow beside it lists *New from the Shape*, which does the same, and the vertex groups of the object: picking one goes to *Manual* with it, and writes nothing.
- **DEN-18** *Weight Paint*, in *Manual*, opens that mode with the group active. *Make Editable* does not leave the mode the object is in.
- **DEN-19** By size, a weight of 0 gives the *Largest* and a weight of 1 the *Smallest*. By number, *Factor* says how many times more faces a weight of 1 gets than a weight of 0, for the same area; it is 4 at first.
- **DEN-20** By number, where the shape asks for smaller faces than the *Factor* can give, *Make Editable* says on what share of the object, and the *Factor* that would do.
- **DEN-21** *Back to Auto* goes back to the shape at once. The vertex group stays on the object, and nothing reads it.
- **DEN-22** The paint is kept and read whatever becomes of the object, and the panel says that the object changed since.
- **DEN-23** In *Manual* with no vertex group, the panel warns of it, and only the thin parts get smaller faces.
- **DEN-24** Removing the panel removes no vertex group.

## Setting it up

- **DEN-25** *Start Default* and the questions of *Enable Remesh Project* set *Quad Size* with *Adaptive* on, off for *Hard Surface*; the answer *3D print or collision* sets *Decimate*.
- **DEN-26** The *Shape Presets* set *Adaptive*, *Adaptive Size*, *Quads per Turn*, *Quads Around Thin Parts* and *Flat Parts Angle*. They leave the type, the number, the sizes and the paint as they are.
- **DEN-27** *Density from Shape* goes, *Make Editable* taking its place. *Make Editable*, *Quads Around Thin Parts* and the triangles made by openclare are stable, no longer Beta.
