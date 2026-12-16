"""The curves drawn on a mesh (docs/MESH_OVERLAY.md): kept in the data of the mesh,
anchored to its faces, drawn and edited by the Draw on Mesh tool. Nothing
here knows the remesh: what another module plugs into the curves goes
through `hooks`, which `bridge` fills. Imports nothing but `base`."""
