"""Where a run of Remesh to Quads is, as the diagram drawn over the 3D
viewport shows it while the run goes: the stages as gauges joined by
arrows that carry what passes from one to the next, the loop of the
quantization over its searches, and the loop of the two passes (the
draft, then the run that closes the loops).

`Progress` is told what the engine tells (its stages, and what they
counted: "tris", 30164) and says where the run is; `diagram` lays that out as
shapes and text, in pixels from the top left of the diagram at a UI scale
of 1. Nothing here draws: `watching` does. Nothing here needs Blender
either, so that the layout is tested without a GPU."""

import math
import re

#: The gauges, each with the stages of the engine it stands for.
GAUGES = (
    ("Prepare", ("analysis", "preprocessing", "sizing", "refinement")),
    ("Field", ("cross field", "singularities")),
    ("Layout", ("layout", "parametrization")),
    ("Quantize", ("quantization",)),
    ("Mesh", ("meshing", "relaxation", "fitting", "extraction")),
)
QUANTIZE = 3
#: What passes on the arrow out of each gauge: the counts of the engine.
ARROWS = ("tris", "poles", "rects", "lengths", "quads")
SEARCHES, AT_ONCE = "searches", "searches at once"
#: The searches of the quantization when it closes the loops: the plain
#: one, the ways of closing (`CLOSE_WAYS` in the engine), and the other
#: draws (`OTHER_DRAWS`). The engine tells how many in all ("quantization
#: 1/21"); the ways are those that are not the plain one or a draw.
DRAWS = 12
ALL_SEARCHES = 1 + 8 + DRAWS

PIECE = re.compile(r"piece (\d+) of (\d+): (.*)$")
STEP = re.compile(r"quantization (\d+)/(\d+)$")


def gauge_of(stage):
    """The gauge a stage of the engine stands under, or None."""
    for index, (_, stages) in enumerate(GAUGES):
        if any(stage == name or stage.startswith(name + " ") for name in stages):
            return index
    return None


class Piece:
    """Where one piece of the model is: the gauge it is at (-1 before the
    first), what it counted, and how many searches it has in all."""

    def __init__(self):
        self.at, self.counts, self.searches = -1, {}, 0


