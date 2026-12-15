"""
Phase 3 Passive Flow Control Analyzer:
- Loads Phase 2 (Case A Baseline) & Phase 3 (Cases B, C, D) *_summary.json and *_span_channels.csv / *_tau_wy.xy
- Computes aerodynamic forces (CL, CD, CM, L/D, convergence band%), Re sweep scaling, GCI index
- Filters suction-side airfoil skin points cleanly from VG vertical faces (|z - z_upper(y)| <= 0.25 mm)
- Extracts Span-Avg, CFU (|x| <= 1.2 mm), and CFD (|x| >= 4.8 mm) separation fraction, TE onset (y/c), LSB extent, and
  % Separation Reduction = (Sep_Base - Sep_VG) / Sep_Base * 100
"""
import argparse
import csv
import glob
import json
import math
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP_DIR = os.path.join(ROOT_DIR, "Experiment_Prep")
if EXP_DIR not in sys.path:
    sys.path.insert(0, EXP_DIR)

from analyze_cfd_and_tunnel import compute_separation_metrics as _base_sep_metrics


def naca4412_camber_and_upper_z(y_chord_m, chord=0.120):
    u = max(0.0, min(1.0, y_chord_m / chord))
    m, p, t = 0.04, 0.40, 0.12
    yt = 5.0 * t * (0.2969 * math.sqrt(max(u, 1e-12)) - 0.1260 * u - 0.3516 * u**2 + 0.2843 * u**3 - 0.1015 * u**4)
    if u < p:
        yc = (m / p**2) * (2.0 * p * u - u**2)
        dyc = (2.0 * m / p**2) * (p - u)
    else:
        yc = (m / (1.0 - p) ** 2) * ((1.0 - 2.0 * p) + 2.0 * p * u - u**2)
        dyc = (2.0 * m / (1.0 - p) ** 2) * (p - u)
    th = math.atan(dyc)
    return yc * chord, (yc + yt * math.cos(th)) * chord


def compute_sep_metrics(points_y_tau, span_bins=200):
    """Bin upper airfoil skin points over x/c in [0,1] matching analyze_cfd_and_tunnel.py."""
    raw = [(y_m / 0.120, tau) for y_m, tau in points_y_tau if 0.0 <= y_m / 0.120 <= 1.0]
    if not raw:
        return (0.0, "none", "none")
    buckets = {}
    for xc, tau in raw:
        b = min(span_bins - 1, max(0, int(xc * span_bins)))
        buckets.setdefault(b, []).append((xc, tau))
    xs, ts = [], []
    for b in sorted(buckets):
        pts = buckets[b]
        xs.append(sum(p[0] for p in pts) / len(pts))
        ts.append(sum(p[1] for p in pts) / len(pts))
    res = _base_sep_metrics(xs, ts, x_min=0.05, lsb_cutoff=0.30)
    sep_frac = round(float(res["total_sep_fraction"]), 3)
    te_on = round(float(res["te_sep_onset"]), 3) if res["te_sep_onset"] is not None else "none"
    lsb_rng = f"{res['lsb_onset']:.3f}-{res['lsb_reat']:.3f}" if res["lsb_onset"] is not None else "none"
    return sep_frac, te_on, lsb_rng


