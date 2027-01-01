"""The montage of a scene, out of Blender: the pictures of the screen and the
log of the mouse (`stage.py`) made into the video, with the cursor, its halo
and the keys drawn over them. Needs Pillow, numpy and ffmpeg."""

import json
import subprocess

import numpy
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# The arrow, from its tip, in pixels of the video: about twice the one of a desktop.
ARROW = ((0, 0), (0, 52), (12.5, 41), (21, 61), (31, 57), (22.5, 37.5), (39, 37.5))
# How much larger it is drawn before it is brought down, for clean edges.
FINE = 4
# The halo: its radius while a button is held, how far its ring goes, and for
# how long, in seconds.
HELD, RING, RING_TIME = 30.0, 58.0, 0.35
COLOURS = {"LEFTMOUSE": (255, 214, 64), "MIDDLEMOUSE": (64, 214, 255), "RIGHTMOUSE": (255, 120, 90)}
NAMES = {"MIDDLEMOUSE": "Middle button", "RIGHTMOUSE": "Right button"}


def arrow():
    """The cursor as an image, and where its tip is in it."""
    margin, size = 12, 84
    big = Image.new("RGBA", (size * FINE, size * FINE))
    points = [((x + margin) * FINE, (y + margin) * FINE) for x, y in ARROW]
    shadow = Image.new("L", big.size)
    ImageDraw.Draw(shadow).polygon([(x + 3 * FINE, y + 4 * FINE) for x, y in points], fill=150)
    big.putalpha(shadow.filter(ImageFilter.GaussianBlur(3.5 * FINE)))
    draw = ImageDraw.Draw(big)
    draw.line(points + points[:2], fill=(20, 20, 24, 255), width=7 * FINE, joint="curve")
    draw.polygon(points, fill=(255, 255, 255, 255))
    draw.line(points + points[:2], fill=(20, 20, 24, 255), width=int(2.5 * FINE), joint="curve")
    return big.resize((size, size), Image.LANCZOS), margin


def halo(colour, held, rings):
    """The halo round the tip: a disc while a button is held, and the `rings`
    (from 0, just pressed or let go, to 1, gone)."""
    half = int(RING) + 6
    big = Image.new("RGBA", (2 * half * FINE, 2 * half * FINE), (*colour, 0))
    draw, middle = ImageDraw.Draw(big), half * FINE
    if held:
        r = HELD * FINE
        draw.ellipse((middle - r, middle - r, middle + r, middle + r), fill=(*colour, 90), outline=(*colour, 230),
                     width=3 * FINE)
    for age in rings:
        r = (HELD + (RING - HELD) * (1.0 - (1.0 - age) ** 2)) * FINE
        draw.ellipse((middle - r, middle - r, middle + r, middle + r), outline=(*colour, int(230 * (1.0 - age))),
                     width=4 * FINE)
    return big.resize((2 * half, 2 * half), Image.LANCZOS), half


def tag(text):
    """A key, or a button that is not the left one, named beside the cursor."""
    font = ImageFont.load_default(34)
    left, top, right, bottom = font.getbbox(text)
    image = Image.new("RGBA", (right - left + 44, 58))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, image.width - 1, 57), 14, fill=(18, 20, 26, 235), outline=(255, 255, 255, 200), width=2)
    draw.text((22 - left, 29 - (top + bottom) / 2), text, font=font, fill=(255, 255, 255, 255))
    return image


def lay(picture, image, x, y):
    """`image` over `picture`, an array of rows of RGB, its corner at (x, y)."""
    height, width = picture.shape[:2]
    left, top, right, bottom = max(x, 0), max(y, 0), min(x + image.width, width), min(y + image.height, height)
    if left >= right or top >= bottom:
        return
    over = numpy.asarray(image)[top - y:bottom - y, left - x:right - x].astype(numpy.float32)
    alpha = over[:, :, 3:] / 255.0
    under = picture[top:bottom, left:right]
    under[:] = numpy.rint(under * (1.0 - alpha) + over[:, :, :3] * alpha).astype(numpy.uint8)


class Cursor:
    """What is drawn of the mouse, frame after frame of the video."""

    def __init__(self, fps, height):
        self.fps, self.height = fps, height
        self.image, self.tip = arrow()
        self.changes, self.before, self.tags = [], None, {}

    def draw(self, picture, now, frame):
        held, (x, y) = frame["held"], frame["mouse"]
        # Blender counts from the bottom left, the picture from the top left.
        y = self.height - 1 - y
        if held != self.before:
            self.changes.append((now, held or self.before))
            self.before = held
        self.changes = [(at, button) for at, button in self.changes if now - at < RING_TIME * self.fps]
        if held or self.changes:
            button = held or self.changes[-1][1]
            image, half = halo(COLOURS[button], held, [(now - at) / (RING_TIME * self.fps) for at, _ in self.changes])
            lay(picture, image, x - half, y - half)
        lay(picture, self.image, x - self.tip, y - self.tip)
        text = frame["label"] or NAMES.get(held)
        if text:
            image = self.tags.setdefault(text, tag(text))
            # On the left near the right edge, where the phone has its buttons.
            lay(picture, image, x + 46 if x + 46 + image.width < picture.shape[1] - 130 else x - 20 - image.width, y + 30)


def starts(report):
    """Where each picture starts in the video, in frames, and how long that is."""
    at = numpy.concatenate([[0], numpy.cumsum([frame["repeat"] for frame in report["frames"]])])
    return at[:-1], int(at[-1])


def assemble(folder, video):
    """Makes `video` from what the stage left in `folder`. Returns its length in
    seconds and its notes, each with its time."""
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    (width, height), fps = report["size"], report["fps"]
    reader = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(folder / "screen.mkv"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                              stdout=subprocess.PIPE)
    writer = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart",
         "-f", "mp4", str(video)], stdin=subprocess.PIPE)
    cursor, now = Cursor(fps, height), 0
    for frame in report["frames"]:
        read = reader.stdout.read(width * height * 3)
        if len(read) != width * height * 3:
            raise RuntimeError("the pictures of the screen end before the log of the mouse")
        for _ in range(frame["repeat"]):
            picture = numpy.frombuffer(read, numpy.uint8).reshape(height, width, 3).copy()
            cursor.draw(picture, now, frame)
            writer.stdin.write(picture)
            now += 1
    writer.stdin.close()
    reader.stdout.close()
    if writer.wait() or reader.wait():
        raise RuntimeError("ffmpeg could not write the video")
    at, count = starts(report)
    notes = [dict(note, start=float(at[note["frame"]]) / fps) for note in report["notes"]]
    return count / fps, notes


def probed(video):
    """What ffprobe says of the picture of `video`."""
    said = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", str(video)],
        check=True, capture_output=True, text=True).stdout
    said = json.loads(said)
    return {**said["streams"][0], "duration": float(said["format"]["duration"])}