class Progress:
    """Where a run is, told line by line as the engine tells it. `passes`
    is 2 when a draft comes first, the stages then told again from the
    start by the run that closes the loops (`next_pass`)."""

    def __init__(self, now, passes=1):
        self.started, self.passes, self.passing = now, passes, 1
        self.finished = None
        self.reset(now)

    def reset(self, now):
        self.pieces, self.piece_count, self.latest = {}, 1, None
        self.began, self.ended = [None] * len(GAUGES), [None] * len(GAUGES)

    @property
    def drafting(self):
        return self.passes == 2 and self.passing == 1

    def next_pass(self, now):
        """The draft is in: the run that closes the loops starts over."""
        self.passing = min(self.passing + 1, self.passes)
        self.reset(now)

    def finish(self, now):
        """The run has made its mesh: every gauge done, the clock stopped."""
        self.finished = now
        for index, began in enumerate(self.began):
            if began is not None and self.ended[index] is None:
                self.ended[index] = now

    def told(self, line, now):
        """Takes in a stage the engine began ("piece 2 of 3: layout")."""
        key, state, rest = self.piece(line)
        gauge = gauge_of(rest)
        if gauge is None:
            return
        step = STEP.match(rest)
        if step:
            state.searches = int(step[2])
        if gauge < state.at:
            # Done again (a retry): what follows will be told again.
            state.counts = {name: value for name, value in state.counts.items()
                            if name not in ARROWS[gauge:] and name not in (SEARCHES, AT_ONCE)}
        state.at, self.latest = gauge, key
        if self.began[gauge] is None:
            self.began[gauge] = now
        self.ended[gauge] = None
        for earlier in range(gauge):
            if self.began[earlier] is not None and self.ended[earlier] is None and self.state(earlier) == "done":
                self.ended[earlier] = now

    def counted(self, what, value):
        """Takes in what a stage counted ("piece 2 of 3: rects", 412)."""
        _, state, name = self.piece(what)
        state.counts[name] = value

    def piece(self, line):
        """The piece a line of the engine is of (its index and where it is),
        and the rest of the line."""
        key, rest = 0, line
        piece = PIECE.match(line)
        if piece:
            key, self.piece_count, rest = int(piece[1]) - 1, int(piece[2]), piece[3]
        return key, self.pieces.setdefault(key, Piece()), rest

    def state(self, gauge):
        """"done", "run" or "wait"."""
        if self.finished is not None:
            return "done"
        heard = list(self.pieces.values())
        if any(piece.at == gauge for piece in heard):
            return "run"
        if len(heard) >= self.piece_count and heard and all(piece.at > gauge for piece in heard):
            return "done"
        return "wait"

    def count(self, name):
        """What the pieces counted of `name`, all told: None before any did."""
        values = [piece.counts[name] for piece in self.pieces.values() if name in piece.counts]
        return sum(values) if values else None

    def searching(self):
        """The piece whose searches are shown: the last heard of among those
        quantizing, else the last heard of."""
        quantizing = [key for key, piece in self.pieces.items() if piece.at == QUANTIZE]
        key = self.latest if self.latest in quantizing or not quantizing else quantizing[-1]
        return self.pieces.get(key)

    def cells(self):
        """The searches of the quantization, one state each ("done", "run",
        "wait", "skip", or "off": not searched in a draft); the first
        running, and how many in all."""
        piece = self.searching()
        if self.drafting:
            done = piece is not None and piece.at > QUANTIZE or self.finished is not None
            first = "done" if done else ("run" if self.state(QUANTIZE) == "run" else "wait")
            return [first] + ["off"] * (ALL_SEARCHES - 1), 1, 1
        total = piece.searches if piece is not None and piece.searches else ALL_SEARCHES
        ended = piece.counts.get(SEARCHES, 0) if piece is not None else 0
        at_once = max(piece.counts.get(AT_ONCE, 1) if piece is not None else 1, 1)
        state = "done" if self.finished is not None else self.state(QUANTIZE)
        cells = []
        for number in range(1, total + 1):
            if number <= ended:
                cells.append("done")
            elif state == "done":
                cells.append("skip")
            elif state == "run" and number <= ended + at_once:
                cells.append("run")
            else:
                cells.append("wait")
        return cells, min(ended + 1, total), total

    def groups(self, total):
        """How the searches split: the plain one, the ways, the draws (no
        way where the plain lengths leave the structure broken)."""
        draws = min(DRAWS, max(total - 1, 0))
        return [1, max(total - 1 - draws, 0), draws]

    def seconds(self, gauge, now):
        began = self.began[gauge]
        if began is None:
            return None
        return (self.ended[gauge] if self.ended[gauge] is not None else now) - began


# Colours, as (r, g, b, a): one accent for what runs now, greys for the
# rest. The same as the mockup Marc validated.
def rgba(hex_colour, alpha=1.0):
    value = int(hex_colour.lstrip("#"), 16)
    return ((value >> 16 & 255) / 255, (value >> 8 & 255) / 255, (value & 255) / 255, alpha)


ACCENT = rgba("#f5a524")
DONE = rgba("#666c73")
WAIT = rgba("#4b5056")
TEXT_HI = rgba("#f2f3f4")
TEXT_MID = rgba("#b9bec4")
TEXT_LO = rgba("#8b9198")
LINE = rgba("#80868d")
PANEL = (18 / 255, 19 / 255, 21 / 255, 0.80)
FAINT = (1.0, 1.0, 1.0, 0.03)

# The layout, in pixels at a UI scale of 1, from the top left.
WIDTH, HEIGHT = 578, 110
X0, GAP = 34, 44
BOX_Y, BOX_H = 38, 18
MID = BOX_Y + BOX_H / 2
NAME_Y, SUB_Y, LANE_Y = 73, 84, 98
WIDTHS = (50, 50, 50, 118, 50)
CELL, CELL_GAP, GROUP_GAP, PAD = 4, 1, 5, 3
XS = tuple(X0 + sum(WIDTHS[:index]) + index * GAP for index in range(len(WIDTHS)))
END = XS[-1] + WIDTHS[-1]
TURN = END + 36
SMALL, NORMAL, NAME, BIG = 9.5, 11, 10.5, 13


def duration(seconds):
    if seconds < 10:
        return f"{seconds:.1f} s"
    if seconds < 60:
        return f"{seconds:.0f} s"
    return clock(seconds)


