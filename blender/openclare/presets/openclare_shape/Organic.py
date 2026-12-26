import bpy
settings = bpy.context.object.openclare

settings.adaptive = True
settings.adaptive_size = 70.0
settings.quads_per_turn = 16
settings.quads_around = 8
settings.hard_edge_angle = 0.5235987755982988
settings.follow_curvature = 0.05
settings.fewer_irregular = 2.0
settings.volume_fit = 1.0
settings.shading = 'SMOOTH'
settings.shading_angle = 0.5235987755982988
