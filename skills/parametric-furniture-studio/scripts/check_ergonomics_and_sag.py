#!/usr/bin/env python3
"""Pure-stdlib ergonomic clearance, cable-trough fit, and beam sag checker for parametric desks."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def evaluate_spec(spec: dict) -> dict:
    d = spec["dimensions_mm"]
    u = spec["user_setup_mm"]
    m = spec["required_margins_mm"]
    mat = spec["material"]

    underside_apron_mm = d["height"] - d["top_thickness"] - d["apron_height"]
    arm_margin_mm = underside_apron_mm - u["chair_arm_top_height"]

    # Knee opening sits between the two side drawer bays
    knee_opening_mm = d["width"] - 2 * d["leg_inset_x"] - 2 * d["drawer_width"]
    knee_margin_mm = knee_opening_mm - u["chair_width_between_arms"]

    cable_headroom_mm = d["cable_trough_height"] - u["power_brick_max_height"]

    # Simply-supported rectangular walnut slab deflection at midspan (uniform + center monitor load)
    span_mm = d["width"] - 2 * d["leg_inset_x"]
    # Second moment of area I = b * h^3 / 12 (mm^4), ignoring apron stiffening (conservative lower bound)
    effective_depth_mm = d["depth"] - d["cable_trough_depth"]
    i_mm4 = effective_depth_mm * (d["top_thickness"] ** 3) / 12.0
    e_mpa = float(mat["elastic_modulus_mpa"])  # N / mm^2

    # Self-weight of solid walnut top (N)
    vol_m3 = (d["width"] / 1000.0) * (d["depth"] / 1000.0) * (d["top_thickness"] / 1000.0)
    self_weight_n = vol_m3 * float(mat["density_kg_m3"]) * 9.81
    uniform_n = self_weight_n + float(u["distributed_gear_weight_kg"]) * 9.81
    point_n = float(u["monitor_weight_kg"]) * 9.81

    sag_uniform_mm = (5.0 * uniform_n * (span_mm ** 3)) / (384.0 * e_mpa * i_mm4)
    sag_point_mm = (point_n * (span_mm ** 3)) / (48.0 * e_mpa * i_mm4)
    total_sag_mm = sag_uniform_mm + sag_point_mm
    max_allowed_sag_mm = span_mm * float(m["max_midspan_sag_ratio"])

    checks = [
        {
            "name": "Chair arm clearance under apron",
            "available_mm": round(arm_margin_mm, 1),
            "required_mm": m["chair_arm_clearance"],
            "pass": arm_margin_mm >= m["chair_arm_clearance"],
        },
        {
            "name": "Knee bay width vs. chair arms",
            "available_mm": round(knee_margin_mm, 1),
            "required_mm": m["knee_width_clearance"],
            "pass": knee_margin_mm >= m["knee_width_clearance"],
        },
        {
            "name": "Cable trough internal headroom",
            "available_mm": round(cable_headroom_mm, 1),
            "required_mm": m["cable_trough_headroom"],
            "pass": cable_headroom_mm >= m["cable_trough_headroom"],
        },
        {
            "name": "Unstiffened slab midspan sag (L/500 conservative)",
            "available_mm": round(max_allowed_sag_mm - total_sag_mm, 2),
            "required_mm": 0.0,
            "measured_sag_mm": round(total_sag_mm, 2),
            "limit_mm": round(max_allowed_sag_mm, 2),
            "pass": total_sag_mm <= max_allowed_sag_mm,
        },
    ]

    return {
        "name": spec["name"],
        "span_mm": span_mm,
        "underside_apron_mm": underside_apron_mm,
        "knee_opening_mm": knee_opening_mm,
        "estimated_top_mass_kg": round(self_weight_n / 9.81, 1),
        "midspan_sag_mm": round(total_sag_mm, 2),
        "all_passed": all(c["pass"] for c in checks),
        "checks": checks,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 check_ergonomics_and_sag.py <spec.json>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    spec = json.loads(path.read_text(encoding="utf-8"))
    res = evaluate_spec(spec)
    print(f"Design: {res['name']}")
    print(f"Clear span: {res['span_mm']} mm | Apron underside: {res['underside_apron_mm']} mm | Knee bay: {res['knee_opening_mm']} mm")
    print(f"Solid top mass: {res['estimated_top_mass_kg']} kg | Unstiffened midspan sag: {res['midspan_sag_mm']} mm\n")
    print(f"{'Check':<52} {'Margin (mm)':>12} {'Status':>8}")
    print("-" * 74)
    for c in res["checks"]:
        status = "PASS" if c["pass"] else "FAIL"
        print(f"{c['name']:<52} {c['available_mm']:>12.2f} {status:>8}")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
