#!/usr/bin/env python3
"""Shared loading and resolution of params/joints.yaml.

Used by postprocess.py, sync_mjcf.py and validate.py so that all three agree on
what a parameter means. Kept dependency-free apart from PyYAML.
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

POLICIES = ("min", "max", "mean")


def load(root: Path) -> dict:
    return yaml.safe_load((root / "params" / "joints.yaml").read_text(encoding="utf-8"))


def policy(params: dict) -> str:
    name = params.get("velocity_policy", "min")
    if name not in POLICIES:
        raise ValueError(f"velocity_policy must be one of {POLICIES}, got {name!r}")
    return name


def pick_velocity(entry: dict, name: str) -> float | None:
    """Reduce {flex, extend} to the single number the URDF can hold."""
    vel = entry.get("velocity") or {}
    values = [v for v in (vel.get("flex"), vel.get("extend")) if v is not None]
    if not values:
        return None
    if name == "min":
        return min(values)
    if name == "max":
        return max(values)
    return sum(values) / len(values)


def resolve(params: dict) -> dict[str, dict]:
    """suffix -> resolved parameters (effort in N*m, velocity in deg/s and rad/s)."""
    classes = params["classes"]
    name = policy(params)
    out: dict[str, dict] = {}
    for entry in params["joints"]:
        cls = classes[entry["class"]]
        effort = entry.get("effort", cls.get("effort"))
        velocity_deg = pick_velocity(entry, name)
        out[entry["suffix"]] = {
            "suffix": entry["suffix"],
            "class": entry["class"],
            "lower": float(entry["lower"]),
            "upper": float(entry["upper"]),
            "effort": effort,
            "velocity_deg": velocity_deg,
            "velocity_rad": math.radians(velocity_deg) if velocity_deg is not None else None,
            "source": entry.get("source", "unknown"),
            # scope: "hand" = driven by this hand; "external" = belongs to the
            # host robot arm, so missing values are expected, not a gap.
            "scope": entry.get("scope", "hand"),
            "coupled_with": entry.get("coupled_with"),
            "note": entry.get("note", ""),
            "entry": entry,
        }
    return out


def full_name(side: str, suffix: str) -> str:
    return f"{side[0]}_{suffix}"
