"""The backend's packages depend one way: evaluation → contracts → ask → law → core.

A module may import its own package or any package to its right, never one to its left. The
top-level modules (the app module and the command shims) are the composition root and may
import anything.
"""

import ast
from pathlib import Path

import legallens

ROOT = Path(legallens.__file__).parent
ORDER = [
    "core",
    "law",
    "ask",
    "contracts",
    "evaluation",
]  # each may import only the earlier ones
NAME = "legallens"


def imported_packages(path: Path, as_path: Path | None = None) -> set[str]:
    """The feature packages a module imports from, relative and absolute imports both."""
    # ("legallens", "ask", "x")
    parts = (as_path or path).relative_to(ROOT.parent).with_suffix("").parts
    package = list(parts[:-1])  # the module's own package, as dotted-name parts
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            targets = [alias.name.split(".") for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - (node.level - 1)] if node.level else []
            module = node.module.split(".") if node.module else []
            full = (base + module) if node.level else module
            targets = [full] + [full + [alias.name] for alias in node.names]
        else:
            continue
        for target in targets:
            if len(target) > 1 and target[0] == NAME and target[1] in ORDER:
                found.add(target[1])
    return found


def test_no_package_imports_from_one_later_in_the_order():
    violations = []
    for name in ORDER:
        for path in sorted((ROOT / name).rglob("*.py")):
            for target in imported_packages(path):
                if ORDER.index(target) > ORDER.index(name):
                    violations.append(f"{path.relative_to(ROOT)} imports {target}")
    assert not violations, "\n".join(violations)


def test_every_package_in_the_backend_is_in_the_order():
    packages = {p.name for p in ROOT.iterdir() if (p / "__init__.py").is_file()}
    assert packages == set(ORDER)


def test_the_check_catches_a_backwards_import(tmp_path):
    probe = ROOT / "core" / "_probe.py"
    source = tmp_path / "probe.py"
    source.write_text("from ..ask import router\n")
    # Read it as if it lived in core: the check resolves relative imports from the path.
    assert imported_packages(source, as_path=probe) == {"ask"}