def clock(seconds):
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02}"


def thousands(value):
    return f"{value / 1000:.1f}k" if value >= 10000 else f"{value:,}"


def diagram(progress, now):
    """What to draw, in order: ("rect", x, y, w, h, colour) filled,
    ("frame", x, y, w, h, colour) outlined, ("lines", points, colour) a
    polyline, ("head", x, y, angle, colour) an arrowhead pointing at
    `angle` (radians, y down), ("curve", p0, p1, p2, p3, colour, dashed)
    a cubic Bézier, and ("text", x, y, runs, anchor) a line of
    text at its baseline, `runs` being (text, size, colour) pieces one after
    the other and `anchor` "start", "middle" or "end"."""
    shapes = [("rect", 0, 0, WIDTH, HEIGHT, PANEL)]
    title = "Remesh to Quads"
    if progress.piece_count > 1:
        title += f" · {progress.piece_count} pieces"
    shapes.append(("text", X0, 21, [(title, SMALL, TEXT_LO)], "start"))
    ended = now if progress.finished is None else progress.finished
    shapes.append(("text", TURN, 21, [(clock(ended - progress.started), NORMAL, TEXT_MID)], "end"))
    shapes += lane(progress)
    for gauge, (name, _) in enumerate(GAUGES):
        state = "done" if progress.finished is not None else progress.state(gauge)
        shapes += quantize(progress, now) if gauge == QUANTIZE else bar(gauge, state, now)
        colour = {"run": TEXT_HI, "done": TEXT_MID}.get(state, TEXT_LO)
        runs = [(name, NAME, colour)]
        seconds = progress.seconds(gauge, now)
        if seconds is not None and state != "wait":
            runs.append(("  " + duration(seconds), SMALL, TEXT_LO))
        shapes.append(("text", XS[gauge], NAME_Y, runs, "start"))
        shapes += arrow(gauge, progress.count(ARROWS[gauge]))
    return shapes


def lane(progress):
    """The loop of the passes: out of Mesh, down, back left, up into
    Prepare. With a single pass, the stub out of Mesh alone."""
    shapes = [("lines", [(END + 3, MID), (TURN, MID)], LINE)]
    if progress.passes < 2:
        return shapes
    if progress.finished is not None:
        label = [(f"✓ {progress.passes} / {progress.passes}", NORMAL, TEXT_MID), ("  passes", SMALL, TEXT_LO)]
    else:
        said = "draft" if progress.drafting else "closing the loops"
        label = [(f"Pass {progress.passing} / {progress.passes}", NORMAL, TEXT_HI), ("  " + said, SMALL, TEXT_LO)]
    left = X0 + 8
    width = sum(len(text) * size * 0.52 for text, size, _ in label)
    shapes.append(("lines", [(TURN, MID), (TURN, LANE_Y), (left + width + 8, LANE_Y)], LINE))
    shapes.append(("lines", [(left - 6, LANE_Y), (16, LANE_Y), (16, MID), (X0 - 4, MID)], LINE))
    shapes.append(("head", X0 - 3, MID, 0.0, LINE))
    shapes.append(("text", left, LANE_Y + 4, label, "start"))
    return shapes


def bar(gauge, state, now):
    """A gauge with no count: full when done, a band running along it while
    it runs, empty while it waits."""
    x, w = XS[gauge], WIDTHS[gauge]
    if state == "done":
        return [("rect", x, BOX_Y, w, BOX_H, DONE)]
    if state == "run":
        band = w / 3
        start = x - band + (now * 60.0) % (w + band)
        a, b = max(start, x), min(start + band, x + w)
        shapes = [("rect", x, BOX_Y, w, BOX_H, ACCENT[:3] + (0.35,))]
        if b > a:
            shapes.append(("rect", a, BOX_Y, b - a, BOX_H, ACCENT))
        return shapes + [("frame", x, BOX_Y, w, BOX_H, ACCENT)]
    return [("rect", x, BOX_Y, w, BOX_H, FAINT), ("frame", x, BOX_Y, w, BOX_H, WAIT)]


def cell_xs(groups):
    """x of each cell of the Quantize gauge, and the span of each group."""
    x, xs, spans = XS[QUANTIZE] + PAD, [], []
    for count in groups:
        if count == 0:
            spans.append((x, x))
            continue
        start = x
        for _ in range(count):
            xs.append(x)
            x += CELL + CELL_GAP
        spans.append((start, x - CELL_GAP))
        x += GROUP_GAP - CELL_GAP
    return xs, spans


