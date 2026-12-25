# Curves for the remesh: requirements

*[Version française](CURVE_EDITING.fr.md)*

What openclare adds to the curves of [MESH_OVERLAY.md](MESH_OVERLAY.md), whose words are used here.

## What a curve asks for

- **CUR-01** A curve asks for a line of edges of the result along it.
- **CUR-02** The remesh follows the curves of every overlay ticked in the panel *Openclare*, their images by the mirror included.
- **CUR-03** Each curve has the settings of this table, in the panel *Curve*.

| Setting | At first | Effect |
|---|---|---|
| *Remesh With* | on | off, the curve is kept and drawn grey, and the remesh does without it |
| *Follow* | *Strict* | *Strict* by CUR-05, *Loose* by CUR-08 |
| *Sharp*, *Seam* | off | the edges of the result along the curve get that mark |
| *Mirror* X, Y, Z | off | copies of the curve across these planes of the model, except those it crosses |

- **CUR-04** *Sharp* and *Seam* are also set on the curves to come, in the header, and on the curves with a selected point, by Ctrl E or the menu *Curve*, *Mark*.

## Strict and Loose

- **CUR-05** A remesh holds every *Strict* curve or makes no mesh and names those it could not hold, except CUR-07.
- **CUR-06** Before giving up on a *Strict* curve, the engine lets go of the hard edges it found by their angle, first those within two quads of the curve, then all.
- **CUR-07** A *Draft* makes a mesh even if it lets go of a *Strict* curve, and says so.
- **CUR-08** A *Loose* curve is followed where it can be, and let go of elsewhere, without another try for its sake.
- **CUR-09** A curve that passes over several pieces of the model is cut, each piece following the part that lies on it.
- **CUR-10** The curves let go of are told by INS-37 to INS-39 of [INSPECT.md](INSPECT.md).

## Rows of quads

- **CUR-11** Each curve the remesh follows shows a row of quads on either side of it, while the model itself is the active object, not a result of an earlier version, and has a Remesh Project (Enable Remesh Project, or models made and not applied). Without one, the curves are only lines, with no size above the list and no count beside them, even when another object of the same mesh has a project.
- **CUR-12** The size of a quad is the one the engine plans at that place, from the shape, the density painted and the number or the sizes asked for.
- **CUR-13** Until the engine has read the shape, off the main thread, the size is the same everywhere: *Largest* with *Sizes*, else the side of as many equal squares as quads asked for.
- **CUR-14** Above the list, the panel gives the smallest and the largest size, or says that the size is the same everywhere and why.
- **CUR-15** On a hard edge, the row folds over it, one side on each face.
- **CUR-16** A quad is red when the curve bends tighter than its size on that side.
- **CUR-17** A quad is red when a border, another curve or the curve itself runs alongside, within 45 degrees, closer than its size.
- **CUR-18** Each end of an open curve has a red dot, for a pole is needed there.
- **CUR-19** The rows show what the settings ask for, not what a remesh made.

## The list

- **CUR-20** The panel *Curves*, under the list of the overlays, lists the curves of the active overlay, with *Remesh With*, the name and an eye that hides the curve in the view without taking it out of the remesh.
- **CUR-21** Each row says how many edges the curve takes, how many of its quads are red and whether it has two ends, and warns when a quad is red.
- **CUR-22** The cross beside the list deletes the curve chosen, and *Clear* deletes them all.
- **CUR-23** Curve objects of an older openclare are not read by the remesh; *Convert Old Curves* makes them curves of the active overlay, with their marks.
