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
