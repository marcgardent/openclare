"""The pins as the control points of the loops keep them (`pins`): each
pinned point names the next of its pin by its id (`pin_target`), round a
cycle. Nothing here moves a point: only the ids and the kinds are read and
written, so that the loops (`loops.set_curve`) keep their pins consistent
when points go."""

import numpy

# The kinds of `pin_kind`: none, or pinned (X); 1 is kept free.
NONE, X = 0, 2


def by_id(project):
    """Each control point of `project` by its id: (loop, index, control)."""
    found = {}
    for k, loop in enumerate(project.items):
        for n, control in enumerate(loop.controls):
            if control.id > 0:
                found[control.id] = (k, n, control)
    return found


def any_pin(project):
    for loop in project.items:
        if len(loop.controls):
            kinds = numpy.empty(len(loop.controls), numpy.int32)
            loop.controls.foreach_get("pin_kind", kinds)
            if kinds.any():
                return True
    return False


def unpin(control):
    control.pin_kind, control.pin_target = NONE, 0


def tidy(project, found=None):
    """Pins that name a point no longer there taken away: what `mend` could
    not keep."""
    found = by_id(project) if found is None else found
    for _, _, control in found.values():
        if control.pin_kind == NONE:
            continue
        target = found.get(control.pin_target)
        if control.pin_kind != X or target is None or control.pin_target == control.id:
            unpin(control)
        elif control.pin_kind == X and target[2].pin_kind != X:
            unpin(control)
    return found


def mend(project, order, gone):
    """The pins kept consistent when the control points `gone` (ids, of a
    loop whose points were `order`, ids in order) go: a cycle goes round
    them. `gone` maps each id to its (kind, target) before it went."""
    found = by_id(project)
    for _, _, control in found.values():
        if control.pin_kind == X and control.pin_target in gone:
            target = control.pin_target
            seen = set()
            while target in gone and target not in seen:
                seen.add(target)
                kind, after = gone[target]
                target = after if kind == X else 0
            if target in found and target != control.id:
                control.pin_target = target
            else:
                unpin(control)
    tidy(project)


def forget_loop(project, index):
    """The pins kept consistent before loop `index` of `project` is taken
    away."""
    loop = project.items[index]
    order = [control.id for control in loop.controls]
    gone = {control.id: (control.pin_kind, control.pin_target) for control in loop.controls}
    for control in loop.controls:
        unpin(control)
        control.id = 0
    if any(one > 0 for one in order):
        mend(project, order, gone)


def successor(control):
    return control.pin_target if control.pin_kind == X else control.id


def group_of(found, one):
    """The ids of the X cycle `one` is in (itself alone if none)."""
    group, at = [one], one
    while True:
        at = successor(found[at][2])
        if at == one or at not in found or at in group:
            return group
        group.append(at)


def groups(found):
    """The X cycles: lists of ids."""
    done, out = set(), []
    for one, (_, _, control) in found.items():
        if control.pin_kind == X and one not in done:
            group = group_of(found, one)
            done.update(group)
            out.append(group)
    return out


def tie(found, a, b):
    """The X cycles of the ids `a` and `b` made one: their successors
    swapped. Nothing if they are one already."""
    if b in group_of(found, a):
        return
    first, second = found[a][2], found[b][2]
    after_a, after_b = successor(first), successor(second)
    first.pin_kind, first.pin_target = X, after_b
    second.pin_kind, second.pin_target = X, after_a


def untie(found, one):
    """`one` taken out of its X cycle, the others kept round."""
    control = found[one][2]
    if control.pin_kind != X:
        return
    group = group_of(found, one)
    before = found[group[-1]][2]
    after = control.pin_target
    if after == group[-1] and len(group) == 2:
        unpin(before)
    else:
        before.pin_target = after
    unpin(control)
