#!/usr/bin/env python3
"""The licences of what the WebAssembly module of the website is made of:

    python3 scripts/wasm_licences.py <folder>

writes `licences.txt` there, with the text of openclare's own licence, of
every crate compiled into crates/openclare-wasm (as Cargo.lock has it, its
features and its target counted) and of three.js, which the page serves
beside it; and `rust-library.html`, the notices of the Rust standard library
as the toolchain gives them. site/build.py calls it with the page. A crate
whose licence text is found nowhere stops it: none is left out in silence.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = "wasm32-unknown-unknown"

# Crates published without the text their licence asks for: the copyright
# line of the LICENSE in their repository, read on 1 December 2026. The
# licence itself is what their Cargo.toml says, MIT for all.
UPSTREAM = {
    "equator": ("Copyright (c) 2023 sarah", "https://github.com/sarah-ek/equator"),
    "faer": ("Copyright (c) 2026 sarah quiñones el kazdadi", "https://codeberg.org/sarah-quinones/faer"),
    "faer-traits": ("Copyright (c) 2026 sarah quiñones el kazdadi", "https://codeberg.org/sarah-quinones/faer"),
    "nano-gemm": ("Copyright (c) 2024 sarah el kazdadi", "https://github.com/sarah-ek/nano-gemm"),
    "nano-gemm-c32": ("Copyright (c) 2024 sarah el kazdadi", "https://github.com/sarah-ek/nano-gemm"),
    "nano-gemm-c64": ("Copyright (c) 2024 sarah el kazdadi", "https://github.com/sarah-ek/nano-gemm"),
    "nano-gemm-core": ("Copyright (c) 2024 sarah el kazdadi", "https://github.com/sarah-ek/nano-gemm"),
    "nano-gemm-f32": ("Copyright (c) 2024 sarah el kazdadi", "https://github.com/sarah-ek/nano-gemm"),
    "nano-gemm-f64": ("Copyright (c) 2024 sarah el kazdadi", "https://github.com/sarah-ek/nano-gemm"),
    "pulp-wasm-simd-flag": ("Copyright (c) 2021 sarah", "https://github.com/sarah-quinones/pulp"),
}
MIT = """MIT License

{copyright}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def run(*command):
    return subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True).stdout


def crates():
    """(name, version, licence) of every crate compiled into the module. The
    crates that only write code at compile time (proc-macro), and what they
    alone use, are not in it."""
    tree = run("cargo", "tree", "--locked", "-p", "openclare-wasm", "--target", TARGET, "--edges", "normal",
               "--prefix", "depth", "--no-dedupe", "--format", "|{p}|{l}")  # fmt: skip
    found, outside = set(), None
    for line in tree.splitlines():
        depth, package, licence = line.split("|")
        if outside is not None and int(depth) > outside:
            continue
        outside = int(depth) if "(proc-macro)" in package else None
        name, version = package.split()[:2]
        if outside is None and not name.startswith("openclare"):
            found.add((name, version.removeprefix("v"), licence))
    return sorted(found)


def folders():
    """Where the sources of each crate are."""
    data = json.loads(run("cargo", "metadata", "--locked", "--format-version", "1", "--filter-platform", TARGET))
    return {(p["name"], p["version"]): Path(p["manifest_path"]).parent for p in data["packages"]}


def texts(name, licence, folder):
    """The texts to pass on with a crate. Of licences to choose from, MIT."""
    offered = sorted(p for p in folder.iterdir() if re.match(r"(licen[cs]e|notice)", p.name, re.I) and p.is_file())
    others = sorted(p for p in folder.iterdir() if re.match(r"copying", p.name, re.I) and p.is_file())
    if " OR " in licence and "MIT" in re.split(r" OR |[()]", licence):
        mit = [p for p in offered if "MIT" in p.name.upper()]
        offered = mit + [p for p in offered if p.name.upper().startswith("NOTICE")] if mit else offered
    if any(re.match(r"licen[cs]e", p.name, re.I) for p in offered):
        out = [p.read_text(encoding="utf-8") for p in offered]
    elif name in UPSTREAM and licence == "MIT":
        out = [MIT.format(copyright=UPSTREAM[name][0])]
    else:
        raise SystemExit(f"wasm_licences: no licence text for {name} ({licence}) in {folder}")
    return out + [p.read_text(encoding="utf-8") for p in others]


def section(title, body):
    return f"{'=' * 78}\n{title}\n{'=' * 78}\n\n{body.strip()}\n\n"


def licences():
    where = folders()
    shared = {}  # crates of the same text under one heading
    for name, version, licence in crates():
        body = "\n\n".join(text.strip() for text in texts(name, licence, where[name, version]))
        shared.setdefault(body, []).append(f"{name} {version} ({licence})")
    three = ROOT / "site/assets/three/LICENSE"
    return "".join(
        [
            "openclare LITE: the licences of what this page serves.\n\n"
            "The engine (openclare.wasm) is openclare, under the GNU GPL, version 3 or later,\n"
            "with the crates listed below compiled into it and the Rust standard library\n"
            "(rust-library.html, beside this file). The 3D view is three.js. Where a crate\n"
            "lets one choose between licences, MIT is taken. The sources of each crate are at\n"
            "https://crates.io/crates/<name>/<version>; those of openclare are linked from the\n"
            "page, and those of blendfile are at https://github.com/marcgardent/blendfile.\n\n",
            *(section("\n".join(names), body) for body, names in sorted(shared.items(), key=lambda item: item[1])),
            section("three.js (MIT)", three.read_text(encoding="utf-8")),
            section("openclare (GPL-3.0-or-later)", (ROOT / "LICENSE").read_text(encoding="utf-8")),
        ]
    )


def library():
    """The notices of the standard library, part of rustup's `rustc`."""
    notices = Path(run("rustc", "--print", "sysroot").strip()) / "share/doc/rust/COPYRIGHT-library.html"
    if not notices.exists():
        raise SystemExit("wasm_licences: this toolchain has no COPYRIGHT-library.html")
    return notices.read_bytes()


def files():
    """What is served beside the module, by name."""
    return {"licences.txt": licences().encode(), "rust-library.html": library()}


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    for name, data in files().items():
        (Path(sys.argv[1]) / name).write_bytes(data)
        print(f"{name}: {len(data)} bytes")


if __name__ == "__main__":
    main()
