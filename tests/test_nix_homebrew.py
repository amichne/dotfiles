from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
ENTRY = re.compile(r'^(brew|cask) "([^"]+)"(?: if OS\.mac\?)?(?:\s+#.*)?$')
SETS = ("core", "development")


class Kind(Enum):
    BREW = "brew"
    CASK = "cask"


@dataclass(frozen=True)
class Package:
    kind: Kind
    name: str


def parse_kind(raw: str) -> Kind:
    match raw:
        case "brew":
            return Kind.BREW
        case "cask":
            return Kind.CASK
        case unknown:
            raise AssertionError(f"unsupported Brewfile kind: {unknown}")


def parse_brewfile(path: Path) -> frozenset[Package]:
    packages: set[Package] = set()
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        entry = ENTRY.fullmatch(stripped)
        assert entry is not None, f"unsupported Brewfile entry at {path.name}:{number}"
        packages.add(Package(parse_kind(entry.group(1)), entry.group(2)))
    return frozenset(packages)


def load_object(name: str) -> dict[str, object]:
    raw = cast(object, json.loads((ROOT / "nix" / name).read_text()))
    assert isinstance(raw, dict), f"{name} must be an object"
    data = cast(dict[str, object], raw)
    assert set(data) == set(SETS), f"{name} must hold exactly {SETS}"
    return data


def formulae(label: str) -> frozenset[Package]:
    """Former Homebrew formula names, each mapped to one nixpkgs attribute."""
    mapping = load_object("packages.json")[label]
    assert isinstance(mapping, dict), f"packages.json {label} must be an object"
    names = cast(dict[str, object], mapping)
    for brew, attribute in names.items():
        assert isinstance(attribute, str) and attribute, f"{brew} needs a nixpkgs attribute"
    return frozenset(Package(Kind.BREW, name) for name in names)


def casks(label: str) -> frozenset[Package]:
    listed = load_object("homebrew.json")[label]
    assert isinstance(listed, list), f"homebrew.json {label} must be a list"
    names = cast(list[object], listed)
    assert all(isinstance(name, str) for name in names)
    return frozenset(Package(Kind.CASK, cast(str, name)) for name in names)


def test_nix_core_inventory_matches_brewfile() -> None:
    assert formulae("core") | casks("core") == parse_brewfile(ROOT / "Brewfile")


def test_nix_development_inventory_matches_brewfile_development() -> None:
    assert formulae("development") | casks("development") == parse_brewfile(
        ROOT / "Brewfile.development"
    )
