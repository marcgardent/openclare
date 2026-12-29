"""What an add-on that includes this one adds to it: the PRO edition, which
wraps the Community add-on and takes the result on through the pipeline
(UVs, bakes, export). Without such an add-on, nothing here is used.

Its panels hang under the panel of this add-on (`bl_parent_id` set to
"OPENCLARE_PT_panel", in the Properties editor), follow it where the
preferences put it (`place`), and need nothing from here. Its share of a run of
Remesh to Quads or Remesh Again goes through an `Extension`, added with
`add`:

- `asks(original)`, on Blender's thread before the run: what more the
  engine is to give, as keyword arguments of `engine.remesh` (`uv_layers`,
  `seams`). Those this add-on gives itself cannot be asked.
- `made(context, original, result, made, report)`, on Blender's thread once
  the result is made and in place: what it does with the result, given what
  the engine `made` (its UV layers, its seams). It may add to `report`, the
  dictionary of what the run said, kept on the result.
- `needs(original)`, on Blender's thread before the run: which of the
  outputs this add-on gives itself the extension cannot do without, among
  `NEEDABLE`, switched on for the run whatever the panel says (the PRO
  Multires needs the crease weights).
- `replacing(result)`, before Remesh Again replaces the mesh of `result`
  with a new one: what that would lose, as a sentence, or nothing. Clicked
  in Blender, Remesh Again asks for a confirmation with those sentences;
  from a script it says them as warnings and goes on.

An extension that fails does not take the result away: the run says so, and
the result stays as this add-on made it.

Its share of how a remesh is made and shown, its models kept in the object
(Draft, Refined), goes through a `Variant`, added with `vary`: what it asks of
the engine, what it marks on the mesh made, what the modifier that shows the
models does to them (`shown`), and what the panels say of it. Unlike an
`Extension`, it takes nothing out of the object. An add-on that adds a type of
remesh (`settings.add_type`) or a setting does so before it adds its variant.
"""

# The keyword arguments of `engine.remesh` this add-on gives itself.
OWN = {"density", "on_stage", "creases", "curves", "groups"}

# Those an extension may need switched on: crease weights on the result.
NEEDABLE = {"creases"}

EXTENSIONS = []
VARIANTS = []


class Variant:
    """A variant that changes nothing: what to derive from."""

    # The models (of `shown.HELD`) `nodes` is asked for, and the inputs it
    # reads, in the modifier: {name: (type of socket, what it says)}.
    models = ()
    inputs = {}

    def engine_settings(self, settings, asked):
        """Changes `asked`, what the engine is given for the `settings` of an
        object."""

    def creases(self, settings):
        """Whether the run is to give crease weights."""
        return False

    def one_size(self, settings):
        """Whether the faces have one size: Adaptive is not offered."""
        return False

    def no_draft(self, settings):
        """Whether a run has no loop to close: no draft comes first."""
        return False

    def reads_curves(self, settings):
        """Whether the run follows curves: computed ones are computed
        first."""
        return True

    def kind(self, settings):
        """What the name of a result ends with, or None for that of this
        add-on."""
        return None

    def read(self, original, source, given):
        """On Blender's thread before the run, `source` the mesh remeshed:
        may keep on `given` what `made` needs."""

    def made(self, original, given, mesh, report):
        """The `mesh` of a run, before it is placed: may mark it and add to
        `report`."""

    def placed(self, context, original, remeshed, in_place):
        """The object of a result, made and in place."""

    def hides(self, settings):
        """The settings of the panel `openclare` that have no effect: they are
        not drawn."""
        return ()

    def draw_block(self, layout, settings):
        """In the block Remesh of the panel, after Symmetry."""

    def draw_under(self, layout, owner, told):
        """Under the button, `told` the report of the models held, or None."""

    def draw_number(self, layout, settings):
        """In the panel Density, under the number or the sizes."""

    def nodes(self, tree, geometry, given, at, model):
        """The nodes of the modifier that change the `geometry` of `model`,
        before it is shaded, by the inputs `given`, the first at the place
        `at`: the output of the last."""
        return geometry

    def values(self, owner):
        """The values of `inputs` for `owner`."""
        return {}

    def counts(self, mesh):
        """The vertices, edges and faces a mesh held as a model is shown with,
        or None for its own."""
        return None


def vary(variant):
    """Has the runs to come go through `variant`, after those added before."""
    if variant not in VARIANTS:
        VARIANTS.append(variant)


def unvary(variant):
    if variant in VARIANTS:
        VARIANTS.remove(variant)


def any_of(name, settings):
    """Whether any variant answers yes to its method `name` for `settings`."""
    return any(getattr(variant, name)(settings) for variant in VARIANTS)


class Extension:
    """An extension that asks nothing and does nothing: what to derive from."""

    def asks(self, original):
        return {}

    def made(self, context, original, result, made, report):
        pass

    def needs(self, original):
        return set()

    def replacing(self, result):
        return None


def add(extension):
    """Has the runs to come go through `extension`, after those added before."""
    if extension not in EXTENSIONS:
        EXTENSIONS.append(extension)


def remove(extension):
    if extension in EXTENSIONS:
        EXTENSIONS.remove(extension)


def asked(original):
    """What the extensions ask of the engine for a run on `original`."""
    found = {}
    for extension in EXTENSIONS:
        asks = extension.asks(original)
        taken = OWN & set(asks)
        if taken:
            raise ValueError(f"{type(extension).__name__} asks for {', '.join(sorted(taken))}, given by openclare")
        found.update(asks)
    return found


def needed(original):
    """What the extensions need switched on for a run on `original`."""
    found = set()
    for extension in EXTENSIONS:
        needs = set(extension.needs(original))
        other = needs - NEEDABLE
        if other:
            raise ValueError(f"{type(extension).__name__} needs {', '.join(sorted(other))}, which cannot be needed")
        found |= needs
    return found


def warnings(result):
    """What the extensions say Remesh Again would lose of `result`, one
    sentence each."""
    return [said for said in (extension.replacing(result) for extension in EXTENSIONS) if said]
