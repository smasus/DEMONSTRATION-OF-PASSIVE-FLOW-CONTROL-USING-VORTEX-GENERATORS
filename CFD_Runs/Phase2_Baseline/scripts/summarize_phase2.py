import glob
import json
import os
import sys

sys.path.insert(0, r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\Experiment_Prep")
from analyze_cfd_and_tunnel import (
    apply_blockage_correction,
    compute_separation_metrics,
    parse_fluent_xy,
)


def load_dir_summaries(folder):
    rows = []
    if not os.path.isdir(folder):
        return rows
    for p in sorted(glob.glob(os.path.join(folder, "*_summary.json"))):
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        forces = d.get("forces", {})
        fin = forces.get("final", {})
        tmean = forces.get("tail_mean", {})
        tbnd = forces.get("tail_band_pct", {})
        tag = d.get("case_tag", os.path.basename(p))
        # Match corresponding tau_w file
        tau_cands = glob.glob(os.path.join(folder, f"{tag}_tau_w*.xy"))
        sep = {}
        if tau_cands:
            xc, tau = parse_fluent_xy(tau_cands[0])
            sep = compute_separation_metrics(xc, tau)
        rows.append(
            {
                "case_tag": tag,
                "u_inf": d.get("u_inf"),
                "alpha": d.get("alpha_deg"),
                "mode": d.get("mode"),
                "unsteady": d.get("unsteady", False),
                "wall_faces": d.get("wall_faces"),
                "yplus_max": d.get("yplus", {}).get("max"),
                "yplus_mean": d.get("yplus", {}).get("mean"),
                "cl_final": fin.get("cl-mon"),
                "cd_final": fin.get("cd-mon"),
                "cm_final": fin.get("cm-mon"),
                "cl_tail": tmean.get("cl-mon"),
                "cd_tail": tmean.get("cd-mon"),
                "cm_tail": tmean.get("cm-mon"),
                "cl_band_pct": tbnd.get("cl-mon"),
                "cd_band_pct": tbnd.get("cd-mon"),
                "cl_tot_tail": tmean.get("cl-total-mon"),
                "cd_tot_tail": tmean.get("cd-total-mon"),
                "te_sep_onset": sep.get("te_sep_onset"),
                "lsb_onset": sep.get("lsb_onset"),
                "lsb_reat": sep.get("lsb_reat"),
                "total_sep": sep.get("total_sep_fraction"),
            }
        )
    return rows


def print_table(title, rows):
    print(f"\n=== {title} ({len(rows)} cases) ===")
    if not rows:
        return
    print(
        f"{'CaseTag':46s} | {'Faces':>6s} | {'y+max':>5s} | {'CL_mean':>8s} | {'CD_mean':>8s} | "
        f"{'CM_mean':>8s} | {'L/D':>6s} | {'Band%':>7s} | {'Sep':>6s} | {'TE_on':>6s}"
    )
    print("-" * 128)
    for r in sorted(rows, key=lambda x: (str(x["mode"]), x["u_inf"] or 0, x["alpha"] or 0, x["case_tag"])):
        cl = r["cl_tail"] if r["cl_tail"] is not None else float("nan")
        cd = r["cd_tail"] if r["cd_tail"] is not None else float("nan")
        cm = r["cm_tail"] if r["cm_tail"] is not None else float("nan")
        ld = (cl / cd) if (cd and abs(cd) > 1e-9) else float("nan")
        yp = r["yplus_max"] if r["yplus_max"] is not None else float("nan")
        bp = r["cl_band_pct"] if r["cl_band_pct"] is not None else float("nan")
        sp = f"{r['total_sep']:.3f}" if r["total_sep"] is not None else "  n/a"
        te = f"{r['te_sep_onset']:.3f}" if r["te_sep_onset"] is not None else "  none"
        print(
            f"{r['case_tag'][:46]:46s} | {str(r['wall_faces']):>6s} | {yp:5.2f} | {cl:8.4f} | {cd:8.4f} | "
            f"{cm:8.4f} | {ld:6.2f} | {bp:7.3f} | {sp:>6s} | {te:>6s}"
        )


if __name__ == "__main__":
    base = r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\CFD_Runs\Phase2_Baseline"
    for name, sub in [
        ("2D Baseline & Grid/Model/Re Check", "results_2d"),
        ("3D Option A GCI (U=25, A=14 deg)", "results_3d_gci"),
        ("3D Option A Polar, Transition-SST, Re & URANS", "results_3d_polar"),
        ("3D Option B Wind Tunnel Baseline (0 deg)", "results_optb"),
    ]:
        rows = load_dir_summaries(os.path.join(base, sub))
        print_table(name, rows)
        if sub == "results_optb" and rows:
            for r in rows:
                if r["cl_tot_tail"] is not None:
                    corr = apply_blockage_correction(r["alpha"], r["cl_tail"], r["cd_tail"], r["cm_tail"] or 0.0)
                    print(
                        f"  [Option B Total w/ Endplate]: CL_tot={r['cl_tot_tail']:.4f}, CD_tot={r['cd_tot_tail']:.4f} "
                        f"| Rae&Pope wing-only CL_corr={corr['cl_corr']:.4f}, CD_corr={corr['cd_corr']:.4f}"
                    )
