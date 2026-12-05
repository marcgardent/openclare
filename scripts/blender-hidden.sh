#!/usr/bin/env bash
# Run a command (blender and its arguments by default) with no access to the
# desktop's screen: no Wayland (not the variables, not the default socket
# wayland-0, which libwayland finds in XDG_RUNTIME_DIR even when
# WAYLAND_DISPLAY is unset), no X display of the desktop's; a virtual X server of its
# own (xvfb-run) instead.
#
# Usage: scripts/blender-hidden.sh [blender args...]
#        scripts/blender-hidden.sh --run <command> [args...]
set -euo pipefail
runtime=$(mktemp -d "${TMPDIR:-/tmp}/blender-hidden.XXXXXX")
trap 'rm -rf "$runtime"' EXIT
if [ "${1:-}" = "--run" ]; then
    shift
else
    set -- "${BLENDER:-blender}" "$@"
fi
env -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u DISPLAY -u XAUTHORITY -u DBUS_SESSION_BUS_ADDRESS \
    XDG_RUNTIME_DIR="$runtime" XDG_SESSION_TYPE=x11 \
    xvfb-run -a -s "-screen 0 1600x900x24" "$@"
