# Get openclare

<p class="subtitle">A free add-on for Blender 4.2 or later, on Linux, Windows and macOS. One archive holds everything: nothing else to install, nothing downloaded while it runs.</p>

## Install it

### From Blender, with updates (recommended)

1. In Blender: *Edit › Preferences › Get Extensions › Repositories › + › Add Remote Repository*.
2. Paste `https://marcgardent.github.io/openclare/extensions/index.json`.
3. Install *openclare* from *Get Extensions*.

Blender then offers each new release. Online access must be allowed. The [page of the repository](https://marcgardent.github.io/openclare/extensions/) gives the version it holds.

### From an archive

1. Download the archive of your system from the [releases](https://github.com/marcgardent/openclare/releases): `openclare-<version>-linux-x64.zip`, `windows-x64`, `macos-arm64` or `macos-x64`.
2. In Blender: *Edit › Preferences › Get Extensions*, the arrow at the top right, *Install from Disk*.

Blender does not update an add-on installed this way. To move to the repository, remove it first.

## Your first remesh

1. Select a mesh.
2. Open the *openclare* panel: Properties editor, tab of the mesh (*Object Data*).
3. Press *Remesh to Quads*.

The result is a new object beside the original, which is left as it is. Blender stays free while it runs; Esc stops it.

## What it does

| Feature | What you get |
|---|---|
| **Number and size** | a number of quads, or the largest and smallest size; an eyedropper picks a size on the object |
| **Density** | smaller quads where the shape bends, on thin parts, or where you paint them |
| **Hard edges** | sharp edges, marked edges and borders between materials kept as lines of edges |
| **Loops** | loops drawn on the model become lines of edges, marked sharp, seam or crease |
| **Poles** | poles moved or added on a result, kept by the next remesh (experimental) |
| **Result** | symmetry, sharp edges creased for a *Subdivision Surface*, shading, presets, *Remesh Again* |

Every setting, stable or experimental: [Features](../../docs/FEATURES.md). Setting by setting: the [README](../../README.md).

## Platforms

| System | State |
|---|---|
| Linux | stable, glibc 2.28 or later |
| Windows | stable |
| macOS | experimental: not yet run in a Blender; signed ad hoc, not notarized |

These pages describe add-on {{addon}}, the one of the main branch: the latest release can be older.

## For developers

### Build the add-on

With the [Rust toolchain](https://www.rust-lang.org/tools/install), from the root of the repository:

```sh
make addon      # dist/openclare-<version>-linux-x64.zip
make install    # or straight into the Blender on the PATH
```

`make addon-windows` builds the Windows archive from Linux. `make help` lists every shortcut.

### The command line

```sh
cargo build --release
./target/release/openclare remesh input.obj output.obj --quads 5000
./target/release/openclare primitive torus torus.obj     # a shape to try it on
```

`openclare --help` lists every command. Presets, sizes, loops, the Rust library: [USAGE.md](../../USAGE.md).

### The C library

Each release has the engine as a C library with its header, `openclare-capi-<version>-<platform>.tar.gz`, for other programs.

## Further

<div class="cards">
<a class="card" href="../../USAGE.md"><strong>USAGE.md</strong><span>The command line, the library, the C interface.</span></a>
<a class="card" href="../../CONTRIBUTING.md"><strong>CONTRIBUTING.md</strong><span>Building, testing, the bench, the layout of the code.</span></a>
<a class="card" href="../../ALGORITHM.md"><strong>ALGORITHM.md</strong><span>How it works, stage by stage.</span></a>
</div>

## Licence

The code is under the GNU GPL, version 3 or later. The 3D models by the author (the ogre, the car) are under CC BY-SA 4.0; the others keep their licence, listed in [CREDITS.md](../../CREDITS.md).
