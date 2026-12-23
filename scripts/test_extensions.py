#!/usr/bin/env python3
"""The extension repository (scripts/extensions.py, #344), on made-up add-ons
of four systems. Without Blender: the listing, its checks and the page. With
`blender` on the PATH, besides: the listing against the one that
`blender --command extension server-generate` writes from the same archives,
and Blender itself, without interface and with a user configuration of its
own, adding the repository, installing the archive of its system, and
updating it to the next release. Run with python3 scripts/test_extensions.py
(make extensions-test)."""

import http.client
import http.server
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import zipfile
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("extensions", HERE / "extensions.py")
extensions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extensions)

PLATFORMS = ["linux-x64", "windows-x64", "macos-arm64", "macos-x64"]
ID = "openclare_probe"


def addon(folder, version, platform, prefix="openclare-"):
    """A made-up add-on archive, its manifest shaped as openclare's, its
    module saying which system and version it was built for."""
    manifest = f'''schema_version = "1.0.0"

id = "{ID}"
version = "{version}"
name = "openclare probe"
tagline = "A made-up add-on for the tests of the repository"
maintainer = "test"
type = "add-on"
tags = ["Mesh"]

blender_version_min = "4.2.0"

license = ["SPDX:GPL-3.0-or-later"]
copyright = ["2026 test"]

# One system per archive, as make addon builds them.
platforms = ["{platform}"]

[build]
paths_exclude_pattern = ["__pycache__/", "*.pyc"]
'''
    module = f'BUILT = ("{platform}", "{version}")\n\n\ndef register():\n    pass\n\n\ndef unregister():\n    pass\n'
    path = pathlib.Path(folder) / f"{prefix}{version}-{platform}.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("blender_manifest.toml", manifest)
        archive.writestr("__init__.py", module)
    return path


def release(folder, version):
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for platform in PLATFORMS:
        addon(folder, version, platform)
    # The C library's archive of a release is not an extension.
    (folder / f"openclare-capi-{version}-linux-x64.zip").write_bytes(b"not an extension")
    return folder


def refused(call):
    try:
        call()
    except SystemExit:
        return True
    return False


def test_listing(root):
    archives = extensions.addon_archives(release(root / "in", "1.0.0"))
    assert [path.name for path in archives] == sorted(f"openclare-1.0.0-{platform}.zip" for platform in PLATFORMS)
    out = root / "out"
    index = extensions.write(out, archives)
    written = json.loads((out / "index.json").read_text())
    assert written == index and written["version"] == "v1" and written["blocklist"] == []
    assert sorted(item["platforms"][0] for item in written["data"]) == sorted(PLATFORMS)
    for item in written["data"]:
        archive = out / item["archive_url"][2:]
        assert archive.is_file(), archive
        assert item["archive_size"] == archive.stat().st_size
        assert item["archive_hash"] == "sha256:" + extensions.sha256(archive)
        assert item["id"] == ID and item["version"] == "1.0.0" and "build" not in item
        assert item["tags"] == ["Mesh"] and item["copyright"] == ["2026 test"]
    text = (out / "index.html").read_text()
    for platform in PLATFORMS:
        assert f"./openclare-1.0.0-{platform}.zip?repository=.%2Findex.json&amp;blender_version_min=4.2.0&amp;platforms={platform}" in text
    print("listing: four systems, sizes, hashes, the page's links")


def test_refusals(root):
    mixed = root / "mixed"
    mixed.mkdir()
    addon(mixed, "1.0.0", "linux-x64")
    addon(mixed, "1.0.1", "windows-x64")
    assert refused(lambda: extensions.listing(extensions.addon_archives(mixed)))
    twice = root / "twice"
    twice.mkdir()
    addon(twice, "1.0.0", "linux-x64")
    os.rename(twice / "openclare-1.0.0-linux-x64.zip", twice / "openclare-1.0.0-linux-x64-a.zip")
    addon(twice, "1.0.0", "linux-x64")
    assert refused(lambda: extensions.listing(extensions.addon_archives(twice)))
    assert refused(lambda: extensions.listing([]))
    print("refused: two versions, two archives for one system, no archive")


def test_fetch_retries(_root):
    """A retry follows the release URL again, rather than reusing its redirect."""
    paths = []

    class AssetServer(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            if self.path == "/release":
                self.send_response(302)
                self.send_header("Location", "/old-asset" if paths.count("/release") == 1 else "/new-asset")
            elif self.path == "/old-asset":
                self.send_response(618, "expired redirect")
            elif self.path == "/new-asset":
                self.send_response(200)
            elif self.path in ("/truncated", "/always-truncated"):
                self.send_response(200)
                self.send_header("Content-Length", "7")
                self.end_headers()
                if self.path == "/truncated" and paths.count(self.path) > 1:
                    self.wfile.write(b"archive")
                else:
                    self.wfile.write(b"arc")
                return
            elif self.path == "/unavailable":
                self.send_response(503)
            elif self.path == "/forbidden":
                self.send_response(403)
            else:
                self.send_response(404)
            self.end_headers()
            if self.path == "/new-asset":
                self.wfile.write(b"archive")

        def log_message(self, *_args):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), AssetServer) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with mock.patch("time.sleep") as pause:
                assert extensions.fetch(origin + "/release") == b"archive"
                assert paths == ["/release", "/old-asset", "/release", "/new-asset"]
                assert pause.call_count == 1

                paths.clear()
                pause.reset_mock()
                assert extensions.fetch(origin + "/truncated") == b"archive"
                assert paths == ["/truncated"] * 2
                pause.assert_called_once_with(1)

                paths.clear()
                pause.reset_mock()
                try:
                    extensions.fetch(origin + "/always-truncated")
                except http.client.IncompleteRead:
                    assert paths == ["/always-truncated"] * 3
                    assert pause.call_args_list == [mock.call(1), mock.call(2)]
                else:
                    raise AssertionError("a partial archive must not succeed")

                for route, code, attempts in (("/unavailable", 503, 3), ("/missing", 404, 1), ("/forbidden", 403, 1)):
                    paths.clear()
                    pause.reset_mock()
                    try:
                        extensions.fetch(origin + route)
                    except urllib.error.HTTPError as error:
                        assert error.code == code
                        error.close()
                    else:
                        raise AssertionError(f"{route}: a failed download must not succeed")
                    assert paths == [route] * attempts
                    assert pause.call_count == attempts - 1
        finally:
            server.shutdown()
            thread.join()
    print("download: fresh redirect, bounded retry, truncated bodies, and immediate 403/404")


