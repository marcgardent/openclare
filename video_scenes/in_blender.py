"""Run by video_scenes/run.py inside Blender, after scripts/video_vertical.py:
plays the scene named after `--`."""

import importlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stage  # noqa: E402

name, folder, framebuffer = sys.argv[sys.argv.index("--") + 1:]
stage.perform(importlib.import_module(name), pathlib.Path(folder), framebuffer)
