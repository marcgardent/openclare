import bpy
settings = bpy.context.object.openclare

settings.adaptive = False
settings.adaptive_size = 50.0
settings.quads_per_turn = 12
settings.quads_around = 6
settings.hard_edge_angle = 0.5235987755982988
settings.follow_curvature = 0.02
settings.fewer_irregular = 2.0
settings.volume_fit = 0.0
settings.shading = 'BY_ANGLE'
settings.shading_angle = 0.5235987755982988