def test_fetch_transport_failure(_root):
    """A temporary network failure starts a fresh request with the same URL."""
    url = "https://example.invalid/release"
    response = mock.MagicMock()
    response.__enter__.return_value.read.return_value = b"archive"
    for error in (urllib.error.URLError("temporary"), TimeoutError()):
        with mock.patch("urllib.request.urlopen", side_effect=[error, response]) as request, mock.patch("time.sleep") as pause:
            assert extensions.fetch(url) == b"archive"
            assert [call.args[0].full_url for call in request.call_args_list] == [url, url]
            pause.assert_called_once_with(1)
    interrupted = mock.MagicMock()
    interrupted.__enter__.return_value.read.side_effect = ConnectionResetError()
    with mock.patch("urllib.request.urlopen", side_effect=[interrupted, response]) as request, mock.patch("time.sleep") as pause:
        assert extensions.fetch(url) == b"archive"
        assert [call.args[0].full_url for call in request.call_args_list] == [url, url]
        pause.assert_called_once_with(1)
    print("download: URL error, timeout, and reset during read recover")



def blender(user, *arguments):
    """Blender without interface, with the user configuration in `user`."""
    environment = dict(os.environ, BLENDER_USER_RESOURCES=str(user))
    done = subprocess.run(
        ["blender", "--online-mode", "--command", "extension", *arguments],
        env=environment, capture_output=True, text=True, timeout=300,
    )
    return done.stdout + done.stderr


def installed(user):
    """(system, version) of the probe installed in `user`, or None."""
    found = list(pathlib.Path(user).glob(f"extensions/*/{ID}/__init__.py"))
    if not found:
        return None
    namespace = {}
    exec(found[0].read_text(), namespace)
    return namespace["BUILT"]


def this_system():
    machine = os.uname().machine if hasattr(os, "uname") else ""
    if sys.platform.startswith("linux"):
        return "linux-x64"
    if sys.platform == "darwin":
        return "macos-arm64" if machine == "arm64" else "macos-x64"
    return "windows-x64"


def test_against_blender(root):
    archives = extensions.addon_archives(release(root / "ours", "1.0.0"))
    ours = extensions.write(root / "ours", archives)
    theirs_folder = root / "theirs"
    theirs_folder.mkdir()
    for archive in archives:
        shutil.copyfile(archive, theirs_folder / archive.name)
    output = blender(root / "user-generate", "server-generate", f"--repo-dir={theirs_folder}")
    theirs = json.loads((theirs_folder / "index.json").read_text())
    by_system = lambda index: sorted(index["data"], key=lambda item: item["platforms"])
    assert by_system(ours) == by_system(theirs), (output, by_system(ours), by_system(theirs))
    print("against server-generate: the same entries")


def test_in_blender(root):
    system = this_system()
    served = root / "served"
    extensions.write(served, extensions.addon_archives(release(root / "first", "1.0.0")))
    user = root / "user"
    url = served.resolve().as_uri() + "/index.json"
    # --clear-all: our repository alone, extensions.blender.org not synced.
    blender(user, "repo-add", "--clear-all", "--name", "openclare probe", "--url", url, "probe")
    blender(user, "install", "--sync", ID)
    assert installed(user) == (system, "1.0.0"), installed(user)
    # The next release: the repository served again from its archives only.
    for path in served.iterdir():
        path.unlink()
    extensions.write(served, extensions.addon_archives(release(root / "second", "2.0.0-beta")))
    output = blender(user, "update", "--sync")
    assert installed(user) == (system, "2.0.0-beta"), (installed(user), output)
    print(f"in Blender: {system} installed from the repository, then updated to the beta of the next")


def main():
    with tempfile.TemporaryDirectory() as folder:
        root = pathlib.Path(folder)
        for test in (test_listing, test_refusals, test_fetch_retries, test_fetch_transport_failure):
            place = root / test.__name__
            place.mkdir()
            test(place)
        if shutil.which("blender"):
            for test in (test_against_blender, test_in_blender):
                place = root / test.__name__
                place.mkdir()
                test(place)
        else:
            print("no blender on the PATH: the comparison with server-generate and the run in Blender are skipped")


if __name__ == "__main__":
    main()
