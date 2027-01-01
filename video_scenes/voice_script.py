"""The notes of a scene as a voice script: the text that the Blender add-on
Text Strip Voice reads with Import Script, each line in brackets a strip of
the sequencer, said by a voice. They tell the editor of the video what is on
the screen, and when.

The format has no times: the lines are laid one after the other, and only
`[pause 0.5]` moves them. Each line therefore starts with the silence that
brings it to its action, counted from how long the lines before it should take
to say (`seconds_of`): how long they do take is known once the voice is made.
The exact time of each note in the video is in the comment above it."""

import collections
import re

# How long the voice takes to say a line, in seconds: fitted on lines said by
# Text Strip Voice 2.38.0 (21 to 81 letters, 1.8 to 6.6 s), which it gives to
# within 15 %.
SECONDS_A_LINE, SECONDS_A_LETTER = 0.35, 0.0695
# What the script reads as markup, or as the name of a speaker.
MARKUP = re.compile(r"[\[\]{}|^:#\n]")
STYLE = "notes"

Script = collections.namedtuple("Script", "text late end")


def seconds_of(said):
    return SECONDS_A_LINE + SECONDS_A_LETTER * len(said)


def clock(seconds):
    minutes, seconds = divmod(round(seconds * 1000), 60_000)
    return f"{minutes:02d}:{seconds // 1000:02d}.{seconds % 1000:03d}"


def written(name, length, notes):
    """The script of the scene `name`, `length` seconds long, from its
    `notes` ({"start", "said", "details"}, in order): its text, by how many
    seconds each line starts late because those before it take too long, and
    when the last one should end."""
    lines = [f"# {name}: what the video shows, {clock(length)} long. Import it at the first frame of the video, with no gap.",
             f"{STYLE} {{ speaker: Heart }}", "", f"{STYLE}:"]
    late, at = [], 0.0
    ends = [note["start"] for note in notes[1:]] + [length]
    for note, end in zip(notes, ends):
        said = note["said"]
        if MARKUP.search(said):
            raise ValueError(f"the script would read part of this note as markup: {said!r}")
        silence = max(note["start"] - at, 0.0)
        late.append(max(at - note["start"], 0.0))
        at += silence + seconds_of(said)
        lines.append(f"# {clock(note['start'])} to {clock(end)}. {' '.join(note['details'].split())}")
        # Under a fiftieth of a second, no pause is heard.
        lines.append(f"[[pause {silence:.2f}] {said}]" if silence >= 0.02 else f"[{said}]")
    return Script("\n".join(lines) + "\n", late, at)
