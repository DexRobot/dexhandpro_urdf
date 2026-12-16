#!/usr/bin/env python3
"""Inject params/joints.yaml into the URDFs exported by SW2URDF.

The exporter always writes <limit ... effort="0" velocity="0"/>, which leaves
every joint undriven in any simulator. This script overwrites those values (and
the limits) from params/joints.yaml so a fresh export can be re-fixed with one
command instead of manual edits that would be lost on the next export.

Edits are line-based and only touch lines whose values actually change, so the
diff stays minimal and the rest of the generated file is untouched.

    python scripts/apply_params_to_urdf.py            # dry run, show what would change
    python scripts/apply_params_to_urdf.py --write    # apply
    python scripts/apply_params_to_urdf.py --write --velocity-policy max
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _params as P  # noqa: E402

LIMIT_RE = re.compile(r"^(?P<indent>\s*)<limit\s(?P<attrs>[^/>]*)/>\s*$")
JOINT_RE = re.compile(r'<joint\s+name="(?P<name>[^"]+)"')
ATTR_RE = r'(?P<pre>\b{key}\s*=\s*")(?P<val>[^"]*)(?P<post>")'


def fmt(value: float) -> str:
    """Compact number formatting: 1.5, 0, -3.1, 2.24813."""
    if value == int(value):
        return str(int(value))
    return f"{value:.9g}"


def read_attr(text: str, key: str) -> str | None:
    match = re.search(ATTR_RE.format(key=re.escape(key)), text)
    return match.group("val") if match else None


def set_attr(line: str, key: str, value: float) -> str:
    """Replace an attribute value, but only when the number really differs.

    Keeping the original text otherwise means a value written as -0.279252680
    is not reformatted to -0.27925268, so the diff shows only real changes.
    """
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


def patch_urdf(path: Path, resolved: dict, write: bool) -> tuple[list[str], list[str]]:
    """Return (changes, skipped) for one URDF."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    changes: list[str] = []
    skipped: list[str] = []
    current: str | None = None

    for index, line in enumerate(lines):
        joint = JOINT_RE.search(line)
        if joint:
            name = joint.group("name")
            current = name[2:] if name[:2] in ("r_", "l_") else name
            continue
        if current is None or current not in resolved:
            continue

        match = LIMIT_RE.match(line.rstrip("\n"))
        if not match:
            continue

        entry = resolved[current]
        attrs = match.group("attrs")
        new_attrs = set_attr(attrs, "lower", entry["lower"])
        new_attrs = set_attr(new_attrs, "upper", entry["upper"])
        if entry["effort"] is not None:
            new_attrs = set_attr(new_attrs, "effort", float(entry["effort"]))
        if entry["velocity_rad"] is not None:
            new_attrs = set_attr(new_attrs, "velocity", entry["velocity_rad"])

        if entry["effort"] is None or entry["velocity_rad"] is None:
            missing = [k for k, v in (("effort", entry["effort"]),
                                      ("velocity", entry["velocity_rad"])) if v is None]
            if entry["scope"] == "external":
                skipped.append(f"  {current}: out of scope (arm-side joint, "
                               f"no {'/'.join(missing)} expected)")
            else:
                skipped.append(f"  {current}: no {'/'.join(missing)} in params (left as-is)")

        if new_attrs != attrs:
            changes.append(f"  {current}: {attrs.strip()}  ->  {new_attrs.strip()}")
            lines[index] = f"{match.group('indent')}<limit {new_attrs}/>\n"
        current = None

    if write and changes:
        path.write_text("".join(lines), encoding="utf-8", newline="")
    return changes, skipped


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--write", action="store_true", help="apply the changes")
    ap.add_argument("--velocity-policy", choices=P.POLICIES,
                    help="override params/joints.yaml velocity_policy for this run")
    ap.add_argument("--quiet", action="store_true", help="summary only")
    args = ap.parse_args()

    root = args.root.resolve()
    params = P.load(root)
    if args.velocity_policy:
        params["velocity_policy"] = args.velocity_policy
    resolved = P.resolve(params)
    print(f"velocity_policy = {P.policy(params)}")

    total = 0
    all_skipped: set[str] = set()
    for side in params["meta"]["sides"]:
        path = root / "urdf" / f"DexHand021pro_urdf_{side}.urdf"
        changes, skipped = patch_urdf(path, resolved, args.write)
        print(f"\n{path.relative_to(root)}: {len(changes)} line(s) changed")
        if not args.quiet:
            for line in changes:
                print(line)
        total += len(changes)
        all_skipped.update(skipped)

    if all_skipped:
        print(f"\n--- left as-is ({len(all_skipped)} joints) ---")
        for line in sorted(all_skipped):
            print(line)

    provisional = sorted(s for s, e in resolved.items()
                         if e["source"] != "measured"
                         and (e["effort"] is not None or e["velocity_rad"] is not None))
    if provisional:
        print(f"\n--- PROVISIONAL values in play ({len(provisional)} joints) ---")
        print("  source != measured; see params/joints.yaml for the derivation:")
        print("   ", ", ".join(provisional))

    if not total:
        print("\nnothing to do -- URDF already matches params/joints.yaml")
    elif args.write:
        print(f"\nwrote {total} line(s); run scripts/validate_models.py to confirm")
    else:
        print(f"\ndry run: {total} line(s) would change, re-run with --write to apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
