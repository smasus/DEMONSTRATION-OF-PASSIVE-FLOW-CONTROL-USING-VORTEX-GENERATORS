"""
Batch Post-Processing & Wind Tunnel Blockage Correction Script
NACA 4412 Passive Flow Control (Cases A, B, C, D)

Coordinate Contracts:
  - 3D Periodic / Wing CAD: Chord = +Y (0..0.120 m), Lift = +Z, Span = X
    -> Streamwise Wall Shear Stress = tau_wy (y-wall-shear)
  - 2D Baseline Surface:    Chord = +X (0..0.120 m), Lift = +Y, Z = 0
    -> Streamwise Wall Shear Stress = tau_wx (x-wall-shear)

Compatible with Python 3.10+ (including ANSYS bundled CPython 3.10) using only the standard library.
"""
import argparse
import csv
import glob
import math
import os


def naca4412_camber_z(y_chord_m, chord=0.120):
    """Returns approximate camber-line vertical coordinate (m) at chordwise position y_chord_m (m)."""
    xc = max(0.0, min(1.0, y_chord_m / chord))
    m, p = 0.04, 0.4
    if xc < p:
        yc = (m / (p * p)) * (2.0 * p * xc - xc * xc)
    else:
        yc = (m / ((1.0 - p) ** 2)) * ((1.0 - 2.0 * p) + 2.0 * p * xc - xc * xc)
    return yc * chord


def apply_blockage_correction(alpha_deg, cl_raw, cd_raw, cm_raw=0.0,
                              chord=0.120, span=0.200,
                              tunnel_w=0.300, tunnel_h=0.300, t_max_ratio=0.12):
    """
    Applies Rae & Pope (1984) closed-test-section solid blockage, wake blockage,
    and streamline-curvature corrections for an endplated quasi-2D airfoil.
    """
    S = chord * span
    C_tunnel = tunnel_w * tunnel_h

    # Solid blockage (Rae & Pope 3D/wing volume factor K1 = 0.74)
    K1 = 0.74
    wing_vol = 0.68 * t_max_ratio * (chord ** 2) * span
    eps_sb = K1 * wing_vol / (C_tunnel ** 1.5)

    # Wake blockage
    eps_wb = 0.25 * (S / C_tunnel) * cd_raw
    eps_total = eps_sb + eps_wb

    # Streamline curvature parameter sigma = (pi^2 / 48) * (c / h)^2
    sigma = (math.pi ** 2 / 48.0) * ((chord / tunnel_h) ** 2)

    delta_alpha_rad = (sigma / (2.0 * math.pi)) * (cl_raw + 4.0 * cm_raw)
    alpha_corr = alpha_deg + math.degrees(delta_alpha_rad)

    cl_corr = cl_raw * (1.0 - sigma - 2.0 * eps_total)
    cd_corr = cd_raw * (1.0 - 3.0 * eps_sb - 2.0 * eps_wb)

    return {
        "alpha_raw": alpha_deg,
        "alpha_corr": alpha_corr,
        "eps_sb": eps_sb,
        "eps_wb": eps_wb,
        "eps_total": eps_total,
        "sigma": sigma,
        "cl_corr": cl_corr,
        "cd_corr": cd_corr,
        "l_over_d": cl_corr / cd_corr if cd_corr > 0 else 0.0,
    }


def compute_separation_metrics(x_over_c, tau_w_streamwise, x_min=0.05, lsb_cutoff=0.30):
    """
    Analyzes streamwise wall shear stress (tau_wy for 3D +Y chord, tau_wx for 2D +X chord)
    along the upper airfoil surface (x/c in [x_min, 1.0]).

    Distinguishes:
      - Leading-edge Laminar Separation Bubble (LSB): separated pocket starting before lsb_cutoff
        that reattaches downstream before trailing-edge separation.
      - Main Trailing-Edge (TE) Separation: separated region extending to/near trailing edge.
      - Total separated chord fraction: sum of all chordwise intervals where tau_w <= 0.
    """
    pairs = sorted(
        [(x, t) for x, t in zip(x_over_c, tau_w_streamwise) if x >= x_min and x <= 1.0],
        key=lambda p: p[0],
    )
    if len(pairs) < 2:
        return {
            "lsb_onset": None,
            "lsb_reat": None,
            "lsb_length": 0.0,
            "te_sep_onset": None,
            "te_sep_length": 0.0,
            "total_sep_fraction": 0.0,
        }

    # Extract contiguous zero-crossing intervals [start, end] where tau_w <= 0
    regions = []
    in_sep = pairs[0][1] <= 0.0
    reg_start = pairs[0][0] if in_sep else None

    for i in range(len(pairs) - 1):
        x0, t0 = pairs[i]
        x1, t1 = pairs[i + 1]
        if t0 > 0.0 and t1 <= 0.0:
            frac = abs(t0) / (abs(t0) + abs(t1)) if (abs(t0) + abs(t1)) > 0 else 0.5
            reg_start = x0 + frac * (x1 - x0)
            in_sep = True
        elif t0 <= 0.0 and t1 > 0.0:
            frac = abs(t0) / (abs(t0) + abs(t1)) if (abs(t0) + abs(t1)) > 0 else 0.5
            reg_end = x0 + frac * (x1 - x0)
            if in_sep and reg_start is not None:
                regions.append((reg_start, reg_end))
            in_sep = False
            reg_start = None

    if in_sep and reg_start is not None:
        regions.append((reg_start, pairs[-1][0]))

    total_sep = sum(end - start for start, end in regions)
    lsb_onset, lsb_reat, lsb_len = None, None, 0.0
    te_onset, te_len = None, 0.0

    for start, end in regions:
        if end < 0.90 and start < lsb_cutoff:
            # Closed bubble that reattaches upstream of trailing-edge stall
            if lsb_onset is None:
                lsb_onset = start
                lsb_reat = end
            lsb_len += (end - start)
        else:
            if te_onset is None:
                te_onset = start
            te_len += (end - start)

    return {
        "lsb_onset": lsb_onset,
        "lsb_reat": lsb_reat,
        "lsb_length": lsb_len,
        "te_sep_onset": te_onset,
        "te_sep_length": te_len,
        "total_sep_fraction": total_sep,
    }


