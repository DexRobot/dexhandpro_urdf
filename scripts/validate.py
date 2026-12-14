#!/usr/bin/env python3
"""Validate the DexHand021pro URDF / MJCF package.

Checks XML well-formedness, kinematic tree structure, inertial sanity, mesh
existence, and that urdf/, mujoco/ and params/joints.yaml all agree.

    python scripts/validate.py [--root DIR] [--strict] [--no-mujoco]

Exit code 0 when no ERROR is found, 1 otherwise. Warnings never fail the run
unless --strict is given.
"""

from __future__ import annotations

import argparse
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import params as P
except ImportError:  # pragma: no cover
    P = None

ERROR, WARN, INFO = "ERROR", "WARN", "INFO"
TOL = 1e-6


class Report:
    def __init__(self) -> None:
        self.items: list[tuple[str, str, str]] = []

    def add(self, level: str, area: str, msg: str) -> None:
        self.items.append((level, area, msg))

    def count(self, level: str) -> int:
        return sum(1 for item in self.items if item[0] == level)

    def dump(self) -> None:
        for level in (ERROR, WARN, INFO):
            rows = [i for i in self.items if i[0] == level]
            if not rows:
                continue
            print(f"\n--- {level} ({len(rows)}) ---")
            for _, area, msg in rows:
                print(f"  [{area}] {msg}")


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def sides_from(root: Path) -> list[str]:
    """Derive available sides from the urdf/ directory."""
    return sorted(p.stem.rsplit("_", 1)[-1] for p in (root / "urdf").glob("*.urdf"))


def mesh_path_of(root: Path, filename: str) -> Path:
    """Resolve a URDF mesh filename (package:// or file:// or relative)."""
    if filename.startswith("package://"):
        # package://<pkg>/meshes/<file> -> <root>/meshes/<file>
        rest = filename[len("package://"):]
        return root / rest.split("/", 1)[1]
    if filename.startswith("file://"):
        return Path(filename[len("file://"):])
    return root / filename


def inertia_ok(ixx: float, ixy: float, ixz: float,
               iyy: float, iyz: float, izz: float) -> tuple[bool, str]:
    """Positive definite plus the triangle inequality, as MuJoCo requires."""
    # principal minors of [[ixx,ixy,ixz],[ixy,iyy,iyz],[ixz,iyz,izz]]
    m00 = ixx
    m01 = ixx * iyy - ixy * ixy
    m02 = (ixx * iyy * izz + 2 * ixy * iyz * ixz
           - ixx * iyz * iyz - iyy * ixz * ixz - izz * ixy * ixy)
    if m00 <= 0 or m01 <= 0 or m02 <= 0:
        return False, "not positive definite"
    worst = min(ixx + iyy - izz, iyy + izz - ixx, izz + ixx - iyy)
    if worst < -1e-9:
        return False, f"triangle inequality violated (margin {worst:.3e})"
    return True, ""


def parse_urdf(path: Path):
    robot = ET.parse(path).getroot()
    links = {l.get("name"): l for l in robot.findall("link")}
    joints = {j.get("name"): j for j in robot.findall("joint")}
    return robot, links, joints


def parse_mjcf(path: Path):
    mj = ET.parse(path).getroot()
    joints, actuators = {}, {}
    for j in mj.find("worldbody").iter("joint"):
        joints[j.get("name")] = j
    actuator_el = mj.find("actuator")
    for a in actuator_el.iter("position"):
        actuators[a.get("name")] = a
    return mj, joints, actuators


# --------------------------------------------------------------------------- #
# checks
# --------------------------------------------------------------------------- #

def check_wellformed(root: Path, rep: Report) -> None:
    files = sorted((root / "urdf").glob("*.urdf")) + sorted((root / "mujoco").glob("*.xml"))
    for path in files:
        try:
            ET.parse(path)
        except ET.ParseError as exc:
            rep.add(ERROR, "xml", f"{path.relative_to(root)}: {exc}")
        else:
            rep.add(INFO, "xml", f"{path.relative_to(root)}: well-formed")


