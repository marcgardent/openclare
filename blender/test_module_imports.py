"""The add-on is cut in modules that may not know each other
(blender/openclare/__init__.py): `base` imports none of the others,
`mesh_overlay` and `remesh` import `base` alone, and only `bridge` (with the
root of the add-on) imports both. Read from the sources, without Blender:
every import of every module, plain or relative, and any name of another
module of the add-on written in a call of importlib.

Nor does `mesh_overlay` name what the remesh reads of its curves (Remesh
With, Locked, Sharp, Seam): they are attributes `bridge` declares to it
(`mesh_overlay.attributes`)."""

import ast
import pathlib
import sys

ADDON = pathlib.Path(__file__).resolve().parent / "openclare"
PACKAGES = ("base", "mesh_overlay", "remesh", "bridge")
# What each package may import, besides itself.
ALLOWED = {
    "base": set(),
    "mesh_overlay": {"base"},
    "remesh": {"base"},
    "bridge": {"base", "mesh_overlay", "remesh"},
}


def targets(path, package):
    """The packages of the add-on the module at `path`, in `package`,
    imports, with the line of each."""
    tree = ast.parse(path.read_text(), str(path))
    # The levels of a relative import that reach the root of the add-on: 2
    # from a module of the package, 3 from a sub-package of it.
    depth = len(path.relative_to(ADDON / package).parts) + 1
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level == 0:
                parts = (node.module or "").split(".")
                if parts[0] == "openclare":
                    yield node.lineno, parts[1] if len(parts) > 1 else "openclare"
                continue
            # How far up the root of the add-on is: 0 there, below 0 inside
            # the package, above 0 outside the add-on.
            up = node.level - depth
            if up < 0:
                yield node.lineno, package
            elif up == 0:
                first = (node.module or "").split(".")[0]
                if first:
                    yield node.lineno, first
                else:
                    for alias in node.names:
                        yield node.lineno, alias.name
            else:
                yield node.lineno, "outside the add-on"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "openclare":
                    yield node.lineno, alias.name
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "import_module":
            for argument in node.args:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    for other in PACKAGES:
                        if other in argument.value.split("."):
                            yield node.lineno, other


def faults():
    found = []
    for package in PACKAGES:
        for path in sorted((ADDON / package).rglob("*.py")):
            for line, target in targets(path, package):
                if target != package and target not in ALLOWED[package]:
                    found.append(f"{path.relative_to(ADDON)}:{line}: {package} imports {target}")
    loose = sorted(p.name for p in ADDON.glob("*.py") if p.name != "__init__.py")
    if loose:
        found.append(f"modules outside the packages: {', '.join(loose)}")
    return found


# The attributes of the curves the remesh reads, declared by `bridge`.
REMESH_ATTRIBUTES = {"use", "locked", "sharp", "seam"}


def named_attributes(path):
    """Where the module at `path` names an attribute of `REMESH_ATTRIBUTES`:
    read as an attribute, or written as a string."""
    tree = ast.parse(path.read_text(), str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in REMESH_ATTRIBUTES:
            yield node.lineno, node.attr
        elif isinstance(node, ast.Constant) and node.value in REMESH_ATTRIBUTES:
            yield node.lineno, node.value


def attribute_faults():
    return [f"{path.relative_to(ADDON)}:{line}: mesh_overlay names {name}"
            for path in sorted((ADDON / "mesh_overlay").rglob("*.py"))
            for line, name in named_attributes(path)]


def test_the_rule_is_read():
    """A forbidden import is found: the check is not blind."""
    sample = ADDON / "remesh" / "__probe_of_the_test__.py"
    sample.write_text("from ..mesh_overlay import loops\n")
    try:
        assert any("remesh imports mesh_overlay" in fault for fault in faults()), "the check did not see the import"
    finally:
        sample.unlink()


def main():
    test_the_rule_is_read()
    found = faults()
    named = attribute_faults()
    for fault in found + named:
        print(fault)
    if found:
        print(f"{len(found)} imports break the cut of the add-on in modules")
    if named:
        print(f"{len(named)} names of attributes of the remesh in mesh_overlay")
    if found or named:
        sys.exit(1)
    print("the modules of the add-on import only what they may")


if __name__ == "__main__":
    main()