def compare_separation_reduction(sep_baseline, sep_vg):
    """Returns percentage reduction in separated flow fraction."""
    if sep_baseline <= 0:
        return 0.0
    return ((sep_baseline - sep_vg) / sep_baseline) * 100.0


def parse_fluent_xy(filepath, chord=0.120, filter_upper_z=True, span_avg_bins=200):
    """
    Parses a Fluent .xy or exported CSV wall-shear file (skipping headers/parentheses/labels)
    into sorted (x_over_c, tau_w_streamwise) lists.

    Supports:
      - 2-column format: (pos_m_or_xc, tau_w)
      - 3-column format exported by fluent_2d_driver.py / fluent_3d_driver.py:
        (chord_m, vert_m, tau_w) -- automatically filters upper surface using camber Z
        when filter_upper_z=True and spanwise-bins dense 3D surface data.
      - Fluent export.ascii CSV format: nodenumber, x-coord, y-coord, [z-coord,] scalar...
    """
    raw_rows = []
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("(") or s.startswith(")") or s.startswith("#") or s.startswith('"'):
                continue
            parts = s.replace(",", " ").split()
            if len(parts) < 2:
                continue
            try:
                nums = [float(p) for p in parts]
            except ValueError:
                continue

            if len(nums) == 2:
                pos, val = nums[0], nums[1]
            elif len(nums) >= 4 and abs(nums[0] - round(nums[0])) < 1e-6 and nums[0] >= 1 and abs(nums[1]) <= 2.0:
                # Fluent CSV node export: nodenumber, coord0, coord1, scalar...
                pos, z_m, val = nums[1], nums[2], nums[3]
                if filter_upper_z and z_m < naca4412_camber_z(max(0.0, min(chord, pos)), chord):
                    continue
            else:
                # 3-column driver format: chord_m, z_m, tau_w
                pos, z_m, val = nums[0], nums[1], nums[2]
                if filter_upper_z and z_m < naca4412_camber_z(max(0.0, min(chord, pos)), chord):
                    continue

            xc = pos / chord if (pos <= chord + 1e-4 and pos >= -1e-4) or (pos > 1.05 or chord < 0.5) else pos
            raw_rows.append((xc, val))

    if not raw_rows:
        return [], []

    raw_rows.sort(key=lambda r: r[0])

    # Spanwise average if multiple faces fall at similar chordwise coordinates (e.g., 3D surface cloud)
    if span_avg_bins and len(raw_rows) > span_avg_bins:
        buckets = {}
        for xc, val in raw_rows:
            if xc < 0.0 or xc > 1.0:
                continue
            b = min(span_avg_bins - 1, max(0, int(xc * span_avg_bins)))
            buckets.setdefault(b, []).append((xc, val))
        binned = []
        for b in sorted(buckets):
            pts = buckets[b]
            binned.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
        return [p[0] for p in binned], [p[1] for p in binned]

    return [p[0] for p in raw_rows], [p[1] for p in raw_rows]


def parse_tunnel_csv(filepath, chord=0.120, span=0.200):
    """
    Parses wind-tunnel force CSV with columns: alpha_deg, cl_raw, cd_raw [, cm_raw]
    and returns Rae & Pope blockage-corrected rows.
    """
    corrected = []
    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            alpha = float(row["alpha_deg"])
            cl = float(row["cl_raw"])
            cd = float(row["cd_raw"])
            cm = float(row.get("cm_raw", 0.0) or 0.0)
            corrected.append(apply_blockage_correction(alpha, cl, cd, cm_raw=cm, chord=chord, span=span))
    return corrected


