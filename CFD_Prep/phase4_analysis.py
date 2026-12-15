"""
Phase 4 Wind Tunnel (Option B) Validation, Endplate Tare, Spanwise Corner Separation,
Rae & Pope (1984) Blockage Correction, and Experimental Rig Prediction Analyzer.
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
CFD_PREP = os.path.join(ROOT_DIR, "CFD_Prep")
for d in (EXP_DIR, CFD_PREP):
    if d not in sys.path:
        sys.path.insert(0, d)

from analyze_cfd_and_tunnel import apply_blockage_correction
from phase3_analysis import compute_sep_metrics, naca4412_camber_and_upper_z


def parse_optb_span_separation(summary_path):
    """
    Compute full-span, midspan (X<=25mm), mid-wing (35<=X<=65mm), and corner-junction (80<=X<=100mm)
    separation metrics on Option B's 0..100 mm wing span.
    """
    base = summary_path[:-len("_summary.json")]
    span_csv = base + "_span_channels.csv"
    tau_xy = base + "_tau_wy.xy"

    all_pts, mid_pts, midw_pts, corner_pts = [], [], [], []
    if os.path.isfile(span_csv):
        with open(span_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                xs = float(row["x_span_m"])
                pos = float(row["y_chord_m"])
                vert = float(row["z_vert_m"])
                tau = float(row["tau_wy"])
                z_cam, _ = naca4412_camber_and_upper_z(pos)
                if vert < z_cam:
                    continue
                all_pts.append((pos, tau))
                if xs <= 0.025:
                    mid_pts.append((pos, tau))
                elif 0.035 <= xs <= 0.065:
                    midw_pts.append((pos, tau))
                elif xs >= 0.080:
                    corner_pts.append((pos, tau))
    elif os.path.isfile(tau_xy):
        with open(tau_xy, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                pos, vert, tau = map(float, line.split()[:3])
                z_cam, _ = naca4412_camber_and_upper_z(pos)
                if vert >= z_cam:
                    all_pts.append((pos, tau))

    return {
        "span_avg": compute_sep_metrics(all_pts),
        "midspan": compute_sep_metrics(mid_pts) if mid_pts else (None, None, None),
        "midwing": compute_sep_metrics(midw_pts) if midw_pts else (None, None, None),
        "corner": compute_sep_metrics(corner_pts) if corner_pts else (None, None, None),
    }


def collect_optb_runs(root_dir):
    p2_optb = os.path.join(root_dir, "CFD_Runs", "Phase2_Baseline", "results_optb")
    p4_dir = os.path.join(root_dir, "CFD_Runs", "Phase4_WindTunnel")
    files = []
    if os.path.isdir(p2_optb):
        files.extend(sorted(glob.glob(os.path.join(p2_optb, "*_summary.json"))))
    if os.path.isdir(p4_dir):
        files.extend(sorted(glob.glob(os.path.join(p4_dir, "**", "*_summary.json"), recursive=True)))

    rows = []
    for sp in files:
        with open(sp, "r", encoding="utf-8") as f:
            d = json.load(f)
        forces = data_forces = d.get("forces", {})
        tm = data_forces.get("tail_mean", {})
        tb = data_forces.get("tail_band_pct", {})
        yp = d.get("yplus", {})

        cl_w = float(tm.get("cl-mon") or 0.0)
        cd_w = float(tm.get("cd-mon") or 0.0)
        cm_w = float(tm.get("cm-mon") or 0.0)
        cl_tot = float(tm.get("cl-total-mon") or cl_w)
        cd_tot = float(tm.get("cd-total-mon") or cd_w)
        cm_tot = float(tm.get("cm-total-mon") or cm_w)

        alpha = float(d.get("alpha_deg", 0.0))
        blk = apply_blockage_correction(alpha, cl_w, cd_w, cm_w)
        sep = parse_optb_span_separation(sp)

        dcd_ep = cd_tot - cd_w
        tare_pct = (dcd_ep / cd_tot * 100.0) if abs(cd_tot) > 1e-9 else 0.0
        rows.append({
            "subfolder": os.path.basename(os.path.dirname(sp)),
            "case_tag": d.get("case_tag", ""),
            "mesh": os.path.basename(d.get("mesh", "")),
            "mode": d.get("mode", ""),
            "unsteady": bool(d.get("unsteady", False)),
            "u_inf": float(d.get("u_inf", 25.0)),
            "alpha_deg": alpha,
            "wall_faces": int(d.get("wall_faces", 0)),
            "yplus_max": round(float(yp.get("max", 0.0)), 2),
            "cl_wing": round(cl_w, 4),
            "cd_wing": round(cd_w, 4),
            "cm_wing": round(cm_w, 4),
            "ld_wing": round(cl_w / cd_w, 2) if abs(cd_w) > 1e-9 else 0.0,
            "cl_total": round(cl_tot, 4),
            "cd_total": round(cd_tot, 4),
            "ld_total": round(cl_tot / cd_tot, 2) if abs(cd_tot) > 1e-9 else 0.0,
            "cd_endplate_tare": round(dcd_ep, 4),
            "tare_share_pct": round(tare_pct, 1),
            "alpha_corr": round(blk["alpha_corr"], 2),
            "eps_total_pct": round(blk["eps_total"] * 100.0, 2),
            "cl_corr": round(blk["cl_corr"], 4),
            "cd_corr": round(blk["cd_corr"], 4),
            "band_cl_pct": round(float(tb.get("cl-mon") or 0.0), 3),
            "sep_avg": sep["span_avg"][0],
            "te_onset_avg": sep["span_avg"][1],
            "sep_midspan": sep["midspan"][0],
            "sep_midwing": sep["midwing"][0],
            "sep_corner": sep["corner"][0],
            "summary_path": sp,
        })
    return rows


def main():
    p = argparse.ArgumentParser(description="Analyze Phase 4 Option B Wind Tunnel & Blockage Validation")
    p.add_argument("--root", default=r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final")
    args = p.parse_args()

    optb_rows = collect_optb_runs(args.root)
    p3_json = os.path.join(args.root, "CFD_Runs", "Phase3_PassiveControl", "postproc", "phase3_separation_metrics.json")
    p2_opta = {}
    p3_by_case = {}
    if os.path.isfile(p3_json):
        with open(p3_json, "r", encoding="utf-8") as f:
            p3d = json.load(f)
        for r in p3d.get("phase2_baseline", []):
            if r.get("config") == "option-a" and r.get("mode") == "kw-sst-gpu" and not r.get("unsteady") and r.get("u_inf") == 25 and "Coarse" not in r["case_tag"] and "Medium" not in r["case_tag"]:
                p2_opta[r["alpha_deg"]] = r
        for r in p3d.get("phase3_cases", []):
            if r.get("mode") == "kw-sst-gpu" and not r.get("unsteady") and r.get("u_inf") == 25 and "_GCI_" not in r["case_tag"]:
                p3_by_case[(r["case_family"], r["alpha_deg"])] = r

    out_dir = os.path.join(args.root, "CFD_Runs", "Phase4_WindTunnel", "postproc")
    os.makedirs(out_dir, exist_ok=True)

    lines = []
    lines.append("=== Phase 4 Option B (300x300 mm Wind Tunnel + 160 mm Endplate) Summary ===")
    hdr = f"{'CaseTag':46s} | {'U':3s} | {'A':4s} | {'CLw':6s} | {'CDw':6s} | {'CLt':6s} | {'CDt':6s} | {'CDep':6s} | {'Tare%':5s} | {'CLc':6s} | {'CDc':6s} | {'Sep':5s} | {'SepCnr':6s}"
    lines.append(hdr)
    lines.append("-" * len(hdr))
    for r in optb_rows:
        sc = f"{r['sep_corner']:.3f}" if r["sep_corner"] is not None else "n/a   "
        sa = f"{r['sep_avg']:.3f}" if r["sep_avg"] is not None else "n/a  "
        lines.append(
            f"{r['case_tag']:46s} | {r['u_inf']:3.0f} | {r['alpha_deg']:4.1f} | "
            f"{r['cl_wing']:6.4f} | {r['cd_wing']:6.4f} | {r['cl_total']:6.4f} | {r['cd_total']:6.4f} | "
            f"{r['cd_endplate_tare']:6.4f} | {r['tare_share_pct']:4.1f}% | "
            f"{r['cl_corr']:6.4f} | {r['cd_corr']:6.4f} | {sa:5s} | {sc:6s}"
        )

    # Compute Option B tunnel predictions for Cases A, B, C, D across 0..18 deg (25 m/s)
    optb_polar = {
        r["alpha_deg"]: r for r in optb_rows
        if r["mode"] == "kw-sst-gpu" and not r["unsteady"] and r["u_inf"] == 25.0 and "Coarse" not in r["case_tag"] and "Fine" not in r["case_tag"]
    }
    rig_preds = []
    if optb_polar and p2_opta:
        lines.append("\n=== Expected 300x300 mm Wind Tunnel Rig Targets (Wing + Endplate, U=25 m/s) ===")
        phdr = f"{'Alpha':5s} | {'OptA_A_CL':9s} | {'OptB_A_CLt':10s} | {'OptB_A_CDt':10s} | {'Pred_B_CLt':10s} | {'Pred_B_CDt':10s} | {'Pred_C_CLt':10s} | {'Pred_D_CLt':10s}"
        lines.append(phdr)
        lines.append("-" * len(phdr))
        for a in sorted(optb_polar):
            rb = optb_polar[a]
            ra = p2_opta.get(a)
            if not ra:
                continue
            # Finite-aspect blockage slope transfer + endplate tare
            row_p = {"alpha_deg": a, "OptA_CaseA_CL": ra["cl"], "OptB_CaseA_CLw": rb["cl_wing"], "OptB_CaseA_CDw": rb["cd_wing"], "OptB_CaseA_CLt": rb["cl_total"], "OptB_CaseA_CDt": rb["cd_total"], "cd_endplate_tare": rb["cd_endplate_tare"]}
            # Transfer factor: ratio of attached Option B/Option A slope near 4-12 deg ~0.85 finite-AR factor + inverse blockage
            slope_scale = min(1.05, max(0.75, rb["cl_wing"] / max(ra["cl"], 1e-4)))
            for fam in ("CaseB", "CaseC", "CaseD"):
                rc = p3_by_case.get((fam, a))
                if rc:
                    dcl = (rc["cl"] - ra["cl"]) * slope_scale
                    dcd = rc["cd"] - ra["cd"]
                    row_p[f"{fam}_Pred_CLw"] = round(rb["cl_wing"] + dcl, 4)
                    row_p[f"{fam}_Pred_CLt"] = round(rb["cl_total"] + dcl, 4)
                    row_p[f"{fam}_Pred_CDw"] = round(max(0.015, rb["cd_wing"] + dcd), 4)
                    row_p[f"{fam}_Pred_CDt"] = round(max(0.040, rb["cd_total"] + dcd), 4)
            rig_preds.append(row_p)
            lines.append(
                f"{a:5.1f} | {ra['cl']:9.4f} | {rb['cl_total']:10.4f} | {rb['cd_total']:10.4f} | "
                f"{row_p.get('CaseB_Pred_CLt', 0.0):10.4f} | {row_p.get('CaseB_Pred_CDt', 0.0):10.4f} | "
                f"{row_p.get('CaseC_Pred_CLt', 0.0):10.4f} | {row_p.get('CaseD_Pred_CLt', 0.0):10.4f}"
            )

    out_txt = os.path.join(out_dir, "phase4_summary_table.txt")
    out_json = os.path.join(out_dir, "phase4_validation_metrics.json")
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"option_b_runs": optb_rows, "rig_predictions": rig_preds}, f, indent=2)
    print("\n".join(lines))
    print(f"Saved -> {out_txt}")


if __name__ == "__main__":
    main()
