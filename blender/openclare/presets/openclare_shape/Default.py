import bpy
settings = bpy.context.object.openclare

settings.adaptive = True
settings.adaptive_size = 50.0
settings.quads_per_turn = 12
settings.quads_around = 6
settings.hard_edge_angle = 0.5235987755982988
settings.follow_curvature = 0.05
settings.fewer_irregular = 2.0
settings.volume_fit = 1.0
settings.shading = 'BY_ANGLE'
settings.shading_angle = 0.5235987755982988
