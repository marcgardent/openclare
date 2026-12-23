# Get openclare

<p class="subtitle">Free and open source, for the maintained LTS releases of Blender, from 4.5, and its latest release, on Linux, Windows and macOS. One archive holds everything: nothing else to install, nothing downloaded while it runs.</p>

## Install it

<div class="install">
<section class="option recommended">
<p class="option-tag">Recommended</p>
<h3>From Blender, with updates</h3>
<ol>
<li><em>Edit › Preferences › Get Extensions</em>, then <em>Repositories › + › Add Remote Repository</em>.</li>
<li>Paste <code>https://openclare.ludopant.com/extensions/index.json</code></li>
<li>Install <em>openclare</em> from <em>Get Extensions</em>.</li>
</ol>
<p class="note">Blender then offers each new release. Online access must be allowed.</p>
</section>
<section class="option">
<p class="option-tag">Offline</p>
<h3>From an archive</h3>
<ol>
<li>Download the archive of your system from the <a href="https://github.com/marcgardent/openclare/releases">releases</a>.</li>
<li><em>Edit › Preferences › Get Extensions</em>, the arrow at the top right, <em>Install from Disk</em>.</li>
</ol>
<p class="note">No updates this way. To move to the repository later, remove the add-on first.</p>
</section>
</div>

## Your first remesh

1. Select a mesh.
2. In the Properties editor, open the tab of the modifiers, the one with a wrench. In *Add Modifier*, choose *openclare*, at the very bottom: its panel opens above the stack.
3. Press *Remesh to Quads*, or *Draft* beside it for a quick try.

The mesh of the object is never touched: the modifier *openclare Show*, last in the stack, shows the result, and *Source*, *Draft* and *Refined*, under the settings, switch from one to another. Blender stays free while it runs; Esc stops it and keeps the best loops found so far.

## What it does

| Feature | What you get |
|---|---|
| **Number and size** | a number of quads, or the largest and smallest size; an eyedropper picks a size on the object |
| **Density** | smaller quads where the shape bends, on thin parts, or where you paint them |
| **Hard edges** | sharp edges, marked edges and borders between materials kept as lines of edges |
| **Curves** | curves drawn on the model become lines of edges, marked sharp or seam if you ask |
| **Poles** | poles moved or added on a result, kept by the next remesh (experimental) |
| **Result** | symmetry, your sharp marks carried over, shading, presets, *Remesh Again* |

The stable features: [Features](../../docs/FEATURES.md); the experimental ones: the [roadmap](../../ROADMAP.md). Setting by setting: the [README](../../README.md).

## Platforms

| System | State |
|---|---|
| Linux | stable, glibc 2.28 or later |
| Windows | stable |
| macOS | experimental: not yet run in a Blender; signed ad hoc, not notarized |

<p class="note">These pages describe add-on {{addon}}, the one of the main branch: the latest release can be older. The <a href="https://openclare.ludopant.com/extensions/">repository page</a> gives the version Blender installs.</p>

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

`openclare --help` lists every command. Presets, sizes, curves, the Rust library: [USAGE.md](../../USAGE.md).

### The C library

Each release has the engine as a C library with its header, `openclare-capi-<version>-<platform>.tar.gz`, for other programs.

<div class="cards">
<a class="card" href="../../USAGE.md"><strong>USAGE.md</strong><span>The command line, the library, the C interface.</span></a>
<a class="card" href="../../CONTRIBUTING.md"><strong>CONTRIBUTING.md</strong><span>Building, testing, the bench, the layout of the code.</span></a>
<a class="card" href="../../ALGORITHM.md"><strong>ALGORITHM.md</strong><span>How it works, stage by stage.</span></a>
</div>

## Licence

The code is under the GNU GPL, version 3 or later. The 3D models by the author (the ogre, the car) are under CC BY-SA 4.0; the others keep their licence, listed in [CREDITS.md](../../CREDITS.md).