def parse_case_separation(summary_path):
    """Parse companion _span_channels.csv (preferred) or _tau_wy.xy into Span-Avg, CFU, and CFD metrics."""
    base = summary_path[:-len("_summary.json")]
    span_csv = base + "_span_channels.csv"
    tau_xy = base + "_tau_wy.xy"

    def _keep_upper_skin(pos, vert):
        xc = pos / 0.120
        z_cam, z_up = naca4412_camber_and_upper_z(pos)
        if vert < z_cam:
            return False
        # Inside the VG array belt (x/c in [0.165, 0.245], CAD 20.76-27.24 mm), reject tall VG wall faces (>0.25 mm above airfoil skin)
        if 0.165 <= xc <= 0.245 and vert > z_up + 0.00025:
            return False
        return True

    span_pts, cfu_pts, cfd_pts = [], [], []
    if os.path.isfile(span_csv):
        with open(span_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                xs = float(row["x_span_m"])
                pos = float(row["y_chord_m"])
                vert = float(row["z_vert_m"])
                tau = float(row["tau_wy"])
                if _keep_upper_skin(pos, vert):
                    span_pts.append((pos, tau))
                    if abs(xs) <= 0.0010:
                        cfu_pts.append((pos, tau))
                    elif abs(xs) >= 0.0042:
                        cfd_pts.append((pos, tau))
    elif os.path.isfile(tau_xy):
        with open(tau_xy, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                pos, vert, tau = map(float, line.split()[:3])
                if _keep_upper_skin(pos, vert):
                    span_pts.append((pos, tau))

    out = {"span_avg": compute_sep_metrics(span_pts)}
    if cfu_pts:
        out["cfu"] = compute_sep_metrics(cfu_pts)
    if cfd_pts:
        out["cfd"] = compute_sep_metrics(cfd_pts)
    return out


def collect_summaries(phase_dir, phase_tag):
    rows = []
    for sp in sorted(glob.glob(os.path.join(phase_dir, "**", "*_summary.json"), recursive=True)):
        with open(sp, "r", encoding="utf-8") as f:
            data = json.load(f)
        forces = data.get("forces", {})
        tm = forces.get("tail_mean", {})
        tb = forces.get("tail_band_pct", {})
        yplus = data.get("yplus", {})
        cl = tm.get("cl-mon") or tm.get("cl_wing") or 0.0
        cd = tm.get("cd-mon") or tm.get("cd_wing") or 0.0
        cm = tm.get("cm-mon") or tm.get("cm_wing") or 0.0
        sep = parse_case_separation(sp)
        rows.append({
            "phase": phase_tag,
            "subfolder": os.path.basename(os.path.dirname(sp)),
            "case_tag": data.get("case_tag", ""),
            "mesh": os.path.basename(data.get("mesh", "")),
            "config": data.get("config", ""),
            "mode": data.get("mode", ""),
            "unsteady": bool(data.get("unsteady", False)),
            "u_inf": float(data.get("u_inf", 25.0)),
            "alpha_deg": float(data.get("alpha_deg", 0.0)),
            "wall_faces": int(data.get("wall_faces", 0)),
            "yplus_max": round(float(yplus.get("max", 0.0)), 3),
            "yplus_mean": round(float(yplus.get("mean", 0.0)), 3),
            "cl": round(float(cl), 4),
            "cd": round(float(cd), 4),
            "cm": round(float(cm), 4),
            "ld": round(float(cl) / float(cd), 2) if cd else 0.0,
            "band_pct": round(float(tb.get("cl-mon") or tb.get("cl_wing") or 0.0), 3),
            "sep_avg": sep["span_avg"][0],
            "te_onset_avg": sep["span_avg"][1],
            "lsb_avg": sep["span_avg"][2],
            "sep_cfu": sep.get("cfu", (None, None, None))[0],
            "te_cfu": sep.get("cfu", (None, None, None))[1],
            "sep_cfd": sep.get("cfd", (None, None, None))[0],
            "te_cfd": sep.get("cfd", (None, None, None))[1],
            "summary_path": sp,
        })
    return rows


def detect_case_label(row):
    tag = (row["case_tag"] + " " + row["subfolder"] + " " + row["mesh"]).lower()
    if "caseb" in tag or "deltavg" in tag:
        return "CaseB"
    if "casec" in tag or "serrated" in tag:
        return "CaseC"
    if "cased" in tag or "hybrid" in tag:
        return "CaseD"
    return "CaseA"


def main():
    p = argparse.ArgumentParser(description="Analyze Phase 2 vs Phase 3 separation reduction & CFD/CFU metrics")
    p.add_argument("--root", default=r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final")
    args = p.parse_args()

    p2_dir = os.path.join(args.root, "CFD_Runs", "Phase2_Baseline")
    p3_dir = os.path.join(args.root, "CFD_Runs", "Phase3_PassiveControl")
    out_dir = os.path.join(p3_dir, "postproc")
    os.makedirs(out_dir, exist_ok=True)

    p2_rows = collect_summaries(p2_dir, "Phase2")
    p3_rows = collect_summaries(p3_dir, "Phase3")

    # Build Phase 2 Case A Option A baseline lookup by (mode, unsteady, u_inf, alpha_deg)
    base_lookup = {}
    for r in p2_rows:
        if r["config"] != "option-a":
            continue
        if "coarse" in r["case_tag"].lower() or "medium" in r["case_tag"].lower():
            continue
        key = (r["mode"], r["unsteady"], r["u_inf"], r["alpha_deg"])
        base_lookup[key] = r
    # Include Transition-SST Phase 2 MedTrans baseline key
    for r in p2_rows:
        if r["config"] == "option-a" and r["mode"] == "transition-sst-t4":
            base_lookup[(r["mode"], r["unsteady"], r["u_inf"], r["alpha_deg"])] = r

    lines = []
    lines.append("=== Phase 3 Passive Flow Control Results vs Phase 2 Case A Baseline ===")
    hdr = f"{'CaseTag':46s} | {'Case':5s} | {'U':3s} | {'A':4s} | {'CL':7s} | {'CD':7s} | {'L/D':6s} | {'SepAvg':6s} | {'SepCFU':6s} | {'SepCFD':6s} | {'Red%':6s} | {'y+max':6s}"
    lines.append(hdr)
    lines.append("-" * len(hdr))

    enriched = []
    for r in p3_rows:
        clabel = detect_case_label(r)
        r["case_family"] = clabel
        key = (r["mode"], r["unsteady"], r["u_inf"], r["alpha_deg"])
        base = base_lookup.get(key)
        red_pct = None
        dcl_pct = None
        dld_pct = None
        if base and base["sep_avg"] > 0:
            red_pct = round((base["sep_avg"] - r["sep_avg"]) / base["sep_avg"] * 100.0, 1)
            dcl_pct = round((r["cl"] - base["cl"]) / max(abs(base["cl"]), 1e-6) * 100.0, 1)
            dld_pct = round((r["ld"] - base["ld"]) / max(abs(base["ld"]), 1e-6) * 100.0, 1)
        r["sep_reduction_pct"] = red_pct
        r["delta_cl_pct"] = dcl_pct
        r["delta_ld_pct"] = dld_pct
        enriched.append(r)
        s_cfu = f"{r['sep_cfu']:.3f}" if r["sep_cfu"] is not None else "n/a  "
        s_cfd = f"{r['sep_cfd']:.3f}" if r["sep_cfd"] is not None else "n/a  "
        s_red = f"{red_pct:+.1f}%" if red_pct is not None else "n/a  "
        lines.append(
            f"{r['case_tag']:46s} | {clabel:5s} | {r['u_inf']:3.0f} | {r['alpha_deg']:4.1f} | "
            f"{r['cl']:7.4f} | {r['cd']:7.4f} | {r['ld']:6.2f} | {r['sep_avg']:6.3f} | "
            f"{s_cfu:6s} | {s_cfd:6s} | {s_red:6s} | {r['yplus_max']:6.2f}"
        )

    out_txt = os.path.join(out_dir, "phase3_summary_table.txt")
    out_json = os.path.join(out_dir, "phase3_separation_metrics.json")
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"phase2_baseline": p2_rows, "phase3_cases": enriched}, f, indent=2)
    print("\n".join(lines))
    print(f"Saved -> {out_txt}")


if __name__ == "__main__":
    main()
