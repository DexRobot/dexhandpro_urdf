#!/usr/bin/env python3
"""Sync params/joints.yaml into the MuJoCo MJCF files.

Keeps joint range, actuator ctrlrange/kp/kv (and optionally damping/frictionloss)
identical to params/joints.yaml, so URDF and MuJoCo parameters cannot drift
apart. Everything else in the MJCF -- contact excludes, solver options, lights,
defaults -- is hand-written and left untouched.

    python scripts/apply_params_to_mjcf.py                  # dry run
    python scripts/apply_params_to_mjcf.py --write          # apply kinematic/drive values
    python scripts/apply_params_to_mjcf.py --damping        # also write damping/frictionloss
    python scripts/apply_params_to_mjcf.py --damping --prune-classes --write

By default the damping classes are NOT applied: the MJCF defines arm_dam_fri
(0.6) and fig_dam_fri (0.3) but nothing references them, so only the root
default damping=0.1 is in effect. --damping writes the intended values onto
each joint explicitly, which changes simulation behaviour -- confirm first.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("error: PyYAML is required (pip install pyyaml)", file=sys.stderr)
    raise SystemExit(2)

ATTR_RE = r'(?P<pre>\b{key}\s*=\s*")(?P<val>[^"]*)(?P<post>")'
NAME_RE = re.compile(r'<(?:joint|position)\s+name="(?P<name>[^"]+)"')
DEFAULT_OPEN_RE = re.compile(r'^\s*<default\s+class="(?P<cls>[^"]+)">\s*$')
DEFAULT_CLOSE_RE = re.compile(r"^\s*</default>\s*$")


def fmt(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:.9g}"


def read_attr(text: str, key: str) -> str | None:
    match = re.search(ATTR_RE.format(key=re.escape(key)), text)
    return match.group("val") if match else None


def set_attr(line: str, key: str, value: float) -> str:
    """Replace a scalar attribute, only when the number actually differs."""
    current = read_attr(line, key)
    if current is not None:
        try:
            if abs(float(current) - value) <= 1e-9:
                return line
        except ValueError:
            pass
    pattern = re.compile(ATTR_RE.format(key=re.escape(key)))
    if not pattern.search(line):
        return line
    return pattern.sub(lambda m: m.group("pre") + fmt(value) + m.group("post"), line)


def set_pair(line: str, key: str, low: float, high: float) -> str:
    """Replace a two-number attribute such as range or ctrlrange."""
    current = read_attr(line, key)
    if current is not None:
        parts = current.split()
        if len(parts) == 2:
            try:
                if abs(float(parts[0]) - low) <= 1e-9 and abs(float(parts[1]) - high) <= 1e-9:
                    return line
            except ValueError:
                pass
    pattern = re.compile(ATTR_RE.format(key=re.escape(key)))
    if not pattern.search(line):
        return line
    return pattern.sub(lambda m: m.group("pre") + f"{fmt(low)} {fmt(high)}" + m.group("post"), line)


def add_attrs(line: str, attrs: dict[str, float]) -> str:
    """Insert attributes that are not present yet, before the closing tag."""
    missing = [f'{k}="{fmt(v)}"' for k, v in attrs.items() if read_attr(line, k) is None]
    if not missing:
        return line
    stripped = line.rstrip("\n")
    if stripped.endswith("/>"):
        head, tail = stripped[:-2].rstrip(), " />"
    elif stripped.endswith(">"):
        head, tail = stripped[:-1].rstrip(), ">"
    else:
        return line
    return f"{head} {' '.join(missing)}{tail}\n"


def prune_default_classes(lines: list[str], used: set[str]) -> tuple[list[str], list[str]]:
    """Drop <default class="..."> blocks that nothing references."""
    out, removed, index = [], [], 0
    while index < len(lines):
        open_match = DEFAULT_OPEN_RE.match(lines[index])
        if open_match and open_match.group("cls") not in used:
            cls = open_match.group("cls")
            end = index
            while end < len(lines) and not DEFAULT_CLOSE_RE.match(lines[end]):
                end += 1
            removed.append(cls)
            index = end + 1
            continue
        out.append(lines[index])
        index += 1
    return out, removed


def sync_file(path: Path, params: dict, side: str, write: bool,
              damping: bool, prune: bool) -> list[str]:
    classes = params["classes"]
    wanted = {j["suffix"]: j for j in params["joints"]}
    prefix = side[0] + "_"

    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    changes: list[str] = []

    for index, line in enumerate(lines):
        match = NAME_RE.search(line)
        if not match:
            continue
        name = match.group("name")
        if not name.startswith(prefix):
            continue
        suffix = name[2:]
        entry = wanted.get(suffix)
        if entry is None:
            continue

        cls = classes[entry["class"]]
        original = line
        if "<joint " in line:
            line = set_pair(line, "range", entry["lower"], entry["upper"])
            if damping:
                line = add_attrs(line, {"damping": cls["damping"],
                                        "frictionloss": cls["frictionloss"]})
        elif "<position " in line:
            line = set_attr(line, "kp", cls["kp"])
            line = set_attr(line, "kv", cls["kv"])
            line = set_pair(line, "ctrlrange", entry["lower"], entry["upper"])

        if line != original:
            changes.append(f"  {name}: {original.strip()}  ->  {line.strip()}")
            lines[index] = line

    if prune:
        used = {m.group(1) for m in (re.match(r'^\s*<(?:joint|geom|position)[^>]*\bclass="([^"]+)"', l)
                                     for l in lines) if m}
        lines, removed = prune_default_classes(lines, used)
        for cls in removed:
            changes.append(f"  removed unused default class {cls!r}")

    if write and changes:
        path.write_text("".join(lines), encoding="utf-8", newline="")
    return changes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--write", action="store_true", help="apply the changes")
    ap.add_argument("--damping", action="store_true",
                    help="also write damping/frictionloss onto each joint (changes physics)")
    ap.add_argument("--prune-classes", action="store_true",
                    help="remove default classes that nothing references")
    args = ap.parse_args()

    root = args.root.resolve()
    params = yaml.safe_load((root / "params" / "joints.yaml").read_text(encoding="utf-8"))

    total = 0
    for side in params["meta"]["sides"]:
        path = root / "mujoco" / f"DexHand021pro_urdf_{side}.xml"
        changes = sync_file(path, params, side, args.write, args.damping, args.prune_classes)
        print(f"\n{path.relative_to(root)}: {len(changes)} line(s) changed")
        for line in changes:
            print(line)
        total += len(changes)

    if not total:
        print("\nnothing to do -- MJCF already matches params/joints.yaml")
    elif args.write:
        print(f"\nwrote {total} line(s); run scripts/validate_models.py to confirm")
    else:
        print(f"\ndry run: {total} line(s) would change, re-run with --write to apply")
    if not args.damping:
        print("note: damping/frictionloss not touched (pass --damping to sync them)")
        if args.prune_classes:
            print("warning: --prune-classes without --damping removes the class definitions; "
                  "the values then only exist in params/joints.yaml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
