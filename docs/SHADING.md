# Shading: requirements

*[Version française](SHADING.fr.md)*

Decided by Marc on 25 December 2026, not written yet: until it is, the settings of the block *Output* described in the
[README](../README.md) apply.

## The panel

- **SHD-01** *Shading* is a panel of its own, below *openclare*: it says how the faces of the result are shaded, and reads nothing but the result.
- **SHD-02** The panel comes with *openclare* and goes with it, as *Density* does (DEN-03 of [DENSITY.md](DENSITY.md)). It has no cross, *Add Modifier* does not list it, and *Show openclare In* places it with the other panels.
- **SHD-03** The block *Output* goes from the panel *openclare*, and its settings become those of this table.

| Setting of *Output* | What it becomes |
|---|---|
| *Shading* | the menu of SHD-04 |
| *Angle*, for the shading | *Angle*, by SHD-05 |
| *Angle*, for the N-gons | *Flat Parts Angle*, in *Density* (DEN-28) |
| *Carry*: *Sharp* | no setting: always done, by SHD-14 |
| *Carry*: *Materials* | no setting: always done, by SHD-17 |

- **SHD-04** A menu in the header, where the other panels have their cross, picks the shading of this table.

| Shading | What is seen |
|---|---|
| *By Angle* | the faces smooth, but sharp across the edges sharper than *Angle* and along those marked sharp |
| *Smooth* | the faces smooth, but sharp along the edges marked sharp |
| *Flat* | every face flat |

- **SHD-05** *Angle* is shown with *By Angle* only. *Smooth* and *Flat* have no setting, and the panel says what they do.

## On the result

- **SHD-06** Changing a setting of the panel shows at once on the result, without another remesh. The vertices and the faces do not change.
- **SHD-07** One shading serves *Draft* and *Refined*. It never changes *Source* nor the Forms.
- **SHD-08** While the source is shown, the settings can be changed, and the panel says that only a result is shaded.
- **SHD-09** The result shown in the object has the shading of the panel, *By Angle* included, after each remesh and when the file is opened again.
- **SHD-10** The shading acts on the result of *Decimate* as on the others.
- **SHD-11** The shading acts on the result of *SubD Cage* too, on its subdivided shape, the one shown (DEN-29).
- **SHD-12** *Apply* writes the shading shown into the mesh. With *By Angle*, the edges sharper than *Angle* are then marked sharp. Of a cage, those are the edges whose subdivided line is sharper than *Angle*.
- **SHD-13** The engine is not given the shading.

## Sharp marks

- **SHD-14** The edges of the result along a curve marked *Sharp* are always marked sharp, as those along a curve marked *Seam* are always seams.
- **SHD-15** An edge marked sharp on the object is carried by the curve made of it, with *Marked Edges* in *Computed Mesh Overlay*. Without that curve, it is not carried.
- **SHD-16** SHD-14 and SHD-15 do not hold for *Decimate*, which follows no curve: the marks of its result are those Blender leaves.

## Materials

- **SHD-17** Each face of the result always takes the material of the surface it lies on, whatever the type, and with a single material too.
- **SHD-18** The borders between materials are followed as lines of edges only with *Materials* in *Computed Mesh Overlay*. Without it, a face across a border takes one of the two materials.
- **SHD-19** Taking the materials is stable, no longer Beta: hiding the experimental features takes no material away.

## Setting it up

- **SHD-20** The *Shape Presets* set the shading, *Angle* and *Flat Parts Angle*, by this table for those that ship. A preset saved by the user holds all three.

| Preset | Shading | *Angle* and *Flat Parts Angle* |
|---|---|---|
| *Default*, *Hard Surface* | *By Angle* | 30 degrees |
| *Low Poly* | *By Angle* | 40 degrees |
| *Organic*, *Animation*, *Scan* | *Smooth* | 30 degrees |

- **SHD-21** Once set, *Angle* and *Flat Parts Angle* are two values: changing one leaves the other.
- **SHD-22** *Enable Remesh Project* asks nothing about the shading: it takes that of the preset the answers choose, and *Start Default* that of *Default*.
