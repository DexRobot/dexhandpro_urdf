#!/usr/bin/env python3
"""Minimal Isaac Sim verification for the DexHand021pro URDF.

Run with Isaac Sim's own python (headless by default):

    D:\\IsaacSim\\python.bat isaac\\verify_isaac.py
    D:\\IsaacSim\\python.bat isaac\\verify_isaac.py --side left
    D:\\IsaacSim\\python.bat isaac\\verify_isaac.py --visual        # open the GUI
    D:\\IsaacSim\\python.bat isaac\\verify_isaac.py --hold-seconds 5
    D:\\IsaacSim\\python.bat isaac\\verify_isaac.py --self-collision
    D:\\IsaacSim\\python.bat isaac\\verify_isaac.py --self-collision --save-usd isaac\\DexHand021pro_right_configured.usd

What it does:
  1. starts Isaac Sim
  2. imports isaac/DexHand021pro_urdf_<side>.urdf
  3. reports what came in: links, joints, masses, limits, and which attributes
     the importer wrote the URDF effort / velocity limits to
  4. (--self-collision only) turns articulation self-collision on, applies the
     168 rest-pose exclude pairs from contact_excludes.json as USD filtered
     pairs, and shrinks PhysX contactOffset/restOffset so adjacent fingers
     (1 mm apart at rest) collide only when they actually touch
  5. applies the drive gains from isaac/drive_config.json (stiffness, damping,
     maxForce) and sets every joint target to 0
  6. holds the zero pose for --hold-seconds and reports the tracking error

Writes a JSON summary next to this file (verify_report.json) and exits non-zero
if the articulation did not hold its pose.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def log(*parts):
    print("[verify]", *parts, flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--side", choices=["left", "right"], default="right")
    ap.add_argument("--visual", action="store_true", help="run with the GUI instead of headless")
    ap.add_argument("--hold-seconds", type=float, default=3.0)
    ap.add_argument("--sweep", action="store_true",
                    help="after the hold, move one joint and report the response")
    ap.add_argument("--dx12", action="store_true",
                    help="use DirectX 12 instead of Vulkan (--/app/vulkan=false)")
    ap.add_argument("--no-collision", action="store_true",
                    help="disable every collider after import (diagnostic)")
    ap.add_argument("--self-collision", action="store_true",
                    help="enable articulation self-collision with the rest-pose "
                         "excludes and small contact offsets (needed for finger-finger / "
                         "finger-palm contact; off by default)")
    ap.add_argument("--contact-offset", type=float, default=0.0002,
                    help="PhysX contactOffset in metres for --self-collision (default 0.0002)")
    ap.add_argument("--rest-offset", type=float, default=0.0,
                    help="PhysX restOffset in metres for --self-collision (default 0.0)")
    ap.add_argument("--save-usd", type=Path, default=None,
                    help="save the fully configured stage (self-collision, filtered pairs, "
                         "contact offsets, drive gains) to this .usd path after the validation run")
    ap.add_argument("--out", type=Path, default=HERE / "verify_report.json")
    args = ap.parse_args()

    # Import SimulationApp before any pxr / omni module (required by Isaac Sim).
    from isaacsim.simulation_app import SimulationApp
    launch = {"headless": not args.visual}
    if args.dx12:
        launch["extra_args"] = ["--/app/vulkan=false"]
    app = SimulationApp(launch)
    log("Isaac Sim started, headless =", not args.visual, "dx12 =", args.dx12)

    import omni.kit.commands
    import omni.timeline
    import omni.usd
    from pxr import PhysxSchema, Usd, UsdPhysics

    ctx = omni.usd.get_context()
    ctx.new_stage()
    for _ in range(10):
        app.update()

    urdf = HERE / "DexHand021pro_urdf_{}.urdf".format(args.side)
    if not urdf.exists():
        log("missing", urdf)
        app.close()
        return 2

    # --- import ---------------------------------------------------------
    status, cfg = omni.kit.commands.execute("URDFCreateImportConfig")
    cfg.set_merge_fixed_joints(False)       # keep the 10 fixed tactile links
    cfg.set_fix_base(True)                  # hand fixed in space
    cfg.set_self_collision(False)           # first check: no self collision
    cfg.set_make_default_prim(True)
    cfg.set_create_physics_scene(True)
    cfg.set_collision_from_visuals(False)
    cfg.set_default_drive_type(1)           # 1 = force drive
    cfg.set_default_drive_strength(100.0)
    cfg.set_default_position_drive_damping(10.0)

    log("importing", urdf.relative_to(ROOT))
    result = omni.kit.commands.execute(
        "URDFParseAndImportFile", urdf_path=str(urdf), import_config=cfg)
    log("import command returned:", result)
    for _ in range(30):
        app.update()

    stage = ctx.get_stage()
    if stage is None:
        log("no stage after import")
        app.close()
        return 2

    # --- inventory ------------------------------------------------------
    revolute = [p for p in stage.Traverse() if p.IsA(UsdPhysics.RevoluteJoint)]
    fixed = [p for p in stage.Traverse() if p.IsA(UsdPhysics.FixedJoint)]
    roots = [p for p in stage.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    total_mass = 0.0
    for prim in stage.Traverse():
        if prim.HasAPI(UsdPhysics.MassAPI):
            attr = prim.GetAttribute("physics:mass")
            if attr:
                value = attr.Get()
                if value:
                    total_mass += value

    log("articulation roots:", [str(p.GetPath()) for p in roots] or "(none)")
    log("revolute joints:", len(revolute), " fixed joints:", len(fixed),
        " total mass: {:.3f} kg".format(total_mass))

    if not roots:
        log("no articulation root -- import failed")
        app.close()
        return 2

    # Self-collision: the importer's self_collision flag does not always land on
    # the articulation. Off by default -- enough to check kinematics, drive gains
    # and gravity holding. On (--self-collision): enabling alone makes the hand
    # jitter/jam because the rest pose has overlapping parts and PhysX's default
    # contactOffset treats the 1 mm gap between adjacent fingers as contact, so
    # setup_self_collision.apply() also filters the 168 exclude pairs and
    # shrinks contact/rest offsets.
    self_collision_setup = None
    if args.self_collision:
        sys.path.insert(0, str(HERE))
        import setup_self_collision as SC  # noqa: E402
        self_collision_setup = SC.apply(
            stage, side=args.side,
            contact_offset=args.contact_offset,
            rest_offset=args.rest_offset,
            log=log)
        log("self-collision enabled: {} root(s), {} of {} exclude pairs matched, "
            "{} collider(s) at contactOffset={} m restOffset={} m".format(
                len(self_collision_setup["self_collision_roots"]),
                self_collision_setup["exclude_pairs_matched"],
                self_collision_setup["exclude_pairs"],
                self_collision_setup["colliders_tuned"],
                args.contact_offset, args.rest_offset))
    else:
        for root in roots:
            api = PhysxSchema.PhysxArticulationAPI.Get(stage, root.GetPath())
            if api is None:
                api = PhysxSchema.PhysxArticulationAPI.Apply(root)
            attr = api.GetEnabledSelfCollisionsAttr()
            before = None if attr is None else attr.Get()
            api.CreateEnabledSelfCollisionsAttr(False)
            log("self-collision on {}: was {}, set False".format(root.GetPath(), before))

    if args.no_collision:
        count = 0
        for prim in stage.Traverse():
            if prim.HasAPI(UsdPhysics.CollisionAPI):
                UsdPhysics.CollisionAPI(prim).CreateCollisionEnabledAttr().Set(False)
                count += 1
        log("disabled collision on {} prims".format(count))

    # Show what the importer did with effort / velocity on a few joints.
    def show(prim):
        values = {}
        for attr_name in ("drive:angular:physics:maxForce",
                          "physxJoint:maxJointVelocity",
                          "physics:lowerLimit", "physics:upperLimit",
                          "drive:angular:physics:type"):
            attr = prim.GetAttribute(attr_name)
            values[attr_name.split(":")[-1]] = None if attr is None else attr.Get()
        log("   {:<18s} maxForce={} maxJointVelocity={} limits=[{}, {}] type={}".format(
            prim.GetName(), values["maxForce"], values["maxJointVelocity"],
            values["lowerLimit"], values["upperLimit"], values["type"]))

    by_name = {p.GetName(): p for p in revolute}
    log("imported limits (URDF effort/velocity -> drive attributes):")
    for name in ("r_arm_joint6", "r_if_mpr_joint", "r_if_pip_joint", "r_if_mpp_joint"):
        if name in by_name:
            show(by_name[name])

    # --- apply drive gains from drive_config.json ------------------------
    # USD angular quantities are in DEGREES (limits are +-177.6 for +-3.1 rad),
    # so the rad-based gains from params/joints.yaml are divided by 57.2958.
    RAD2DEG = 57.29577951308232
    config = json.loads((HERE / "drive_config.json").read_text(encoding="utf-8"))
    by_suffix = {j["suffix"]: j for j in config["joints"]}

    applied = 0
    skipped = []
    joints = {}
    for prim in revolute:
        name = prim.GetName()
        if len(name) < 3 or name[:2] not in ("l_", "r_"):
            continue
        entry = by_suffix.get(name[2:])
        if entry is None:
            skipped.append(name)
            continue
        drive = UsdPhysics.DriveAPI.Get(prim, "angular")
        if drive is None:
            drive = UsdPhysics.DriveAPI.Apply(prim, "angular")
        if entry["stiffness"] is not None:
            drive.CreateStiffnessAttr().Set(float(entry["stiffness"]) / RAD2DEG)
        if entry["damping"] is not None:
            drive.CreateDampingAttr().Set(float(entry["damping"]) / RAD2DEG)
        if entry["effort_nm"] is not None:
            drive.CreateMaxForceAttr().Set(float(entry["effort_nm"]))
        try:
            drive.CreateTypeAttr().Set("force")
        except Exception as exc:  # noqa: BLE001 - attribute may not exist
            log("could not set drive type on", name, exc)
        drive.CreateTargetPositionAttr().Set(0.0)    # degrees
        joints[name] = (prim, entry)
        applied += 1

    log("drives applied to {} joints (force mode, target 0 deg)".format(applied))
    if skipped:
        log("joints without a config entry:", skipped)
    probe = joints.get("r_if_mpr_joint")
    if probe:
        d2 = UsdPhysics.DriveAPI.Get(probe[0], "angular")
        log("after apply: r_if_mpr type={} stiffness={} damping={} maxForce={}".format(
            d2.GetTypeAttr().Get(), d2.GetStiffnessAttr().Get(),
            d2.GetDampingAttr().Get(), d2.GetMaxForceAttr().Get()))

    # --- hold the zero pose ----------------------------------------------
    timeline = omni.timeline.get_timeline_interface()
    timeline.play()

    def snapshot():
        errs, vels = {}, {}
        for name, (prim, entry) in joints.items():
            pa = prim.GetAttribute("state:angular:physics:position")
            va = prim.GetAttribute("state:angular:physics:velocity")
            errs[name] = None if pa is None else float(pa.Get())
            vels[name] = None if va is None else float(va.Get())
        return errs, vels

    start = timeline.get_current_time()
    checkpoints = []
    next_mark = 1.0
    # Track per-joint min/max over the last second to tell a static offset from
    # an oscillation that happens to alias with the 1 s sampling.
    lo = {name: float("inf") for name in joints}
    hi = {name: float("-inf") for name in joints}
    last_window = 1.0
    while timeline.get_current_time() - start < args.hold_seconds:
        app.update()
        elapsed = timeline.get_current_time() - start
        if elapsed > args.hold_seconds - last_window:
            for name, (prim, entry) in joints.items():
                pa = prim.GetAttribute("state:angular:physics:position")
                if pa is not None:
                    val = float(pa.Get())
                    lo[name] = min(lo[name], val)
                    hi[name] = max(hi[name], val)
        if elapsed >= next_mark:
            errs, vels = snapshot()
            worst = max((abs(v) for v in errs.values() if v is not None), default=0.0)
            log("  t={:.0f}s  max|error|={:.2f} deg".format(elapsed, worst))
            checkpoints.append({"t": round(elapsed, 2), "max_abs_err_deg": worst})
            next_mark += 1.0
    timeline.pause()
    held = timeline.get_current_time() - start
    log("held for {:.1f} s of sim time".format(held))

    swings = {name: hi[name] - lo[name] for name in joints if hi[name] != float("-inf")}
    if swings:
        biggest = max(swings.items(), key=lambda kv: kv[1])
        log("position swing over the last second: max {:.4f} deg at {}".format(
            biggest[1], biggest[0]))
        for name, swing in sorted(swings.items(), key=lambda kv: -kv[1])[:4]:
            log("   {:24s} swing={:.4f} deg".format(name, swing))

    # state:angular:physics:position is in degrees
    errors_deg, velocities_deg = snapshot()

    measured = {k: v for k, v in errors_deg.items() if v is not None}
    if measured:
        worst = max(measured.items(), key=lambda kv: abs(kv[1]))
        max_err_deg = abs(worst[1])
        max_err = max_err_deg / RAD2DEG
        log("tracking error over {} joints: max {:.2f} deg ({:.4f} rad) at {}".format(
            len(measured), max_err_deg, max_err, worst[0]))
        for name, value in sorted(measured.items(), key=lambda kv: -abs(kv[1]))[:6]:
            vel = velocities_deg.get(name)
            log("   {:24s} {:+.2f} deg   velocity={}".format(
                name, value, "n/a" if vel is None else "{:.3f} deg/s".format(vel)))
        max_vel = max((abs(v) for v in velocities_deg.values() if v is not None), default=0.0)
        log("max |velocity| at end: {:.3f} deg/s".format(max_vel))
    else:
        max_err = None
        max_err_deg = None
        log("could not read state:angular:physics:position on the joint prims")

    # --- optional sweep ----------------------------------------------------
    sweep = None
    if args.sweep and measured:
        name = next((n for n in joints if n.endswith("if_mpr_joint")), None) or next(iter(joints))
        prim, entry = joints[name]
        drive = UsdPhysics.DriveAPI.Get(prim, "angular")
        target_deg = 28.6479                      # 0.5 rad
        drive.GetTargetPositionAttr().Set(target_deg)
        timeline.play()
        start = timeline.get_current_time()
        while timeline.get_current_time() - start < 2.0:
            app.update()
        timeline.pause()
        attr = prim.GetAttribute("state:angular:physics:position")
        value = attr.Get() if attr else None
        sweep = {"joint": name, "target_deg": target_deg,
                 "position_deg": value,
                 "position_rad": None if value is None else value / RAD2DEG}
        log("sweep", name, "->", sweep)
        drive.GetTargetPositionAttr().Set(0.0)

    report = {
        "side": args.side,
        "isaac_version_requested": "5.1.0",
        "revolute_joints": len(revolute),
        "fixed_joints": len(fixed),
        "total_mass_kg": round(total_mass, 4),
        "drives_applied": applied,
        "self_collision": bool(args.self_collision),
        "self_collision_setup": self_collision_setup,
        "hold_seconds": args.hold_seconds,
        "max_tracking_error_deg": max_err_deg,
        "max_tracking_error_rad": max_err,
        "joint_errors_deg": errors_deg,
        "joint_velocities_deg_s": velocities_deg,
        "position_swing_last_second_deg": swings,
        "hold_checkpoints": checkpoints,
        "sweep": sweep,
    }
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log("wrote", args.out)

    # --- save the configured stage (optional) -----------------------------
    # Must run last: save_as_stage() re-roots the stage context and expires the
    # prim handles held in `joints`, so nothing may touch them afterwards.
    if args.save_usd is not None:
        out_usd = args.save_usd.resolve()
        out_usd.parent.mkdir(parents=True, exist_ok=True)
        # Drop the importer's empty world/visuals + world/collisions wrappers:
        # they carry a dangling internal reference and make the saved USD emit
        # an "unresolved reference" warning every time it is opened.
        removed = 0
        for prim in stage.Traverse():
            if prim.GetName() != "world":
                continue
            for child in list(prim.GetChildren()):
                if child.GetName() in ("visuals", "collisions") and not child.GetChildren():
                    stage.RemovePrim(child.GetPath())
                    removed += 1
        if removed:
            log("removed {} empty world wrapper prim(s)".format(removed))
        if omni.usd.get_context().save_as_stage(str(out_usd)):
            log("saved configured stage:", out_usd)
        else:
            log("save_as_stage failed:", out_usd)

    app.close()
    if max_err is None:
        return 1
    return 0 if max_err < 0.15 else 1


if __name__ == "__main__":
    sys.exit(main())
