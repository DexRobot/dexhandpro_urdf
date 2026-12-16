#!/usr/bin/env python3
"""Generate Isaac Sim import artifacts from urdf/ and params/joints.yaml.

Two things stand between this package and a usable Isaac import:

1. Mesh paths. urdf/ uses package://021pro_Ass_urdf/meshes/..., which is a ROS
   convention. Isaac's URDF importer is not a ROS tool, so the meshes have to be
   addressed relative to the URDF file or by absolute file:// URL. This script
   rewrites them (nothing else changes).

2. Drive gains. Isaac reads joint limits from the URDF (effort -> maxForce,
   velocity -> maxVelocity) but stiffness and damping are not part of URDF at
   all, so they have to be applied separately. This script also emits
   drive_config.json, which carries the stiffness/damping (kp/kv) from
   params/joints.yaml next to the effort and velocity that Isaac will pick up.

    python scripts/make_isaac_urdf.py                # write isaac/
    python scripts/make_isaac_urdf.py --absolute     # file:// URLs instead of relative
    python scripts/make_isaac_urdf.py --check        # verify an existing isaac/ dir

Relative paths are the default: they carry no URL-scheme ambiguity, survive a
moved checkout, and Isaac resolves them against the URDF's own directory. Use
--absolute only if the importer turns out not to resolve relative paths.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import params as P  # noqa: E402

MESH_RE = re.compile(r'filename="package://[^"/]+/meshes/(?P<name>[^"]+)"')


def mesh_ref(root: Path, isaac_dir: Path, name: str, absolute: bool) -> str:
    target = root / "meshes" / name
    if absolute:
        return target.resolve().as_uri()          # file:///D:/.../meshes/x.STL
    # relative to the URDF, which lives in isaac/
    return "../meshes/" + name


def rewrite_urdf(root: Path, src: Path, dst: Path, absolute: bool) -> tuple[str, int]:
    text = src.read_text(encoding="utf-8")
    count = 0

    def sub(match: re.Match) -> str:
        nonlocal count
        count += 1
        return 'filename="{}"'.format(
            mesh_ref(root, dst.parent, match.group("name"), absolute))

    out = MESH_RE.sub(sub, text)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(out, encoding="utf-8", newline="")
    return out, count


def check_meshes(root: Path, urdf: Path, rep: list[str]) -> int:
    """Every mesh reference in the generated URDF must resolve on disk."""
    robot = ET.parse(urdf).getroot()
    checked = 0
    for mesh in robot.iter("mesh"):
        filename = mesh.get("filename")
        if filename.startswith("file://"):
            target = Path(filename[len("file://"):].lstrip("/"))
        else:
            target = (urdf.parent / filename).resolve()
        if not target.exists():
            rep.append("{}: missing {}".format(urdf.name, target))
        checked += 1
    return checked


def drive_config(params: dict, resolved: dict) -> dict:
    """Per-joint drive settings, in the terms Isaac uses."""
    classes = params["classes"]
    joints = []
    for suffix, entry in resolved.items():
        cls = classes[entry["class"]]
        joints.append({
            "suffix": suffix,
            "class": entry["class"],
            "scope": entry["scope"],
            "lower_rad": entry["lower"],
            "upper_rad": entry["upper"],
            "effort_nm": entry["effort"],               # -> drive maxForce
            "velocity_rad_s": entry["velocity_rad"],    # -> drive maxVelocity
            "stiffness": cls["kp"],                     # not in URDF; set in Isaac
            # isaac_damping (zeta ~ 1), not kv: PhysX's implicit drive saturates
            # when kv is large against the finger inertia.  See params/joints.yaml.
            "damping": cls.get("isaac_damping", cls["kv"]),   # not in URDF; set in Isaac
            "velocity_source": entry["source"],
            "coupled_with": entry["coupled_with"],
        })
    return {
        "note": "effort/velocity also live in the URDF and are read by the Isaac "
                "URDF importer; stiffness/damping are not part of URDF and must be "
                "applied in Isaac (see isaac/README.md).",
        "velocity_policy": params.get("velocity_policy", "min"),
        "joints": joints,
    }


def contact_excludes(root: Path) -> dict:
    """The MJCF's contact excludes, as link pairs, for Isaac's self-collision setup."""
    out: dict[str, list[list[str]]] = {}
    for side in ("left", "right"):
        path = root / "mujoco" / f"DexHand021pro_urdf_{side}.xml"
        if not path.exists():
            continue
        pairs = [[e.get("body1"), e.get("body2")] for e in ET.parse(path).getroot().iter("exclude")]
        out[side] = pairs
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--out-dir", type=Path, default=None,
                    help="default: <root>/isaac")
    ap.add_argument("--absolute", action="store_true",
                    help="emit absolute file:// mesh URLs instead of relative paths")
    ap.add_argument("--check", action="store_true",
                    help="only verify an existing output directory")
    args = ap.parse_args()

    root = args.root.resolve()
    out_dir = (args.out_dir or (root / "isaac")).resolve()
    params = P.load(root)
    resolved = P.resolve(params)

    problems: list[str] = []

    if not args.check:
        for side in params["meta"]["sides"]:
            src = root / "urdf" / f"DexHand021pro_urdf_{side}.urdf"
            dst = out_dir / f"DexHand021pro_urdf_{side}.urdf"
            _, count = rewrite_urdf(root, src, dst, args.absolute)
            print("{}: {} mesh reference(s) rewritten{}".format(
                dst.relative_to(root), count,
                " to file:// URLs" if args.absolute else " to relative paths"))

        (out_dir / "drive_config.json").write_text(
            json.dumps(drive_config(params, resolved), indent=2), encoding="utf-8")
        (out_dir / "contact_excludes.json").write_text(
            json.dumps(contact_excludes(root), indent=2), encoding="utf-8")
        print("{}: drive_config.json, contact_excludes.json".format(out_dir.relative_to(root)))

    print("\n--- checks ---")
    for side in params["meta"]["sides"]:
        urdf = out_dir / f"DexHand021pro_urdf_{side}.urdf"
        if not urdf.exists():
            problems.append("{} missing".format(urdf))
            continue
        checked = check_meshes(root, urdf, problems)
        robot = ET.parse(urdf).getroot()
        movable = [j for j in robot.findall("joint") if j.get("type") == "revolute"]
        fixed = [j for j in robot.findall("joint") if j.get("type") == "fixed"]
        no_mesh = [j.get("name") for j in movable
                   if j.find("limit").get("effort") == "0"]
        print("  {}: {} mesh refs resolve, {} links, {} revolute + {} fixed joints".format(
            urdf.name, checked, len(robot.findall("link")), len(movable), len(fixed)))
        if len(movable) != 23:
            problems.append("{}: {} revolute joints, expected 23".format(urdf.name, len(movable)))
        if no_mesh:
            print("    joints still at effort=0 (out of scope): {}".format(", ".join(no_mesh)))

    if problems:
        print("\nproblems:")
        for item in problems:
            print("  " + item)
        return 1
    print("\nOK -- import isaac/{} in Isaac Sim; see isaac/README.md".format(
        "DexHand021pro_urdf_right.urdf"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
