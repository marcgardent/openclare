#!/usr/bin/env python3
"""Write the page that remeshes in the browser (docs/WEB_REMESH.md) into a site
site/build.py has built with --try:

    python3 site/build.py --try
    python3 site/try_page.py target/wasm32-unknown-unknown/wasm/openclare_wasm.wasm

try.html and fr/try.html, with their modules (site/try), the engine and its
licences in a folder named after what they hold, so that a browser never
mixes two versions. The rest of the site is site/build.py's; this page takes
from it only the logo, the addresses of the pages and the add-on's version.
"""

import argparse
import hashlib
import html
import posixpath
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent
sys.path.insert(0, str(SITE))
import build  # noqa: E402
import wasm_licences  # noqa: E402  (scripts/, on the path build puts it on)

# The head of the page, its body being made by site/try/try.js.
WORDS = {
    "en": {
        "title": "Remesh in the browser",
        "description": "Drop a model, say how many vertices, and get the quad mesh. The model never leaves your machine.",
        "noscript": "This page needs JavaScript. The Blender add-on does not.",
    },
    "fr": {
        "title": "Remailler dans le navigateur",
        "description": "Déposez un modèle, dites combien de sommets, et prenez le maillage en quads. Le modèle ne quitte jamais votre machine.",
        "noscript": "Cette page a besoin de JavaScript. Le greffon Blender, non.",
    },
}


def write(out, engine):
    """The two pages and their folder in `out`; the folder's name."""
    page_path = build.Site.page_path
    template = build.read(SITE / "try/page.html")
    symbols = re.search(r'<svg class="symbols".*?</svg>', build.read(SITE / "template.html"), re.S).group(0)
    files = {path.name: path.read_bytes() for path in sorted((SITE / "try").iterdir()) if path.suffix in (".js", ".css")}
    files["engine.js"] = (build.ROOT / "crates/openclare-wasm/node/engine.mjs").read_bytes()
    files["openclare.wasm"] = Path(engine).read_bytes()
    files |= wasm_licences.files()
    digest = hashlib.sha256(b"".join(name.encode() + data for name, data in files.items())).hexdigest()[:10]
    folder = f"assets/try-{digest}"
    (out / folder).mkdir()
    for name, data in files.items():
        (out / folder / name).write_bytes(data)
    for language in build.LANGUAGES:
        page = page_path("try", language)
        here = posixpath.dirname(page) or "."
        other = "fr" if language == "en" else "en"
        root = posixpath.relpath(".", here)
        values = {
            **WORDS[language],
            "lang": language,
            "other": other,
            "other_href": posixpath.relpath(page_path("try", other), here),
            "root": "" if root == "." else root + "/",
            "folder": folder,
            "home": posixpath.relpath(page_path("index", language), here),
            "version": build.addon_version(),
            "source": f"{build.REPOSITORY}/tree/{build.source_commit()}",
            "addon": posixpath.relpath(page_path("get", language), here),
            "issues": f"{build.REPOSITORY}/issues/new",
        }
        output = re.sub(r"\{(\w+)\}", lambda m: html.escape(values[m.group(1)]), template.replace("{symbols}", "\0"))
        # The logo, the same symbol as the other pages (site/template.html).
        output = output.replace("\0", symbols)
        (out / page).write_text(output, encoding="utf-8")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("engine", metavar="WASM", help="the engine in WebAssembly (openclare-wasm)")
    parser.add_argument("--out", default=str(SITE / "_build"), help="the site built by site/build.py --try (default: site/_build)")
    arguments = parser.parse_args()
    out = Path(arguments.out)
    if not (out / "index.html").exists():
        raise SystemExit(f"{out}: no site there; run python3 site/build.py --try first")
    folder = write(out, arguments.engine)
    print(f"written: try.html, fr/try.html and {folder}")


if __name__ == "__main__":
    main()
