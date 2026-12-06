#!/usr/bin/env bash
# Blender framed for a vertical 9:16 video (TikTok, Shorts, Reels): one
# borderless window of exactly 1080x1920 physical pixels, a larger UI for a
# phone screen, openclare built from this clone and enabled, in a Blender
# profile of its own. The installed add-on and the user's preferences are not
# touched, and nothing this session changes in the preferences is saved.
#
# Usage: scripts/video-vertical.sh [file.blend]   (default: assets/demo.blend)
# Env:   OPENCLARE_SOURCE    clone the add-on is built from (this one)
#        VIDEO_PROFILE       Blender profile folder
#                            (${XDG_CACHE_HOME:-$HOME/.cache}/openclare/profile-video)
#        VIDEO_W, VIDEO_H    window size in physical pixels (1080x1920)
#        VIDEO_X, VIDEO_Y    top-left corner in logical pixels (centred, 40)
#        VIDEO_UI            Blender Resolution Scale, on top of the desktop
#                            scale (1.5)
#        VIDEO_LOCK=0        let the window be moved and resized
#        VIDEO_EXPERIMENTAL=0  hide the experimental features (shown)
#        BLENDER             Blender binary (blender)
#
# Placing the window needs KDE Plasma 6 (KWin, Wayland): a Wayland client
# cannot place its own window, so a KWin script, loaded over D-Bus before
# Blender starts, catches the first window of this process, removes its
# border and sets its geometry; it is unloaded when Blender exits. Elsewhere
# Blender only asks for the size.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
repo=$(dirname "$here")
source=${OPENCLARE_SOURCE:-$repo}
BLENDER_BIN=${BLENDER:-blender}
blend=${1:-$repo/assets/demo.blend}
[ $# -gt 0 ] && shift

W=${VIDEO_W:-1080} H=${VIDEO_H:-1920}
# The desktop scale (1.5 on a 4K screen shown as 2560x1440) turns physical
# pixels into the logical pixels KWin works in.
read -r LW LH SW SCALE < <(kscreen-doctor -j 2>/dev/null | python3 -c "
import json, sys
o = [o for o in json.load(sys.stdin)['outputs'] if o.get('enabled')][0]
s = o['scale']; g = o['size']
w = g['width'] if o['rotation'] in (1, 4) else g['height']
print(round($W / s), round($H / s), round(w / s), s)" 2>/dev/null || echo "$W $H 1920 1")
X=${VIDEO_X:-$(( (SW - LW) / 2 ))} Y=${VIDEO_Y:-40}
LOCK=${VIDEO_LOCK:-1}
echo "window ${W}x${H} px = ${LW}x${LH} at ${X},${Y} (desktop scale $SCALE)"

# The add-on and its engine, built from the clone, in the profile.
version=$("$BLENDER_BIN" --version 2>/dev/null | sed -n 's/^Blender \([0-9]*\.[0-9]*\).*/\1/p' | head -1)
export BLENDER_USER_RESOURCES=${VIDEO_PROFILE:-${XDG_CACHE_HOME:-$HOME/.cache}/openclare/profile-video}
(cd "$source" && cargo build -q --release -p openclare-capi)
target=$BLENDER_USER_RESOURCES/extensions/user_default/openclare
mkdir -p "$BLENDER_USER_RESOURCES"/{config,extensions/user_default}
# Start from the user's preferences (keymap, mouse emulation...), once.
[ -e "$BLENDER_USER_RESOURCES/config/userpref.blend" ] \
    || cp "${XDG_CONFIG_HOME:-$HOME/.config}/blender/$version/config/userpref.blend" \
          "$BLENDER_USER_RESOURCES/config/" 2>/dev/null || true
rm -rf "$target" && mkdir -p "$target"
cp -r "$source/blender/openclare/." "$target/"
rm -rf "$target/lib" && mkdir -p "$target/lib"
cp "$source/target/release/libopenclare_capi.so" "$target/lib/"
echo "openclare $(grep '^version' "$target/blender_manifest.toml" | cut -d'"' -f2) from $(git -C "$source" log --oneline -1)"

PID=$$
NAME="openclare-video-$PID"
JS="${XDG_RUNTIME_DIR:-/tmp}/$NAME.js"
cat >"$JS" <<EOF
const PID = $PID, LOCK = $LOCK;
const want = {x: $X, y: $Y, width: $LW, height: $LH};
let main = null, fits = 0;
function same(g) {
    return Math.abs(g.x - want.x) < 1 && Math.abs(g.y - want.y) < 1
        && Math.abs(g.width - want.width) < 1 && Math.abs(g.height - want.height) < 1;
}
function fit() {
    // A bounded number of corrections, so KWin and Blender can never loop.
    if (main && !same(main.frameGeometry) && fits++ < 50) main.frameGeometry = Object.assign({}, want);
}
function take(w) {
    if (main || !w || w.pid !== PID || !w.normalWindow) return;
    main = w;
    w.noBorder = true;
    fit();
    if (LOCK) w.frameGeometryChanged.connect(fit);
    w.closed.connect(function () { main = null; });
}
workspace.windowAdded.connect(take);
for (const w of workspace.stackingOrder) take(w);
EOF
if [ -n "${WAYLAND_DISPLAY:-}" ] && command -v gdbus >/dev/null \
    && ID=$(gdbus call --session -d org.kde.KWin -o /Scripting \
            -m org.kde.kwin.Scripting.loadScript "$JS" "$NAME" 2>/dev/null | grep -o '[0-9]\+' | head -1); then
    gdbus call --session -d org.kde.KWin -o "/Scripting/Script$ID" -m org.kde.kwin.Script.run >/dev/null
    (
        while kill -0 "$PID" 2>/dev/null; do sleep 5; done
        gdbus call --session -d org.kde.KWin -o /Scripting \
            -m org.kde.kwin.Scripting.unloadScript "$NAME" >/dev/null 2>&1 || true
        rm -f "$JS"
    ) </dev/null >/dev/null 2>&1 &
    disown
else
    rm -f "$JS"
fi

export VIDEO_UI=${VIDEO_UI:-1.5}
# The .blend comes before the script, so the script runs on the loaded file.
exec "$BLENDER_BIN" --window-geometry 0 0 "$W" "$H" "$blend" "$@" --python "$here/video_vertical.py"
