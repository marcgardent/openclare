"""Each stage of the engine is a trait with a factory (ALGORITHM.md, ALG-150):
code outside the module of a stage gets an implementation from `create` or
`create_with` and never names one. Read from the sources, without building.

The stages are found, not listed: a top-level module of the crate openclare
that declares a trait and a `create` function. The implementations are the
types that module implements its trait for, so a new one is covered as it is
written. A type is named by a path that goes through its module, in a `use`
or in the code; `Kind::Name` and `Method::Name` name a choice of the factory,
not a type. Tests may name what they test."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CORE = ROOT / "crates" / "openclare" / "src"
# Functions of a stage that do the work of one implementation: naming one
# from outside goes round the factory too.
FUNCTIONS = {"relax": {("relax",), ("square_up",)}, "sizing": {("Demand", "measure"), ("Demand", "for_as_many")}}
# What a path goes through to name a choice of a factory.
CHOICES = {"Kind", "Method"}


def code(text):
    """`text` without its comments, strings and test items, line numbers
    kept."""
    blank = lambda match: re.sub(r"[^\n]", " ", match.group())
    text = re.sub(r'//[^\n]*|/\*.*?\*/|r(#*)".*?"\1|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'', blank, text, flags=re.S)
    # An item under #[cfg(test)]: up to its semicolon, or the brace that
    # closes it.
    while found := re.search(r"#\[cfg\(test\)\]", text):
        end, depth = found.end(), 0
        while end < len(text):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
            if depth == 0 and text[end - 1] in ";}":
                break
        text = text[:found.start()] + re.sub(r"[^\n]", " ", text[found.start():end]) + text[end:]
    return text


def module_of(path):
    """The top-level module of the core that `path` is part of, if any."""
    if CORE not in path.parents:
        return None
    return path.relative_to(CORE).parts[0].removesuffix(".rs")


def stages():
    """The implementations of each stage, by its module."""
    traits, factories, impls = {}, set(), {}
    for path in sorted(CORE.rglob("*.rs")):
        module, text = module_of(path), code(path.read_text())
        traits.setdefault(module, set()).update(re.findall(r"\bpub trait (\w+)", text))
        if re.search(r"^pub fn create\w*\(", text, flags=re.M):
            factories.add(module)
        for trait, name in re.findall(r"^impl (\w+) for (\w+)", text, flags=re.M):
            impls.setdefault(module, set()).add((trait, name))
    found = {}
    for module in factories:
        names = {(name,) for trait, name in impls.get(module, ()) if trait in traits[module]}
        if names:
            found[module] = names | FUNCTIONS.get(module, set())
    return found


def expand(tree):
    """The paths of a `use` tree, each a list of its segments."""
    tree = tree.strip()
    brace = tree.find("{")
    if brace < 0:
        yield [part for part in re.split(r"\s*::\s*", re.sub(r"\s+as\s+\w+$", "", tree)) if part]
        return
    head = [part for part in re.split(r"\s*::\s*", tree[:brace]) if part]
    depth, start, body = 0, 0, tree[brace + 1:tree.rfind("}")]
    for at, character in enumerate(body + ","):
        depth += {"{": 1, "}": -1}.get(character, 0)
        if character == "," and depth == 0:
            if body[start:at].strip():
                for rest in expand(body[start:at]):
                    yield head + rest
            start = at + 1


def paths(text):
    """The paths `text` names, with the line of each."""
    for use in re.finditer(r"\buse\s+([^;]+);", text):
        for path in expand(use.group(1)):
            yield text.count("\n", 0, use.start()) + 1, path
    rest = re.sub(r"\buse\s+[^;]+;", lambda match: re.sub(r"[^\n]", " ", match.group()), text)
    for found in re.finditer(r"\b\w+(?:\s*::\s*\w+)+", rest):
        yield rest.count("\n", 0, found.start()) + 1, re.split(r"\s*::\s*", found.group())


def named(path, module, implementation):
    """Whether `path` names `implementation`, a tuple of segments, through
    `module`."""
    if module not in path:
        return False
    after = path[path.index(module) + 1:]
    size = len(implementation)
    return any(
        tuple(after[at:at + size]) == implementation and (at == 0 or after[at - 1] not in CHOICES)
        for at in range(len(after) - size + 1)
    ) or after == ["*"]


def faults():
    known = stages()
    found = []
    for path in sorted(ROOT.glob("crates/*/src/**/*.rs")):
        if path.name == "tests.rs":
            continue
        inside = module_of(path)
        for line, segments in paths(code(path.read_text())):
            for module, implementations in known.items():
                for implementation in implementations:
                    if module != inside and named(segments, module, implementation):
                        found.append(
                            f"{path.relative_to(ROOT)}:{line}: names {'::'.join(segments)}, "
                            f"an implementation of the stage {module}: go through {module}::create"
                        )
    return sorted(set(found))


def test_the_rule_is_read():
    """A type named from outside its stage is found, in a `use` and in the
    code; a choice of the factory and a test are not."""
    sample = CORE / "__probe_of_the_test__.rs"
    sample.write_text(
        "use crate::relax::{self, Squaring};\n"
        "fn f() { crate::sizing::Curvature::default(); relax::create(relax::Kind::Laplacian); }\n"
        "fn g() { parametrization::create(parametrization::Kind::IntegerGrid); }\n"
        "#[cfg(test)]\nmod tests {\n    use crate::fitting::LeastSquares;\n}\n"
    )
    try:
        seen = [fault for fault in faults() if "__probe_of_the_test__" in fault]
    finally:
        sample.unlink()
    lines = sorted(int(fault.split(":")[1]) for fault in seen)
    assert lines == [1, 2], f"the check read the probe wrong: {seen}"


def main():
    known = stages()
    assert {"fitting", "relax", "sizing", "remesher"} <= set(known), f"stages not found: {sorted(known)}"
    test_the_rule_is_read()
    found = faults()
    for fault in found:
        print(fault)
    if found:
        print(f"{len(found)} names of an implementation outside its stage")
        sys.exit(1)
    print(f"{len(known)} stages, each reached through its factory")


if __name__ == "__main__":
    main()
