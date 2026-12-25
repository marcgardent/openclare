"""How an object is seen, as the tools that read its surface need it, told
by whoever puts other models in it (the remesh, `bridge`): its own shape as
it is seen (`evaluated`), and the changes of what it shows that are no change
of its shape (`written_models`, `choice`, `shows_models`). With nothing
installed, an object shows its own shape and nothing else."""


def own_shape(owner, depsgraph):
    return owner.evaluated_get(depsgraph)


def nothing_written():
    return set()


def no_choice(_owner):
    return None


def no_models(_owner):
    return False


def every_modifier(owner):
    return [modifier.name for modifier in owner.modifiers]


HOOKS = {
    # `owner`'s own shape as it is seen, an object to read a mesh from.
    "evaluated": own_shape,
    # The objects (by name) whose model shown changed since this was last
    # asked: taken, and forgotten.
    "written_models": nothing_written,
    # The model `owner` shows, compared from one update to the next.
    "choice": no_choice,
    # Whether `owner`, which shows another model than before, still has its
    # own shape: not once a model was applied as its mesh.
    "shows_models": no_models,
    # The names of the modifiers that make what `owner` is seen as, but for
    # the one that shows its models.
    "modifiers": every_modifier,
}


def install(**hooks):
    """Puts in the hooks given, by the names of `HOOKS`."""
    unknown = set(hooks) - set(HOOKS)
    if unknown:
        raise KeyError(f"no hook named {', '.join(sorted(unknown))}")
    HOOKS.update(hooks)


def reset():
    install(evaluated=own_shape, written_models=nothing_written, choice=no_choice, shows_models=no_models,
            modifiers=every_modifier)


def evaluated(owner, depsgraph):
    return HOOKS["evaluated"](owner, depsgraph)


def written_models():
    return HOOKS["written_models"]()


def choice(owner):
    return HOOKS["choice"](owner)


def shows_models(owner):
    return HOOKS["shows_models"](owner)


def modifiers(owner):
    return HOOKS["modifiers"](owner)
