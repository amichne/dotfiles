from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
ENTRY = re.compile(r'^(brew|cask) "([^"]+)"(?: if OS\.mac\?)?(?:\s+#.*)?$')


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


def parse_inventory_set(raw: object, label: str) -> frozenset[Package]:
    assert isinstance(raw, dict), f"{label} must be an object"
    fields = cast(dict[str, object], raw)
    assert set(fields) == {"brews", "casks"}, f"{label} must hold exactly brews and casks"
    packages: set[Package] = set()
    for field, kind in (("brews", Kind.BREW), ("casks", Kind.CASK)):
        names = fields[field]
        assert isinstance(names, list), f"{label}.{field} must be a list"
        for name in cast(list[object], names):
            assert isinstance(name, str), f"{label}.{field} must hold strings"
            packages.add(Package(kind, name))
    return frozenset(packages)


def load_inventory() -> dict[str, object]:
    raw = cast(object, json.loads((ROOT / "nix/homebrew.json").read_text()))
    assert isinstance(raw, dict)
    inventory = cast(dict[str, object], raw)
    assert set(inventory) == {"taps", "core", "development"}
    return inventory


def test_nix_core_inventory_matches_brewfile() -> None:
    inventory = load_inventory()
    assert parse_inventory_set(inventory["core"], "core") == parse_brewfile(ROOT / "Brewfile")


def test_nix_development_inventory_matches_brewfile_development() -> None:
    inventory = load_inventory()
    assert parse_inventory_set(inventory["development"], "development") == parse_brewfile(
        ROOT / "Brewfile.development"
    )


def test_every_qualified_formula_has_its_tap_declared() -> None:
    inventory = load_inventory()
    taps = inventory["taps"]
    assert isinstance(taps, list)
    declared = set(cast(list[object], taps))
    for label in ("core", "development"):
        for package in parse_inventory_set(inventory[label], label):
            parts = package.name.split("/")
            if len(parts) == 3:
                assert f"{parts[0]}/{parts[1]}" in declared, package.name
