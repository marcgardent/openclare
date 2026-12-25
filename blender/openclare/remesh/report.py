"""What the engine says of a run, its report, and what the add-on says of
it: in the Info log as the run ends, on the panel of the result after."""

import re

from ..base import keys


# The custom property of a result where what the engine said of it is kept.
REPORT = keys.REPORT


# What the engine said of the last run of the operator, name by name: for a
# script that drives the add-on. Empty until a run ends well.
last_report = {}


def said_of(error, names):
    """What the user is told of `error`, a run that gave no mesh: a locked
    curve that could not be held is named, from `names`, those of the curves
    given, in order."""
    curves = getattr(error, "curves", ())
    if not curves:
        return str(error)
    named = [names[k] if k < len(names) else f"curve {k + 1}" for k in curves]
    them = "it" if len(named) == 1 else "them"
    return (
        f"{', '.join(named)} could not be followed ({error.cause}). Set Follow to Loose on {them} in the Curve panel "
        f"to let the quads go their way there, or draw {them} elsewhere"
    )


def worth_a_line(message):
    """Whether a stage goes to the Info log as well as to the status bar. The
    stages of a model in a few pieces all do; of hundreds of pieces, only
    the start of one piece now and then, not to flood the log."""
    piece = re.match(r"piece (\d+) of (\d+): (.*)", message)
    if piece is None:
        return True
    index, count, stage = int(piece[1]), int(piece[2]), piece[3]
    if count <= 5:
        return True
    return stage == "preprocessing" and (index - 1) % max(count // 20, 1) == 0


# A result with fewer quads than this share of those asked for is said to fall
# short: the engine keeps to the number within a few per cent otherwise.
SHORT_OF = 0.75


def count(told, key):
    """The whole number `told` gives under `key`: 0 when it gives none."""
    return int(told.get(key, 0))


def amount(told, key):
    """The number `told` gives under `key`: 0 when it gives none."""
    return float(told.get(key, 0.0))


def of_triangles(told):
    """Whether what the engine said is of a result of triangles."""
    return count(told, "quads") == 0 and count(told, "faces") > 0 and "merged_faces" not in told


def made_of(told):
    """How many faces a result has, and of what: "1200 quads"."""
    if of_triangles(told):
        return f"{told.get('faces', '?')} triangles"
    if "merged_faces" in told:
        return f"{told.get('faces', '?')} faces, {told.get('merged_faces')} on flat parts"
    return f"{told.get('quads', '?')} quads"


def falls_short(told):
    """What to say of a result with far fewer faces than were asked for, or
    nothing."""
    if "merged_faces" in told:
        # The flat parts take few faces or none: fewer than asked is the aim.
        return ""
    kind = "triangles" if of_triangles(told) else "quads"
    asked, made = count(told, "quads_asked"), count(told, "faces" if kind == "triangles" else "quads")
    if asked and made < SHORT_OF * asked:
        return f"only {made} {kind} of the {asked} asked for: part of the object could not be meshed as asked"
    return ""


def counted(key, sentence):
    """A clause of what is said of a run: `sentence`, with the count of `key`
    in it, when the report counts any; None otherwise."""
    def clause(told):
        found = count(told, key)
        return sentence.format(found) if found else None
    return clause


def materials(told):
    return f", {told['materials']} materials" if "materials" in told else None


def along_curves(told):
    said = f", {count(told, 'guide_edges') + count(told, 'sharp_curve_edges')} edges along the curves"
    if told.get("guide_gaps", "0") != "0":
        said += f" ({told['guide_gaps']} breaks)"
    return said


def mended(told):
    """Said, because the result then has borders the object did not show."""
    welded, apart = count(told, "welded_vertices"), count(told, "edges_taken_apart")
    if not (welded or apart):
        return None
    return (
        f"; the mesh had defects and was mended ({welded} vertices welded along torn borders"
        f", {apart} edges with more than two faces taken apart)"
    )


def thin_parts(told):
    thin = count(told, "thin_pieces")
    if not thin:
        return None
    return f"; {count(told, 'quads_for_thin_pieces')} of them moved to {thin} thin part(s), to keep their shape"


def called_for(told):
    wanted, below = amount(told, "quads_wanted"), amount(told, "below_smallest")
    if not wanted > 0.0:
        return None
    said = f"; the shape called for {wanted:.0f}"
    if below >= 0.005:
        said += f", and {100.0 * below:.0f} % of it for quads smaller than the smallest"
    return said


def missing_pieces(told):
    failed = count(told, "pieces_failed")
    return f"; {failed} of {told.get('pieces', '?')} pieces could not be meshed and are missing" if failed else None


def short(told):
    said = falls_short(told)
    return f"; {said}" if said else None


def poles_answered(told):
    placed = count(told, "poles_placed")
    return f"; {count(told, 'poles_answered')} of the {placed} poles placed by hand" if placed else None


# What is said of a run after its faces, its materials and its curves, in
# this order.
RUN_CLAUSES = (
    mended,
    thin_parts,
    called_for,
    counted("pieces_boxed", "; {} part(s) smaller than a quad could not be meshed and are boxes"),
    counted("pieces_through_fallback", "; {} piece(s) meshed by the plainer method, with more irregular vertices"),
    counted("guides_let_go", "; hard edges or lines let go on {} piece(s), which could not be meshed with them"),
    counted("turned_over", "; {} quad(s) next to a curve are turned over"),
    counted("off_the_plane", "; the line on the plane of symmetry was let go, and the halves meet across their quads"),
    missing_pieces,
    short,
    poles_answered,
    counted("crossing_faces", "; {} triangles cut through another one: mend them before printing"),
)


def warns(told):
    """Whether what is said of a run is a warning: the result lacks part of
    the object, or is far from what was asked."""
    return bool(
        count(told, "pieces_failed") or falls_short(told) or count(told, "off_the_plane")
        or count(told, "crossing_faces")
    )


def said_of_run(told, guided):
    """What the Info log says of a run that made a mesh, `told` its report,
    `guided` when it followed loops; and whether it is a warning."""
    clauses = (materials, *((along_curves,) if guided else ()), *RUN_CLAUSES)
    said = f"openclare: {made_of(told)} in {amount(told, 'seconds'):.1f} s"
    said += "".join(filter(None, (clause(told) for clause in clauses)))
    return said, warns(told)


def line(clause, icon):
    """`clause` as a line of the panel of a result, with its `icon`."""
    def drawn(told):
        said = clause(told)
        return None if said is None else (said, icon)
    return drawn


def by_decimate(told):
    return "By Blender's Decimate (Collapse)" if told.get("method") == "decimate" else None


def a_draft(told):
    return "Draft: its loops are not closed" if told.get("draft") else None


def hurried(told):
    return "Stopped early: the curves closed so far are kept" if told.get("hurried") == "1" else None


def shape_called_for(told):
    wanted = amount(told, "quads_wanted")
    return f"The shape called for {wanted:,.0f}".replace(",", " ") if wanted > 0.0 else None


def coarser(told):
    if amount(told, "quads_wanted") > 0.0 and amount(told, "below_smallest") >= 0.005:
        return f"{100.0 * amount(told, 'below_smallest'):.0f} % coarser than its shape asks"
    return None


def pieces_lost(told):
    failed = count(told, "pieces_failed")
    return f"{failed} of {told.get('pieces', '?')} pieces could not be meshed" if failed else None


def too_few(told):
    return f"Only {told.get('quads')} of the {told.get('quads_asked')} quads asked for" if falls_short(told) else None


def mended_briefly(told):
    welded, apart = count(told, "welded_vertices"), count(told, "edges_taken_apart")
    return f"Mended: {welded} vertices welded, {apart} edges taken apart" if welded or apart else None


# What the panel of a result says after its faces, in this order.
LINES = (
    line(by_decimate, "MOD_DECIM"),
    line(a_draft, "INFO"),
    line(hurried, "INFO"),
    line(counted("crossing_faces", "{} triangles cut through another one"), "ERROR"),
    line(shape_called_for, "INFO"),
    line(coarser, "ERROR"),
    line(pieces_lost, "ERROR"),
    line(too_few, "ERROR"),
    line(counted("pieces_boxed", "{} part(s) smaller than a quad are boxes"), "ERROR"),
    line(counted("pieces_through_fallback", "{} piece(s) by the plainer method"), "INFO"),
    line(counted("guides_let_go", "Hard edges let go on {} piece(s)"), "INFO"),
    line(counted("turned_over", "{} quad(s) next to a curve turned over"), "ERROR"),
    line(counted("off_the_plane", "The halves meet across their quads"), "ERROR"),
    line(mended_briefly, "ERROR"),
)


def report_lines(told):
    """What the panel of a result says of how it was made: lines of text,
    each with its icon."""
    told = {key: told[key] for key in told.keys()}
    first = (f"{made_of(told)} in {amount(told, 'seconds'):.1f} s", "MESH_GRID")
    return [first, *filter(None, (drawn(told) for drawn in LINES))]
