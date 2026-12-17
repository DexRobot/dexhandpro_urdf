#!/usr/bin/env python3
"""Post-import self-collision setup for the DexHand021pro Isaac stage.

Importing the URDF leaves the articulation's self-collision off
(``physxArticulation:enabledSelfCollisions = False`` when the importer's
``Self Collision`` option is unchecked). In PhysX that disables collisions
between *all* links of the articulation, so fingers pass through each other.

Turning it on alone makes the hand jitter or jam, for two reasons:

1. At the rest pose many same-finger / forearm parts overlap. The 168 pairs
   in ``contact_excludes.json`` (same as the MJCF ``contact.exclude``) must be
   filtered out as USD filtered pairs, or they push the hand apart.
2. PhysX's default contactOffset is centimetre-scale, while adjacent fingers
   are only ~1.0 mm apart at the rest pose. Without shrinking the offset,
   neighbouring fingers are treated as touching at rest.

This module applies all three settings, plus two importer-specific fixes:

  - enable the articulation self-collision;
  - de-instance the importer's instanceable ``visuals``/``collisions`` references
    and promote the STL ``Mesh`` prims below the non-geometry ``CollisionAPI``
    wrapper Xforms to real colliders (``CollisionAPI`` + ``MeshCollisionAPI``
    ``convexHull``), disabling the wrapper so each link has one collider;
  - add the exclude pairs from ``contact_excludes.json`` as
    ``UsdPhysics.FilteredPairsAPI`` relationships on those colliders;
  - write small ``contactOffset`` / ``restOffset`` (default 0.2 mm / 0) onto
    every collision prim under the articulation.

It only imports ``pxr`` / ``UsdPhysics`` (no ``omni`` modules), so it works
from ``verify_isaac.py --self-collision`` and from Isaac Sim's Script Editor
with the imported stage open:

    import sys; sys.path.insert(0, r"<repo>\\isaac")
    import setup_self_collision as sc
    sc.apply(omni.usd.get_context().get_stage(), side="right")
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pxr import PhysxSchema, Usd, UsdGeom, UsdPhysics

HERE = Path(__file__).resolve().parent
# Adjacent-finger surfaces are ~1.0 mm apart at the rest pose; 0.2 mm per collider
# (0.4 mm pair threshold) leaves margin without ever detecting the rest gap.
DEFAULT_CONTACT_OFFSET = 0.0002  # m
DEFAULT_REST_OFFSET = 0.0        # m


def load_excludes(side: str, excludes_path=None) -> list[list[str]]:
    path = Path(excludes_path) if excludes_path else HERE / "contact_excludes.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get(side, [])


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _robot_scope_roots(stage, art_roots) -> list:
    """Top-level robot prim(s): climb from the articulation root until World/stage root."""
    scope = []
    seen = set()
    for root in art_roots:
        prim = root
        while prim.GetParent() and str(prim.GetParent().GetPath()) not in ("/", "/World"):
            prim = prim.GetParent()
        if str(prim.GetPath()) not in seen:
            seen.add(str(prim.GetPath()))
            scope.append(prim)
    return scope


def _colliders_under(prim) -> list:
    return [p for p in Usd.PrimRange(prim) if p.HasAPI(UsdPhysics.CollisionAPI)]


def _set_physx_attr(api, getter_name: str, creator_name: str, value):
    """Set an attribute whether or not it already exists on the schema."""
    attr = getattr(api, getter_name)()
    if not attr:
        attr = getattr(api, creator_name)(value)
    else:
        attr.Set(value)
    return attr


def _add_filtered_pair(prim, other_path, seen: set) -> int:
    key = (str(prim.GetPath()), str(other_path))
    if key in seen:
        return 0
    seen.add(key)
    api = UsdPhysics.FilteredPairsAPI(prim)
    if not api:
        api = UsdPhysics.FilteredPairsAPI.Apply(prim)
    rel = api.GetFilteredPairsRel()
    if not rel:
        rel = api.CreateFilteredPairsRel()
    rel.AddTarget(other_path)
    return 1


def apply(stage, side: str = "right", excludes_path=None,
          contact_offset: float = DEFAULT_CONTACT_OFFSET,
          rest_offset: float = DEFAULT_REST_OFFSET, log=print) -> dict:
    """Enable self-collision, apply the rest-pose excludes and shrink offsets.

    Returns a summary dict (also suitable for verify_report.json).
    """
    summary = {
        "side": side,
        "self_collision_roots": [],
        "exclude_pairs": 0,
        "exclude_pairs_matched": 0,
        "filtered_pair_links": 0,
        "missing_links": [],
        "colliders_tuned": 0,
        "deinstanced_prims": 0,
        "contact_offset_m": float(contact_offset),
        "rest_offset_m": float(rest_offset),
    }

    roots = [p for p in stage.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    if not roots:
        log("setup_self_collision: no articulation root found -- was the URDF imported?")
        return summary

    # 1. enable self-collision on the articulation
    for root in roots:
        api = PhysxSchema.PhysxArticulationAPI.Get(stage, root.GetPath())
        if api is None:
            api = PhysxSchema.PhysxArticulationAPI.Apply(root)
        attr = api.GetEnabledSelfCollisionsAttr()
        before = None if not attr else attr.Get()
        _set_physx_attr(api, "GetEnabledSelfCollisionsAttr",
                        "CreateEnabledSelfCollisionsAttr", True)
        summary["self_collision_roots"].append(str(root.GetPath()))
        log("self-collision on {}: was {}, set True".format(root.GetPath(), before))

    # The Isaac URDF importer makes each link's visuals/collisions an instanceable
    # reference to a prototype (e.g. /colliders/l_arm_link5). Instance proxies are
    # read-only, so filtered pairs and contact offsets cannot be authored on them.
    # De-instance everything under the robot prim first; its children then become
    # normal prims we can edit (as overrides in the current edit target layer).
    scope_roots = _robot_scope_roots(stage, roots)
    summary["scope_roots"] = [str(p.GetPath()) for p in scope_roots]
    deinstanced = 0
    for scope in scope_roots:
        for prim in Usd.PrimRange(scope):
            if prim.IsInstanceable():
                prim.SetInstanceable(False)
                deinstanced += 1
    summary["deinstanced_prims"] = deinstanced
    log("de-instanced {} instanceable prim(s) under {}".format(
        deinstanced, [str(p.GetPath()) for p in scope_roots]))

    # 2. filter the rest-pose exclude pairs (same list as MJCF contact.exclude)
    pairs = load_excludes(side, excludes_path)
    summary["exclude_pairs"] = len(pairs)

    all_prims = list(stage.Traverse())
    # Map normalized prim name -> prims, used for fallback link lookup when the
    # importer added a prefix/suffix or changed punctuation in link prim names.
    by_norm: dict[str, list] = {}
    for p in all_prims:
        by_norm.setdefault(_norm_name(p.GetName()), []).append(p)

    def _colliders_under_any(prim) -> list:
        """Colliders below `prim` that PhysX actually accepts.

        The Isaac Sim 5.1 URDF importer puts ``CollisionAPI`` on a wrapper Xform
        (``.../node_STL_BINARY_``) while the geometry lives on a child ``Mesh``
        that has no CollisionAPI. PhysX only builds colliders from geometry
        prims (Mesh/Cube/...), so such a wrapper is ignored and the links never
        collide. Promote the wrapper's Mesh descendant(s) to real colliders
        first, then return all effective collider prims.
        """
        out: dict[str, object] = {}
        for p in Usd.PrimRange(prim, Usd.TraverseInstanceProxies()):
            if not p.HasAPI(UsdPhysics.CollisionAPI):
                continue
            if p.IsA(UsdGeom.Gprim):
                out[str(p.GetPath())] = p
                continue
            promoted = 0
            for c in Usd.PrimRange(p, Usd.TraverseInstanceProxies()):
                if not c.IsA(UsdGeom.Mesh):
                    continue
                cpath = str(c.GetPath())
                if cpath not in out:
                    if c.IsA(UsdGeom.Gprim) and not c.HasAPI(UsdPhysics.CollisionAPI):
                        UsdPhysics.CollisionAPI.Apply(c)
                    mc = UsdPhysics.MeshCollisionAPI(c)
                    if not mc:
                        mc = UsdPhysics.MeshCollisionAPI.Apply(c)
                    if mc:
                        attr = mc.GetApproximationAttr()
                        if not attr:
                            attr = mc.CreateApproximationAttr("convexHull")
                        else:
                            attr.Set("convexHull")
                    out[cpath] = c
                    promoted += 1
            if promoted:
                # Disable the non-geometry wrapper's own CollisionAPI so the link
                # does not end up with two colliders (the wrapper is unfiltered /
                # can double the contact set and make the hand jitter).
                en = p.GetAttribute("physics:collisionEnabled")
                if en:
                    en.Set(False)
                log("promoted {} Mesh collider(s) under {} (wrapper collision disabled)".format(
                    promoted, p.GetPath()))
        return list(out.values())

    collider_cache: dict[str, list] = {}

    def colliders_for(link_name: str) -> list:
        if link_name in collider_cache:
            return collider_cache[link_name]
        matches = [p for p in all_prims if p.GetName() == link_name]
        if not matches:
            target = _norm_name(link_name)
            matches = list(by_norm.get(target, []))
            if not matches:
                # e.g. "<prefix>_l_arm_link5" or "l_arm_link5_0"
                matches = [
                    p for p in all_prims
                    if _norm_name(p.GetName()).endswith(target)
                    or _norm_name(p.GetName()).startswith(target)
                ]
        colliders = {}
        for p in matches:
            for c in _colliders_under_any(p):
                colliders[str(c.GetPath())] = c
        collider_cache[link_name] = list(colliders.values())
        if matches and not colliders:
            log("setup_self_collision: matched prim for {!r} but it has no collision "
                "prim below it: {}".format(link_name, [str(p.GetPath()) for p in matches[:3]]))
        return collider_cache[link_name]

    seen: set = set()
    added = 0
    matched = 0
    missing: set[str] = set()
    for entry in pairs:
        if len(entry) != 2:
            continue
        a, b = entry
        ca, cb = colliders_for(a), colliders_for(b)
        if not ca or not cb:
            missing.add(a if not ca else b)
            continue
        matched += 1
        for pa in ca:
            for pb in cb:
                # write the relationship in both directions
                added += _add_filtered_pair(pa, pb.GetPath(), seen)
                added += _add_filtered_pair(pb, pa.GetPath(), seen)
    summary["exclude_pairs_matched"] = matched
    summary["filtered_pair_links"] = added
    summary["missing_links"] = sorted(missing)
    if missing:
        log("setup_self_collision: excluded links not found in stage:", sorted(missing))
        sample = [str(p.GetPath()) for p in all_prims
                  if "link" in p.GetName().lower()][:12]
        if sample:
            log("setup_self_collision: sample link-like prim paths in stage:", sample)
    log("filtered {} of {} exclude pair(s) ({} filtered-pair relationships)".format(
        matched, len(pairs), added))

    # 3. shrink PhysX contact/rest offsets on every collider of the hand
    # The articulation root is the root_joint prim; the link/collision prims are
    # siblings/ancestors of it, so search the whole robot prim, not the root_joint
    # subtree.
    colliders = {}
    for scope in scope_roots:
        for prim in Usd.PrimRange(scope, Usd.TraverseInstanceProxies()):
            if prim.HasAPI(UsdPhysics.CollisionAPI):
                colliders[str(prim.GetPath())] = prim
    if not colliders:
        # fall back to every collider in the stage
        for prim in Usd.PrimRange(stage.GetPseudoRoot(), Usd.TraverseInstanceProxies()):
            if prim.HasAPI(UsdPhysics.CollisionAPI):
                colliders[str(prim.GetPath())] = prim
    tuned = 0
    for prim in colliders.values():
        api = PhysxSchema.PhysxCollisionAPI(prim)
        if not api:
            api = PhysxSchema.PhysxCollisionAPI.Apply(prim)
        _set_physx_attr(api, "GetContactOffsetAttr",
                        "CreateContactOffsetAttr", float(contact_offset))
        _set_physx_attr(api, "GetRestOffsetAttr",
                        "CreateRestOffsetAttr", float(rest_offset))
        tuned += 1
    summary["colliders_tuned"] = tuned
    log("set contactOffset={:.4g} m restOffset={:.4g} m on {} collision prim(s) "
        "under {}".format(contact_offset, rest_offset, tuned,
                          [str(p.GetPath()) for p in scope_roots]))
    return summary
