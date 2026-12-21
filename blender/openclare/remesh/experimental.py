"""The features the add-on calls experimental, their level, and the choice
of its preferences that shows them or hides them.

A feature is experimental by the rule of docs/FEATURES.md: not yet tested
enough, or with an issue of severity high or medium open against it. It is
one of two levels:

- Beta: works on the common cases, lacks tests or a bench;
- Alpha: a prototype, or broken on many shapes in practice.

The preferences choose the level shown: Stable, Beta or Alpha, each showing
the levels before it too. Shown, a feature carries the icon EXPERIMENTAL, and
an Alpha one is drawn in the red of an alert besides; hidden, its settings
are gone from the panels, its tools from the toolbar, and the engine is
given the value the setting has by default, not the one the object keeps:
what runs is what the features shown make.
"""

import bpy

# The add-on, as Blender knows it: the package this one is in.
ADDON = __package__.rpartition(".")[0]

STABLE, BETA, ALPHA = "STABLE", "BETA", "ALPHA"
# From the most stable: a level shows those before it too.
LEVELS = (STABLE, BETA, ALPHA)
ICON = "EXPERIMENTAL"
# The settings of an object (OpenclareSettings) that are experimental: the
# level of each, and the value the engine is given while it is hidden; None
# is the default of the setting. Triangles for the simulation are
# experimental and those for the shape (Blender's Decimate) are not: hidden,
# triangles are for the shape.
SETTINGS = {
    "triangles_for": (BETA, "SHAPE"),
    "quads_around": (BETA, None),
    "follow_curvature": (BETA, None),
    "fewer_irregular": (BETA, None),
    "volume_fit": (BETA, None),
    "export_materials": (BETA, False),
}
# The values of a setting that are experimental where its others are not:
# the level of each, and the value the engine is given in its place while it
# is hidden.
VALUES = {"output": {"NGONS": (BETA, "QUADS"), "CAGE": (ALPHA, "QUADS")}}
# The level shown where the preferences cannot be read: the add-on
# registered by a script rather than enabled (the tests).
assumed = ALPHA


def chosen():
    """The level the preferences of the add-on show."""
    addon = bpy.context.preferences.addons.get(ADDON)
    if addon is None or addon.preferences is None:
        return assumed
    return addon.preferences.features


def shown(level=BETA):
    """Whether the features of `level` are shown."""
    return LEVELS.index(chosen()) >= LEVELS.index(level)


def mark(layout, level=BETA):
    """The icon of a feature of `level` drawn on `layout`; an Alpha one turns
    the layout to the red of an alert."""
    if level == ALPHA:
        layout.alert = True
    return ICON


def value(settings, name):
    """The value the engine is given for the setting `name` of `settings`:
    its own, or while it, or the value it has, is of a level hidden, the one
    of `SETTINGS` or `VALUES`."""
    own = getattr(settings, name)
    if name in VALUES:
        level, instead = VALUES[name].get(own, (STABLE, own))
        if not shown(level):
            return instead
    if name not in SETTINGS:
        return own
    level, hidden = SETTINGS[name]
    if shown(level):
        return own
    return settings.bl_rna.properties[name].default if hidden is None else hidden


class Effective:
    """The settings of an object as the engine is to take them: read through
    `value`, written as they are."""

    def __init__(self, settings):
        object.__setattr__(self, "settings", settings)

    def __getattr__(self, name):
        return value(self.settings, name)

    def __setattr__(self, name, given):
        setattr(self.settings, name, given)


def effective(settings):
    return settings if isinstance(settings, Effective) else Effective(settings)


# The tools of the toolbar that are experimental, all Beta: registered while
# shown. Each module gives a function that registers its tools, or
# unregisters them.
TOOLS = []
registered = False


def apply():
    """The tools in the toolbar as `shown` says, and every area redrawn."""
    global registered
    wanted = shown(BETA)
    if wanted != registered:
        for tools in TOOLS:
            tools(wanted)
        registered = wanted
    try:
        windows = bpy.context.window_manager.windows
    except AttributeError:  # Blender starting: nothing drawn yet
        return
    for window in windows:
        for area in window.screen.areas:
            area.tag_redraw()


def toggled(preferences, context):
    apply()


class OpenclarePreferences(bpy.types.AddonPreferences):
    bl_idname = ADDON

    features: bpy.props.EnumProperty(
        name="Experimental Features",
        description="The features shown: the stable ones, and the experimental ones up to a level",
        items=[
            (STABLE, "Stable", "The stable features only. The experimental ones are left out of the panels and the "
             "toolbar, and a remesh gives them their default values", "NONE", 0),
            (BETA, "Beta", "The stable features, and those that work on the common cases but lack tests, marked "
             "with a flask: Density from Shape, Quads Around Thin Parts, Follow Curvature, Fewer Irregular "
             "Vertices, Volume Fit, Materials, triangles for simulation, N-gons, the poles and their tool",
             ICON, 1),
            (ALPHA, "Alpha", "Besides, the prototypes, broken on many shapes in practice, marked with a flask in "
             "red: Live Patches, SubD Cage, Snap to Hard Edges, Pull to Hard Edges", ICON, 2),
        ],
        default=STABLE,
        update=toggled,
    )

    def draw(self, context):
        self.layout.prop(self, "features", expand=True)


def register(*tools):
    TOOLS[:] = tools
    bpy.utils.register_class(OpenclarePreferences)
    apply()


def unregister():
    global registered
    if registered:
        for tools in TOOLS:
            tools(False)
        registered = False
    TOOLS.clear()
    bpy.utils.unregister_class(OpenclarePreferences)
