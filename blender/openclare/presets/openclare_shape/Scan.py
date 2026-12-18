import bpy
settings = bpy.context.object.openclare

settings.adaptive_size = 30.0
settings.quads_per_turn = 12
settings.quads_around = 6
settings.use_hard_edges = False
settings.hard_edge_angle = 0.5235987755982988
settings.follow_curvature = 0.0
settings.fewer_irregular = 2.0
settings.volume_fit = 1.0
settings.use_marked_sharp = False
settings.use_marked_seams = False
settings.shading = 'SMOOTH'