def check_structure(root: Path, side: str, rep: Report) -> None:
    path = root / "urdf" / f"DexHand021pro_urdf_{side}.urdf"
    _, links, joints = parse_urdf(path)

    for name, j in joints.items():
        for role in ("parent", "child"):
            ref = j.find(role)
            if ref is None or ref.get("link") not in links:
                rep.add(ERROR, "tree", f"{side}: joint {name} {role} link missing")
        if j.get("type") not in ("revolute", "fixed", "continuous", "prismatic", "floating", "planar"):
            rep.add(ERROR, "tree", f"{side}: joint {name} has unknown type {j.get('type')!r}")

    children = {j.find("child").get("link") for j in joints.values() if j.find("child") is not None}
    roots = [n for n in links if n not in children]
    if len(roots) != 1:
        rep.add(ERROR, "tree", f"{side}: expected exactly one root link, found {sorted(roots)}")
    elif roots[0] != "world":
        rep.add(WARN, "tree", f"{side}: root link is {roots[0]!r}, expected 'world'")

    # every link must be reachable from the root
    children_of: dict[str, list[str]] = {}
    for j in joints.values():
        parent, child = j.find("parent"), j.find("child")
        if parent is not None and child is not None:
            children_of.setdefault(parent.get("link"), []).append(child.get("link"))
    seen, stack = set(), list(roots)
    while stack:
        link = stack.pop()
        if link in seen:
            rep.add(ERROR, "tree", f"{side}: link {link!r} reachable twice -> cycle")
            continue
        seen.add(link)
        stack.extend(children_of.get(link, []))
    orphans = sorted(set(links) - seen)
    if orphans:
        rep.add(ERROR, "tree", f"{side}: orphan links {orphans}")

    movable = [n for n, j in joints.items() if j.get("type") == "revolute"]
    if len(movable) != 23:
        rep.add(WARN, "tree", f"{side}: {len(movable)} revolute joints, expected 23")
    rep.add(INFO, "tree", f"{side}: {len(links)} links, {len(joints)} joints "
                            f"({len(movable)} revolute, {len(joints) - len(movable)} fixed)")