def quantize(progress, now):
    """The Quantize gauge, a cell per search, with its loop above it and
    what its cells are below."""
    cells, first, total = progress.cells()
    state = "done" if progress.finished is not None else progress.state(QUANTIZE)
    x, w = XS[QUANTIZE], WIDTHS[QUANTIZE]
    border = {"run": ACCENT, "done": DONE}.get(state, WAIT)
    shapes = [("rect", x, BOX_Y, w, BOX_H, FAINT), ("frame", x, BOX_Y, w, BOX_H, border)]
    drafting = progress.drafting
    groups = [1, 8, DRAWS] if drafting else progress.groups(total)
    xs, spans = cell_xs(groups)
    y, h = BOX_Y + PAD, BOX_H - 2 * PAD
    pulse = 0.35 + 0.65 * (0.5 + 0.5 * math.cos(2 * math.pi * now / 1.2))
    for cx, cell in zip(xs, cells):
        if cell == "done":
            shapes.append(("rect", cx, y, CELL, h, DONE))
        elif cell == "run":
            shapes.append(("rect", cx, y, CELL, h, ACCENT[:3] + (pulse,)))
        elif cell == "skip":
            shapes.append(("rect", cx, y, CELL, h, WAIT[:3] + (0.45,)))
        elif cell == "off":
            shapes.append(("frame", cx, y, CELL, h, WAIT[:3] + (0.45,)))
        else:
            shapes.append(("frame", cx, y, CELL, h, WAIT))

    # What the cells are.
    if drafting:
        shapes.append(("text", spans[0][0], SUB_Y, [("1 search: loops left open", SMALL, TEXT_LO)], "start"))
    else:
        skipped = state == "done" and "skip" in cells
        names = ["", f"{groups[1]} ways", "skipped" if skipped else f"{groups[2]} draws"]
        for (a, b), name, count in zip(spans, names, groups):
            if name and count:
                shapes.append(("text", (a + b) / 2, SUB_Y, [(name, SMALL, TEXT_LO)], "middle"))

    # The loop over the searches, and how far round it is.
    a, b, top = x + 8, x + w - 8, BOX_Y - 15
    live = state == "run" and not drafting
    colour = ACCENT if live else (WAIT if drafting else LINE)
    shapes.append(("curve", (b, BOX_Y - 2), (b, top), (a, top), (a, BOX_Y - 4), colour, drafting))
    shapes.append(("head", a, BOX_Y - 3, math.pi / 2, colour))
    if drafting:
        label = [("1", NORMAL, TEXT_MID), ("  search", SMALL, TEXT_LO)]
    elif state == "done":
        ended = cells.count("done")
        label = [(f"✓ {ended}/{total}", NORMAL, TEXT_MID), ("  searches", SMALL, TEXT_LO)]
    elif live:
        label = [(f"{first}/{total}", BIG, ACCENT), ("  searches", SMALL, TEXT_LO)]
    else:
        label = [(f"{total}", NORMAL, TEXT_LO), ("  searches", SMALL, TEXT_LO)]
    shapes.append(("text", (a + b) / 2, top - 1, label, "middle"))
    return shapes


def arrow(gauge, count):
    """The arrow out of a gauge, with what passed on it once counted. The
    last one is the stub the loop of the passes leaves by."""
    shapes = []
    last = gauge == len(GAUGES) - 1
    right = TURN if last else XS[gauge + 1]
    if not last:
        x1, x2 = XS[gauge] + WIDTHS[gauge] + 3, right - 4
        colour = LINE if count is not None else WAIT
        shapes.append(("lines", [(x1, MID), (x2, MID)], colour))
        shapes.append(("head", x2 + 1, MID, 0.0, colour))
    if count is not None:
        cx = (XS[gauge] + WIDTHS[gauge] + right) / 2
        shapes.append(("text", cx, MID - 6, [(thousands(count), NORMAL, TEXT_HI if last else TEXT_MID)], "middle"))
        shapes.append(("text", cx, MID + 13, [(ARROWS[gauge], SMALL, TEXT_LO)], "middle"))
    return shapes
