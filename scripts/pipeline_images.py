"""Draws the five pictures of the pipeline that the dialog of Enable Remesh
Project shows beside its questions (blender/openclare/icons/pipeline_N.png):
the five stages of the engine, those that the answers of the step tune lit.
A Blender dialog draws no free graphics, so each picture is a PNG.

    python3 scripts/pipeline_images.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 256
SCALE = 4
BACK, CARD, EDGE, LIT_CARD, LIT_EDGE = "#0B1220", "#121B2D", "#22304A", "#0f2a2e", "#2DD4C4"
TEXT, DIM = "#EAF2F5", "#9AA8B8"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono{}.ttf"
STAGES = [
    ("Prepare", "analysis, sizing, refinement"),
    ("Field", "cross field, singularities"),
    ("Layout", "layout, parametrization"),
    ("Quantize", "quantization"),
    ("Mesh", "relaxation, fitting, extraction"),
]
# The stages lit at each step of the dialog: Shape, Use, Size, Guides, Pipeline.
LIT = [("Field", "Mesh"), ("Field", "Quantize"), ("Prepare", "Quantize"), ("Prepare", "Layout"), ()]


def draw(lit):
    big = SIZE * SCALE
    image = Image.new("RGB", (big, big), BACK)
    pen = ImageDraw.Draw(image)
    name_font = ImageFont.truetype(FONT.format("-Bold"), 17 * SCALE)
    words_font = ImageFont.truetype(FONT.format(""), 10 * SCALE)
    gap, edge = 6 * SCALE, 8 * SCALE
    height = (big - 2 * edge - 4 * gap) // 5
    for index, (name, words) in enumerate(STAGES):
        top = edge + index * (height + gap)
        on = name in lit
        pen.rounded_rectangle((edge, top, big - edge, top + height), radius=4 * SCALE,
                              fill=LIT_CARD if on else CARD, outline=LIT_EDGE if on else EDGE, width=SCALE)
        pen.text((edge + 8 * SCALE, top + 6 * SCALE), name, font=name_font, fill=LIT_EDGE if on else TEXT)
        pen.text((edge + 8 * SCALE, top + 28 * SCALE), words, font=words_font, fill=DIM)
        if index < 4:
            middle = big // 2
            pen.polygon([(middle - 4 * SCALE, top + height + 1 * SCALE), (middle + 4 * SCALE, top + height + 1 * SCALE),
                         (middle, top + height + gap - 1 * SCALE)], fill=DIM)
    return image.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    folder = Path(__file__).resolve().parent.parent / "blender" / "openclare" / "icons"
    for number, lit in enumerate(LIT, start=1):
        draw(lit).save(folder / f"pipeline_{number}.png", optimize=True)


if __name__ == "__main__":
    main()