def check_inertia(root: Path, side: str, rep: Report) -> None:
    path = root / "urdf" / f"DexHand021pro_urdf_{side}.urdf"
    _, links, joints = parse_urdf(path)
    # the root link has no parent joint and legitimately carries no inertia
    children = {j.find("child").get("link") for j in joints.values() if j.find("child") is not None}
    roots = {n for n in links if n not in children}
    for name, link in links.items():
        inert = link.find("inertial")
        if inert is None:
            if name not in roots:
                rep.add(WARN, "inertia", f"{side}: link {name} has no <inertial>")
            continue
        mass = float(inert.find("mass").get("value"))
        if mass <= 0:
            rep.add(ERROR, "inertia", f"{side}: link {name} mass={mass}")
        el = inert.find("inertia")
        vals = {k: float(el.get(k)) for k in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")}
        ok, why = inertia_ok(**vals)
        if not ok:
            rep.add(ERROR, "inertia", f"{side}: link {name} inertia {why}")


def check_meshes(root: Path, side: str, rep: Report) -> None:
    path = root / "urdf" / f"DexHand021pro_urdf_{side}.urdf"
    _, links, _ = parse_urdf(path)
    missing, checked = [], set()
    for name, link in links.items():
        for tag in ("visual", "collision"):
            for el in link.findall(tag):
                mesh = el.find("geometry/mesh")
                if mesh is None:
                    continue
                filename = mesh.get("filename")
                target = mesh_path_of(root, filename)
                checked.add(str(target))
                if not target.exists():
                    missing.append(f"{name}/{tag}: {filename}")
    for item in missing:
        rep.add(ERROR, "mesh", f"{side}: missing {item}")
    rep.add(INFO, "mesh", f"{side}: {len(checked)} mesh files referenced, {len(missing)} missing")


def check_params(root: Path, rep: Report) -> dict | None:
    """Load params/joints.yaml and compare it against urdf/ and mujoco/."""
    path = root / "params" / "joints.yaml"
    if P is None or yaml is None:
        rep.add(WARN, "params", "PyYAML not installed, skipping parameter checks")
        return None
    if not path.exists():
        rep.add(WARN, "params", "params/joints.yaml not found, skipping parameter checks")
        return None

    params = P.load(root)
    classes = params["classes"]
    resolved = P.resolve(params)
    entries = {s: e["entry"] for s, e in resolved.items()}
    if len(entries) != 23:
        rep.add(WARN, "params", f"joints.yaml lists {len(entries)} joints, expected 23")
    rep.add(INFO, "params", f"velocity_policy = {P.policy(params)}")

    # coupled (follower) joints must carry the same effort and velocity
    for suffix, entry in resolved.items():
        other = entry["coupled_with"]
        if not other:
            continue
        mate = resolved.get(other)
        if mate is None:
            rep.add(ERROR, "params", f"{suffix}: coupled_with {other} is not in joints.yaml")
            continue
        for key in ("effort", "velocity_rad"):
            if entry[key] != mate[key]:
                rep.add(ERROR, "params", f"{suffix}: {key}={entry[key]} != coupled {other} "
                                        f"{key}={mate[key]}")

    for side in params["meta"]["sides"]:
        _, links, joints = parse_urdf(root / "urdf" / f"DexHand021pro_urdf_{side}.urdf")
        _, mj_joints, mj_acts = parse_mjcf(root / "mujoco" / f"DexHand021pro_urdf_{side}.xml")
        prefix = side[0] + "_"
        no_effort: list[str] = []
        no_velocity: list[str] = []
        external: list[str] = []

        for suffix, entry in resolved.items():
            full = prefix + suffix
            j = joints.get(full)
            if j is None:
                rep.add(ERROR, "params", f"{side}: {full} missing from URDF")
                continue

            limit = j.find("limit")
            lower, upper = float(limit.get("lower")), float(limit.get("upper"))
            if abs(lower - entry["lower"]) > TOL or abs(upper - entry["upper"]) > TOL:
                rep.add(ERROR, "params", f"{full}: URDF limit ({lower}, {upper}) != "
                                        f"params ({entry['lower']}, {entry['upper']})")

            # effort / velocity: compare when params knows the value, otherwise report.
            # Joints scoped to the host arm are expected to stay at 0 -- not a gap.
            got_effort, got_velocity = float(limit.get("effort")), float(limit.get("velocity"))
            if entry["scope"] == "external":
                external.append(suffix)
            else:
                if entry["effort"] is None:
                    if got_effort == 0:
                        no_effort.append(full)
                elif abs(got_effort - float(entry["effort"])) > TOL:
                    rep.add(ERROR, "params", f"{full}: URDF effort={got_effort} != "
                                            f"params {entry['effort']} (run postprocess.py)")
                if entry["velocity_rad"] is None:
                    if got_velocity == 0:
                        no_velocity.append(full)
                elif abs(got_velocity - entry["velocity_rad"]) > 1e-6:
                    rep.add(ERROR, "params", f"{full}: URDF velocity={got_velocity} != "
                                            f"params {entry['velocity_rad']:.6f} (run postprocess.py)")

            mj = mj_joints.get(full)
            if mj is None:
                rep.add(ERROR, "params", f"{full} missing from MJCF")
                continue
            rng = [float(x) for x in mj.get("range").split()]
            if abs(rng[0] - entry["lower"]) > TOL or abs(rng[1] - entry["upper"]) > TOL:
                rep.add(ERROR, "params", f"{full}: MJCF range {rng} != params "
                                        f"({entry['lower']}, {entry['upper']})")

            act = mj_acts.get(full)
            if act is None:
                rep.add(ERROR, "params", f"{full} has no MJCF actuator")
                continue
            ctrl = [float(x) for x in act.get("ctrlrange").split()]
            if abs(ctrl[0] - rng[0]) > TOL or abs(ctrl[1] - rng[1]) > TOL:
                rep.add(ERROR, "params", f"{full}: ctrlrange {ctrl} != range {rng}")
            want = classes[entry["class"]]
            for attr in ("kp", "kv"):
                got = float(act.get(attr))
                if abs(got - want[attr]) > TOL:
                    rep.add(ERROR, "params", f"{full}: {attr}={got} != params {want[attr]}")

        if no_effort:
            rep.add(WARN, "drive", f"{side}: {len(no_effort)}/{len(resolved)} joints still have "
                                   f"effort=0 (no motor spec yet: "
                                   f"{', '.join(sorted({s[2:] for s in no_effort})[:3])}...)")
        if no_velocity:
            rep.add(WARN, "drive", f"{side}: {len(no_velocity)}/{len(resolved)} joints still have "
                                   f"velocity=0 (no measured speed yet)")
        if external:
            rep.add(INFO, "drive", f"{side}: {len(external)} joint(s) out of scope "
                                   f"({', '.join(sorted(external))}) -- arm-side, "
                                   f"specified by the host robot's URDF")

        extra = sorted(set(mj_acts) - {prefix + s for s in resolved})
        if extra:
            rep.add(ERROR, "params", f"{side}: MJCF actuators not in params: {extra}")

    derived = sorted(s for s, e in resolved.items()
                     if e["source"] not in ("measured",) and e["velocity_deg"] is not None)
    if derived:
        rep.add(WARN, "params", f"{len(derived)} joints use derived (not measured) values: "
                                f"{', '.join(derived)}")
    return params


def check_mjcf_hygiene(root: Path, side: str, rep: Report) -> None:
    """Flag default classes that nothing references, and damping drift."""
    mj = ET.parse(root / "mujoco" / f"DexHand021pro_urdf_{side}.xml").getroot()
    default_el = mj.find("default")
    defined = {d.get("class") for d in default_el.findall("default")} if default_el is not None else set()

    used = set()
    for el in mj.iter():
        for attr in ("class", "childclass"):
            if el.get(attr):
                used.add(el.get(attr))
    unused = sorted(defined - used)
    if unused:
        rep.add(WARN, "mjcf", f"{side}: default classes defined but never applied: {unused} "
                              f"(their damping/frictionloss are not in effect)")

    root_joint = default_el.find("joint") if default_el is not None else None
    if root_joint is not None:
        rep.add(INFO, "mjcf", f"{side}: default joint damping={root_joint.get('damping')} "
                               f"frictionloss={root_joint.get('frictionloss')}")


def check_config(root: Path, rep: Report) -> None:
    cfg = root / "config" / "joint_names_021pro_Ass_urdf.yaml"
    if not cfg.exists() or yaml is None:
        rep.add(WARN, "config", "config/joint_names_*.yaml not readable")
        return
    names = yaml.safe_load(cfg.read_text(encoding="utf-8"))["controller_joint_names"]
    expected = []
    for side in ("left", "right"):
        _, _, joints = parse_urdf(root / "urdf" / f"DexHand021pro_urdf_{side}.urdf")
        expected += [n for n, j in joints.items() if j.get("type") == "revolute"]
    if names != expected:
        only_cfg = sorted(set(names) - set(expected))
        only_urdf = sorted(set(expected) - set(names))
        rep.add(ERROR, "config", f"controller_joint_names mismatch "
                                 f"(config-only {only_cfg}, urdf-only {only_urdf}, order differs)"
                                 if (only_cfg or only_urdf) else
                                 "controller_joint_names order differs from URDF order")
    else:
        rep.add(INFO, "config", f"{len(names)} controller joint names match both URDFs")


def check_mujoco_compile(root: Path, rep: Report) -> None:
    """Compile the MJCFs, which catches mesh/inertia/actuator errors at once."""
    try:
        import mujoco
    except ImportError:
        rep.add(INFO, "mujoco", "mujoco not installed, skipping compile check")
        return
    for path in sorted((root / "mujoco").glob("*.xml")):
        try:
            model = mujoco.MjModel.from_xml_path(str(path))
        except Exception as exc:  # noqa: BLE001 - surface any MuJoCo error
            rep.add(ERROR, "mujoco", f"{path.name}: compile failed: {exc}")
            continue
        rep.add(INFO, "mujoco", f"{path.name}: compiled, nq={model.nq} nu={model.nu} "
                                f"bodies={model.nbody}")


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path,
                    default=Path(__file__).resolve().parent.parent,
                    help="package root (default: parent of scripts/)")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--no-mujoco", action="store_true", help="skip the MuJoCo compile check")
    ap.add_argument("--quiet", action="store_true", help="only print problems")
    args = ap.parse_args()

    root = args.root.resolve()
    rep = Report()
    print(f"validating {root}")

    check_wellformed(root, rep)
    for side in sides_from(root):
        check_structure(root, side, rep)
        check_inertia(root, side, rep)
        check_meshes(root, side, rep)
        check_mjcf_hygiene(root, side, rep)
    check_params(root, rep)
    check_config(root, rep)
    if not args.no_mujoco:
        check_mujoco_compile(root, rep)

    if args.quiet:
        rep.items = [i for i in rep.items if i[0] != INFO]
    rep.dump()

    errors, warnings = rep.count(ERROR), rep.count(WARN)
    print(f"\n{errors} error(s), {warnings} warning(s)")
    if errors or (args.strict and warnings):
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
