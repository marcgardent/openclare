#!/usr/bin/env python3
"""Plays a scene: an end-to-end test of the add-on, and its vertical video.

    python3 video_scenes/run.py draw_a_loop

Blender runs in a hidden screen of 1080x1920 (scripts/blender-hidden.sh), framed
by scripts/video_vertical.py as scripts/video-vertical.sh does, on a copy of the
scene's file, in a profile made anew for the run with the add-on built from this
clone. The scene passes when all it checks holds: dist/scenes then has
<scene>.mp4 and <scene>.txt, the notes for the editor as a voice script. When it
fails, the exit code is 1 and neither is there; the screen as it was recorded
stays in dist/scenes/work/<scene>."""

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "dist" / "scenes"
WIDTH, HEIGHT = 1080, 1920
# The shortest and the longest video wanted, in seconds.
SHORTEST, LONGEST = 20.0, 40.0
# A Blender that hangs is ended after this many seconds.
TIMEOUT = 1200


def scenes():
    """The scenes there are: the modules here that have a `play`."""
    return sorted(file.stem for file in HERE.glob("*.py") if "\ndef play(stage):" in file.read_text(encoding="utf-8"))


def profile(folder):
    """A Blender profile with the add-on of this clone, and nothing else."""
    subprocess.run(["cargo", "build", "-q", "--release", "-p", "openclare-capi"], cwd=ROOT, check=True)
    addon = folder / "extensions" / "user_default" / "openclare"
    shutil.copytree(ROOT / "blender" / "openclare", addon, ignore=shutil.ignore_patterns("lib", "__pycache__"))
    (addon / "lib").mkdir()
    shutil.copy2(ROOT / "target" / "release" / "libopenclare_capi.so", addon / "lib")
    (folder / "config").mkdir()
    return folder


def played(name, work):
    """Blender plays the scene `name` in `work`. Returns its report."""
    screen = work / "screen"
    screen.mkdir()
    shutil.copy2(ROOT / "assets" / "demo.blend", work / "scene.blend")
    command = [
        ROOT / "scripts" / "blender-hidden.sh", "--enable-event-simulate", "--window-geometry", "0", "0", str(WIDTH), str(HEIGHT),
        work / "scene.blend", "--python", ROOT / "scripts" / "video_vertical.py", "--python", HERE / "in_blender.py", "--",
        name, work, screen / "Xvfb_screen0",
    ]
    environment = dict(os.environ, BLENDER_USER_RESOURCES=str(profile(work / "profile")), HIDDEN_SCREEN=f"{WIDTH}x{HEIGHT}x24",
                       HIDDEN_FRAMEBUFFER=str(screen), PYTHONDONTWRITEBYTECODE="1", VIDEO_UI="1.5")
    with open(work / "blender.log", "w", encoding="utf-8") as log:
        subprocess.run([str(part) for part in command], env=environment, stdout=log, stderr=subprocess.STDOUT, timeout=TIMEOUT)
    report = work / "report.json"
    if not report.exists():
        return {"failed": "Blender ended before the scene did"}
    return json.loads(report.read_text(encoding="utf-8"))


def published(name, work):
    """Makes the video and its voice script in `work`, and checks both. Returns
    what is wrong, or None."""
    import montage
    import voice_script

    length, notes = montage.assemble(work, work / "video.mp4")
    found = montage.probed(work / "video.mp4")
    wanted = {"codec_name": "h264", "pix_fmt": "yuv420p", "width": WIDTH, "height": HEIGHT, "r_frame_rate": "60/1"}
    wrong = {key: found[key] for key, value in wanted.items() if found[key] != value}
    if wrong or abs(found["duration"] - length) > 0.05:
        return f"the video is not as wanted: {wrong or found['duration']}"
    if not SHORTEST <= length <= LONGEST:
        return f"the video lasts {length:.1f} s, not {SHORTEST:.0f} to {LONGEST:.0f}"
    script = voice_script.written(name, length, notes)
    for note, late in zip(notes, script.late):
        if late > 0.0:
            print(f"  note said {late:.1f} s late, the lines before it are too long: {note['said']}")
    if script.end > length:
        return f"the last note would end at {script.end:.1f} s, after the video ({length:.1f} s)"
    (work / "notes.txt").write_text(script.text, encoding="utf-8")
    print(f"  video: {length:.1f} s, {len(notes)} notes")
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scene", choices=scenes())
    name = parser.parse_args().scene
    work, video, notes = OUT / "work" / name, OUT / f"{name}.mp4", OUT / f"{name}.txt"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    # Those of an earlier run say nothing of this one.
    for old in (video, notes):
        old.unlink(missing_ok=True)
    report = played(name, work)
    for fact, value in report.get("facts", {}).items():
        print(f"  {fact}: {value:.4g}")
    failed = report["failed"] or published(name, work)
    if failed:
        print(f"FAIL {name}: {failed}\n  no video made; see {work}/blender.log and screen.mkv")
        return 1
    os.replace(work / "video.mp4", video)
    os.replace(work / "notes.txt", notes)
    print(f"PASS {name}\n  {video}\n  {notes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
