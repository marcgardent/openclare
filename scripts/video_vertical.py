# Run by scripts/video-vertical.sh inside Blender: openclare on, a UI
# readable on a phone, and none of it saved (the preferences of the profile
# stay as they are on disk).
import os

import addon_utils
import bpy

prefs = bpy.context.preferences
prefs.use_preferences_save = False
# On top of the desktop scale, as the Resolution Scale of the preferences.
prefs.view.ui_scale = float(os.environ.get("VIDEO_UI", "1.5"))
prefs.view.ui_line_width = "THICK"
prefs.view.show_splash = False

name = "bl_ext.user_default.openclare"
if not addon_utils.check(name)[1]:
    bpy.ops.preferences.addon_enable(module=name)
# The experimental features shown (VIDEO_EXPERIMENTAL=0 hides them).
prefs.addons[name].preferences.experimental = os.environ.get("VIDEO_EXPERIMENTAL", "1") != "0"
