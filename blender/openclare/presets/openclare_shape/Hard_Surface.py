import bpy
settings = bpy.context.object.openclare

settings.adaptive_size = 0.0
settings.quads_per_turn = 0
settings.quads_around = 0
settings.use_hard_edges = True
settings.hard_edge_angle = 0.5235987755982988
settings.follow_curvature = 0.02
settings.fewer_irregular = 2.0
settings.volume_fit = 0.0
settings.use_marked_sharp = True
settings.use_marked_seams = False
settings.shading = 'BY_ANGLE'