def parse_fluent_forces_out(filepath):
    """Parse final iteration row from a Fluent report file (*_forces.out)."""
    import shlex

    headers = []
    last_vals = None
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("("):
                if s.startswith("(") and '"' in s:
                    headers = shlex.split(s.strip("()"))
                continue
            parts = s.split()
            try:
                last_vals = [float(p) for p in parts]
            except ValueError:
                continue
    if not last_vals:
        return {}
    if headers and len(headers) == len(last_vals):
        return dict(zip(headers, last_vals))
    return {f"col_{i}": v for i, v in enumerate(last_vals)}


def batch_process_directory(cfd_dir=None, tunnel_csv=None):
    """Batch parses all Fluent wall-shear .xy and _forces.out files in cfd_dir and/or wind tunnel CSV."""
    if cfd_dir and os.path.isdir(cfd_dir):
        xy_files = sorted(glob.glob(os.path.join(cfd_dir, "*_tau_w*.xy")))
        if not xy_files:
            xy_files = sorted(p for p in glob.glob(os.path.join(cfd_dir, "*.xy")) if not p.endswith("_cp.xy"))
        print(f"Found {len(xy_files)} Fluent wall-shear .xy file(s) in {cfd_dir}:")
        for p in xy_files:
            xc, tau = parse_fluent_xy(p)
            m = compute_separation_metrics(xc, tau)
            print(
                f"  {os.path.basename(p)} (n={len(xc)}): total_sep={m['total_sep_fraction']:.3f}c | "
                f"TE_onset={m['te_sep_onset']} | LSB=({m['lsb_onset']}, {m['lsb_reat']})"
            )
        out_files = sorted(glob.glob(os.path.join(cfd_dir, "*_forces.out")))
        if out_files:
            print(f"Found {len(out_files)} force history file(s) in {cfd_dir}:")
            for p in out_files:
                summary = parse_fluent_forces_out(p)
                fmt = ", ".join(f"{k}={v:.4f}" for k, v in summary.items())
                print(f"  {os.path.basename(p)}: {fmt}")
    if tunnel_csv and os.path.isfile(tunnel_csv):
        rows = parse_tunnel_csv(tunnel_csv)
        print(f"Processed {len(rows)} wind tunnel points from {tunnel_csv}:")
        for r in rows:
            print(
                f"  alpha_raw={r['alpha_raw']:5.1f} -> alpha_corr={r['alpha_corr']:5.2f} deg | "
                f"CL={r['cl_corr']:.3f}, CD={r['cd_corr']:.4f}, L/D={r['l_over_d']:.2f}"
            )


def _run_self_tests():
    # 1. Verify Rae & Pope blockage + streamline curvature at c/h = 0.40
    corr = apply_blockage_correction(alpha_deg=14.0, cl_raw=1.42, cd_raw=0.095, cm_raw=-0.08)
    assert corr["alpha_corr"] > 14.0, "Positive lift must give positive streamline curvature alpha correction"
    assert corr["cl_corr"] < 1.42, "Blockage + sigma must reduce corrected CL"

    # 2. Verify LSB separation vs TE stall separation distinction
    xs = [0.05, 0.08, 0.12, 0.18, 0.25, 0.40, 0.55, 0.65, 0.80, 1.00]
    taus = [5.0, -1.0, -1.5, 2.0, 4.0, 3.0, 1.0, -0.5, -2.0, -2.5]
    m_base = compute_separation_metrics(xs, taus)
    assert m_base["lsb_onset"] is not None and m_base["lsb_reat"] is not None, "LSB should be detected separately"
    assert m_base["te_sep_onset"] is not None and m_base["te_sep_onset"] > 0.50, "TE stall onset should ignore LSB"

    # 3. Verify separation reduction calculation
    taus_vg = [5.0, 1.0, 2.0, 3.0, 4.0, 3.5, 2.0, 1.0, -0.5, -1.5]
    m_vg = compute_separation_metrics(xs, taus_vg)
    red = compare_separation_reduction(m_base["total_sep_fraction"], m_vg["total_sep_fraction"])
    assert red > 25.0, f"Expected >25% reduction, got {red}"

    print("Self-tests PASSED:")
    print(f"  Blockage+SC sample (14 deg): alpha_corr={corr['alpha_corr']:.2f} deg, CL_corr={corr['cl_corr']:.3f}, CD_corr={corr['cd_corr']:.4f}, L/D={corr['l_over_d']:.2f}")
    print(f"  LSB detected: [{m_base['lsb_onset']:.3f}c -> {m_base['lsb_reat']:.3f}c] | TE stall onset={m_base['te_sep_onset']:.3f}c")
    print(f"  Total sep reduction (Base {m_base['total_sep_fraction']:.3f}c -> VG {m_vg['total_sep_fraction']:.3f}c): {red:.1f}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NACA 4412 CFD (.xy) & Wind Tunnel (.csv) Post-Processor")
    parser.add_argument("--cfd-dir", help="Folder containing Fluent upper-surface wall-shear .xy files")
    parser.add_argument("--tunnel-csv", help="CSV file with alpha_deg, cl_raw, cd_raw [, cm_raw]")
    args = parser.parse_args()

    if not args.cfd_dir and not args.tunnel_csv:
        _run_self_tests()
    else:
        batch_process_directory(args.cfd_dir, args.tunnel_csv)
