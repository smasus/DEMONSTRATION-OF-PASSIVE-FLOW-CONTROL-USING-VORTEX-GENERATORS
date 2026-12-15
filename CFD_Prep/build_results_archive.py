"""
Build organized Master Data CSVs, Executive Matplotlib Charts, and Phase-Sweep Animations
inside `D:\\MANSOOR ALAM\\Vortex_Generator_NACA4412 final\\Project_Results_Archive\\`.
Strictly stores temp artifacts on D: and reads converged CFD outputs.
"""
import argparse
import csv
import glob
import json
import os
import sys

PROJ_ROOT = r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
TMP_DIR = os.path.join(PROJ_ROOT, "_tmp")
os.makedirs(TMP_DIR, exist_ok=True)
os.environ["TEMP"] = TMP_DIR
os.environ["TMP"] = TMP_DIR

LIBS_DIR = os.path.join(PROJ_ROOT, "CFD_Prep", "_libs")
if os.path.isdir(LIBS_DIR) and LIBS_DIR not in sys.path:
    sys.path.insert(0, LIBS_DIR)

sys.path.insert(0, os.path.join(PROJ_ROOT, "CFD_Prep"))
sys.path.insert(0, os.path.join(PROJ_ROOT, "Experiment_Prep"))
from analyze_cfd_and_tunnel import (
    apply_blockage_correction,
    compute_separation_metrics,
    parse_fluent_xy,
)
from phase3_analysis import detect_case_label, parse_case_separation
from phase4_analysis import collect_optb_runs

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image


def load_all_summaries(phase_dir, phase_label):
    rows = []
    if not os.path.isdir(phase_dir):
        return rows
    for p in sorted(glob.glob(os.path.join(phase_dir, "**", "*_summary.json"), recursive=True)):
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        folder = os.path.dirname(p)
        subname = os.path.basename(folder)
        tag = d.get("case_tag", os.path.basename(p))
        forces = d.get("forces", {})
        fin = forces.get("final", {})
        tmean = forces.get("tail_mean", {})
        tbnd = forces.get("tail_band_pct", {})
        yp = d.get("yplus", {})

        tau_cands = glob.glob(os.path.join(folder, f"{tag}_tau_w*.xy"))
        span_csv = os.path.join(folder, f"{tag}_span_channels.csv")
        sep = {}
        sep_cfu = None
        sep_cfd = None
        if os.path.isfile(span_csv):
            sp = parse_case_separation(p)
            sa = sp.get("span_avg", (None, None, None))
            sep = {
                "total_sep_fraction": sa[0],
                "te_sep_onset": None if sa[1] == "none" else sa[1],
                "lsb_onset": None if sa[2] == "none" else float(str(sa[2]).split("-")[0]),
                "lsb_reat": None if sa[2] == "none" else float(str(sa[2]).split("-")[1]),
            }
            if "cfu" in sp:
                sep_cfu = sp["cfu"][0]
            if "cfd" in sp:
                sep_cfd = sp["cfd"][0]
        elif tau_cands:
            xc, tau = parse_fluent_xy(tau_cands[0])
            sep = compute_separation_metrics(xc, tau)

        cl_m = tmean.get("cl-mon")
        cd_m = tmean.get("cd-mon")
        ld_m = (cl_m / cd_m) if (cl_m is not None and cd_m and abs(cd_m) > 1e-9) else None
        row_obj = {
            "phase": phase_label,
            "group": subname,
            "case_tag": tag,
            "config": d.get("config", "option-a" if "OptA" in tag or "optiona" in tag else "option-b"),
            "mode": d.get("mode"),
            "unsteady": d.get("unsteady", False),
            "u_inf_ms": d.get("u_inf"),
            "alpha_deg": d.get("alpha_deg"),
            "wall_faces": d.get("wall_faces"),
            "yplus_min": yp.get("min"),
            "yplus_mean": yp.get("mean"),
            "yplus_max": yp.get("max"),
            "cl_final": fin.get("cl-mon"),
            "cd_final": fin.get("cd-mon"),
            "cm_final": fin.get("cm-mon"),
            "cl_tail_mean": cl_m,
            "cd_tail_mean": cd_m,
            "cm_tail_mean": tmean.get("cm-mon"),
            "l_over_d_mean": ld_m,
            "cl_band_pct": tbnd.get("cl-mon"),
            "cd_band_pct": tbnd.get("cd-mon"),
            "cl_total_tail": tmean.get("cl-total-mon"),
            "cd_total_tail": tmean.get("cd-total-mon"),
            "total_sep_frac": sep.get("total_sep_fraction"),
            "sep_cfu_frac": sep_cfu,
            "sep_cfd_frac": sep_cfd,
            "te_sep_onset": sep.get("te_sep_onset"),
            "lsb_onset": sep.get("lsb_onset"),
            "lsb_reat": sep.get("lsb_reat"),
            "summary_path": p,
        }
        row_obj["case_family"] = detect_case_label({
            "case_tag": tag,
            "subfolder": subname,
            "mesh": os.path.basename(d.get("mesh", "")),
        })
        rows.append(row_obj)
    return rows


def write_master_csv(rows, out_csv):
    if not rows:
        return
    cols = [k for k in rows[0].keys() if k != "summary_path"]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in cols})


def export_bl_taps_csv(post_dir, out_csv):
    files = sorted(glob.glob(os.path.join(post_dir, "bl_taps_*.json")))
    if not files:
        return []
    records = []
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_name", "record_type", "station_or_tap", "surface", "x_over_c", "value_1_mm_or_cp", "value_2_Ue_ms", "h_vg_over_delta"])
        for fp in files:
            cname = os.path.basename(fp).replace("bl_taps_", "").replace(".json", "")
            with open(fp, "r", encoding="utf-8") as jf:
                d = json.load(jf)
            records.append((cname, d))
            by_span = d.get("bl_by_span")
            if by_span:
                for skey, sdict in by_span.items():
                    for st, info in sdict.items():
                        w.writerow([cname, f"BL_{skey}", st, "upper", st.replace("x/c=", ""), info.get("delta_99_mm"), info.get("u_edge_ms"), info.get("u_at_0p5mm_over_uedge")])
            else:
                for st, info in d.get("bl_profiles", {}).items():
                    w.writerow([cname, "BL_delta99", st, "upper", st.replace("x/c=", ""), info.get("delta_99_mm"), info.get("u_edge_ms"), info.get("h_vg_over_delta")])
            ch_taps = d.get("taps_cp_channels")
            if ch_taps:
                for ch_name, tlist in ch_taps.items():
                    for tp in tlist:
                        w.writerow([cname, f"Tap_Cp_{ch_name}", tp.get("tap"), tp.get("surface"), tp.get("x/c"), tp.get("cp"), "", ""])
            else:
                for tp in d.get("taps_cp", []):
                    w.writerow([cname, "Tap_Cp", tp.get("tap"), tp.get("surface"), tp.get("x/c"), tp.get("cp"), "", ""])
    return records


def save_mp4_or_gif(frame_paths, out_base, fps=1.5):
    if not frame_paths:
        return
    imgs = [Image.open(p).convert("RGB") for p in frame_paths]
    gif_path = out_base + ".gif"
    imgs[0].save(gif_path, save_all=True, append_images=imgs[1:], duration=int(1000 / fps), loop=0)
    print(f"[Archive] Saved GIF -> {gif_path} ({len(imgs)} frames)")
    try:
        import imageio
        import numpy as np

        mp4_path = out_base + ".mp4"
        with imageio.get_writer(mp4_path, fps=fps, codec="libx264", quality=8) as w:
            for im in imgs:
                w.append_data(np.asarray(im))
        print(f"[Archive] Saved MP4 -> {mp4_path}")
    except Exception as exc:
        print(f"[Archive] MP4 skipped ({exc}); GIF retained cleanly.")


def build_phase2_charts(rows, bl_records, charts_dir, anim_dir):
    p2_dir = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline")

    # 1. Polar comparison: 2D vs 3D at U=25
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15, 4.8), dpi=180)
    series = [
        ("2D Transition-SST (Med)", lambda r: r["group"] == "results_2d" and r["mode"] == "transition-sst-t4" and r["u_inf_ms"] == 25 and "_Fine" not in r["case_tag"], "-o", "#1f77b4"),
        ("2D k-omega SST (Med)", lambda r: r["group"] == "results_2d" and r["mode"] == "kw-sst-cpu" and r["u_inf_ms"] == 25, "--s", "#ff7f0e"),
        ("3D k-omega SST (Fine GPU)", lambda r: r["group"] in ("results_3d_polar", "results_3d_gci") and r["mode"] == "kw-sst-gpu" and not r["unsteady"] and r["u_inf_ms"] == 25 and ("Coarse" not in r["case_tag"] and "Medium" not in r["case_tag"]), "-^", "#2ca02c"),
        ("3D Transition-SST (Med)", lambda r: r["group"] == "results_3d_polar" and r["mode"] == "transition-sst-t4", "-D", "#d62728"),
        ("3D URANS Mean (Fine)", lambda r: r["group"] == "results_3d_polar" and r["unsteady"], "X", "#9467bd"),
        ("Option B Tunnel (0 deg)", lambda r: r["group"] == "results_optb", "*", "#111111"),
    ]
    for label, pred, fmt, col in series:
        sub = sorted([r for r in rows if pred(r)], key=lambda x: x["alpha_deg"])
        if not sub:
            continue
        al = [r["alpha_deg"] for r in sub]
        cl = [r["cl_tail_mean"] for r in sub]
        cd = [r["cd_tail_mean"] for r in sub]
        ld = [r["l_over_d_mean"] for r in sub]
        ax1.plot(al, cl, fmt, color=col, label=label, markersize=6, linewidth=1.8)
        ax2.plot(al, cd, fmt, color=col, label=label, markersize=6, linewidth=1.8)
        ax3.plot(al, ld, fmt, color=col, label=label, markersize=6, linewidth=1.8)

    for ax, yl, tt in [(ax1, "Lift Coefficient $C_L$", "Lift Polar $C_L$ vs $\\alpha$"), (ax2, "Drag Coefficient $C_D$", "Drag Polar $C_D$ vs $\\alpha$"), (ax3, "Aerodynamic Efficiency $L/D$", "Efficiency $L/D$ vs $\\alpha$")]:
        ax.set_xlabel("Angle of Attack $\\alpha$ (deg)")
        ax.set_ylabel(yl)
        ax.set_title(tt)
        ax.grid(True, alpha=0.3)
    ax1.legend(fontsize=7.5, loc="lower right")
    fig.suptitle("Phase 2 Baseline NACA 4412 (Case A, $U_\\infty = 25\\ \\mathrm{m/s},\\ Re_c = 2.05 \\times 10^5$)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(charts_dir, "01_Phase2_Polar_2D_vs_3D.png"), dpi=180)
    plt.close(fig)

    # 2. 3D GCI
    gci = sorted([r for r in rows if r["group"] == "results_3d_gci"], key=lambda r: r["wall_faces"] or 0)
    if gci:
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.2), dpi=180)
        names = ["Coarse\n(129k)", "Medium\n(341k)", "Fine\n(649k)"]
        cls = [r["cl_tail_mean"] for r in gci]
        cds = [r["cd_tail_mean"] for r in gci]
        seps = [r["te_sep_onset"] for r in gci]
        a1.plot(names, cls, "-o", color="#1f77b4", lw=2, ms=8, label="$C_{L,\\mathrm{tail}}$")
        for i, v in enumerate(cls):
            a1.annotate(f"{v:.4f}", (i, v), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
        a1.set_title("3D GCI Lift Convergence ($\\Delta_{Med\\rightarrow Fine}=0.045\\%$)")
        a1.set_ylabel("$C_L$ at $14^\\circ$")
        a1.grid(True, alpha=0.3)

        ax2b = a2.twinx()
        l1 = a2.plot(names, cds, "-s", color="#ff7f0e", lw=2, ms=7, label="$C_D$")
        l2 = ax2b.plot(names, seps, "--^", color="#2ca02c", lw=2, ms=7, label="TE Sep $x/c$")
        a2.set_ylabel("$C_D$", color="#ff7f0e")
        ax2b.set_ylabel("TE Separation Onset ($x/c$)", color="#2ca02c")
        a2.set_title("3D GCI Drag & Separation Onset")
        a2.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(charts_dir, "02_Phase2_3D_GCI_Convergence.png"), dpi=180)
        plt.close(fig)

    # 3. 14-Tap Cp + BL Delta_99
    if bl_records:
        fig, (c1, c2) = plt.subplots(1, 2, figsize=(12.5, 4.8), dpi=180)
        cols_map = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]
        for idx, (cname, d) in enumerate(bl_records):
            taps = d.get("taps_cp", [])
            up = sorted([t for t in taps if t["surface"] == "upper"], key=lambda x: x["x/c"])
            lo = sorted([t for t in taps if t["surface"] == "lower"], key=lambda x: x["x/c"])
            col = cols_map[idx % len(cols_map)]
            c1.plot([t["x/c"] for t in up], [t["cp"] for t in up], "-o", color=col, ms=5, label=f"{cname} (Upper)")
            c1.plot([t["x/c"] for t in lo], [t["cp"] for t in lo], "--s", color=col, ms=4, alpha=0.65)
            bl = d.get("bl_profiles", {})
            xs = [float(k.split("=")[1]) for k in sorted(bl)]
            ds = [bl[k]["delta_99_mm"] for k in sorted(bl)]
            c2.plot(xs, ds, "-o", color=col, lw=2, ms=6, label=cname)

        c1.invert_yaxis()
        c1.axvline(0.20, color="k", ls=":", lw=1.3, label="VG Station ($x/c=0.20$)")
        c1.set_xlabel("Chordwise Position $x/c$")
        c1.set_ylabel("Pressure Coefficient $C_p$ (inverted)")
        c1.set_title("14-Tap Baseline $C_p$ Targets (U1..U10, L1..L4)")
        c1.grid(True, alpha=0.3)
        c1.legend(fontsize=7)

        c2.axhline(2.40, color="crimson", ls="--", lw=1.6, label="CAD VG Height $h_{VG}=2.40$ mm")
        c2.set_xlabel("Chordwise Station $x/c$")
        c2.set_ylabel("Boundary Layer Thickness $\\delta_{99}$ (mm)")
        c2.set_title("Extracted $\\delta_{99}$ vs VG Height ($h/\\delta_{99}=2.00-2.38$ at stall)")
        c2.grid(True, alpha=0.3)
        c2.legend(fontsize=7.5)
        fig.tight_layout()
        fig.savefig(os.path.join(charts_dir, "03_Phase2_Cp_Taps_and_BL_Thickness.png"), dpi=180)
        plt.close(fig)

    # 4. Upper wall shear tau_wy across 3D angles & animation frames
    polar_alphas = [0, 4, 8, 12, 14, 16, 18]
    frames = []
    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=180)
    for a in polar_alphas:
        if a == 14:
            p = os.path.join(p2_dir, "results_3d_gci", "optiona_kw-sst-gpu_U25_A14_Fine_tau_wy.xy")
        else:
            p = os.path.join(p2_dir, "results_3d_polar", f"optiona_kw-sst-gpu_U25_A{a}_tau_wy.xy")
        if os.path.isfile(p):
            xc, tw = parse_fluent_xy(p)
            ax.plot(xc, tw, lw=1.6, label=f"$\\alpha={a}^\\circ$")
    ax.axhline(0.0, color="k", ls="--", lw=1.2)
    ax.axvline(0.20, color="crimson", ls=":", lw=1.3, label="VG x/c=0.20")
    ax.set_xlabel("Upper Surface $x/c$")
    ax.set_ylabel("Streamwise Wall Shear $\\tau_{wy}$ (Pa)")
    ax.set_title("Phase 2 3D Upper-Surface Separation Progression ($\\tau_{wy} \\leq 0$)")
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(charts_dir, "04_Phase2_3D_WallShear_Separation.png"), dpi=180)
    plt.close(fig)

    # Frame-by-frame AoA animation (Polar curve + tau_wy split)
    p3d_kw = sorted([r for r in rows if r["group"] in ("results_3d_polar", "results_3d_gci") and r["mode"] == "kw-sst-gpu" and not r["unsteady"] and r["u_inf_ms"] == 25 and ("Coarse" not in r["case_tag"] and "Medium" not in r["case_tag"])], key=lambda x: x["alpha_deg"])
    all_al = [r["alpha_deg"] for r in p3d_kw]
    all_cl = [r["cl_tail_mean"] for r in p3d_kw]
    frame_tmp = os.path.join(TMP_DIR, "p2_anim_frames")
    os.makedirs(frame_tmp, exist_ok=True)
    for idx, a in enumerate(polar_alphas):
        p = os.path.join(p2_dir, "results_3d_gci" if a == 14 else "results_3d_polar", f"optiona_kw-sst-gpu_U25_A{a}{'_Fine' if a == 14 else ''}_tau_wy.xy")
        if not os.path.isfile(p):
            continue
        xc, tw = parse_fluent_xy(p)
        m = compute_separation_metrics(xc, tw)
        ffig, (fa1, fa2) = plt.subplots(1, 2, figsize=(11.5, 4.5), dpi=130)
        fa1.plot(all_al, all_cl, "--", color="gray", alpha=0.6)
        fa1.plot(all_al[: idx + 1], all_cl[: idx + 1], "-o", color="#1f77b4", lw=2.2, ms=7)
        if idx < len(all_al):
            fa1.plot([all_al[idx]], [all_cl[idx]], "o", color="crimson", ms=11)
        fa1.set_xlim(-1, 19)
        fa1.set_ylim(0.2, 1.55)
        fa1.set_xlabel("Angle of Attack $\\alpha$ (deg)")
        fa1.set_ylabel("3D $C_L$")
        fa1.set_title(f"Baseline Lift Polar — $\\alpha = {a}^\\circ$ ($C_L = {all_cl[idx]:.3f}$)")
        fa1.grid(True, alpha=0.3)

        fa2.plot(xc, tw, color="#2ca02c", lw=2)
        fa2.fill_between(xc, tw, 0, where=[v <= 0 for v in tw], color="crimson", alpha=0.30, label=f"Separated ({m['total_sep_fraction']*100:.1f}%c)")
        fa2.axhline(0.0, color="k", ls="--", lw=1)
        fa2.axvline(0.20, color="navy", ls=":", lw=1.4, label="VG x/c=0.20")
        fa2.set_xlim(0.0, 1.0)
        fa2.set_ylim(-3.0, 12.0)
        fa2.set_xlabel("Upper Surface Chord $x/c$")
        fa2.set_ylabel("Wall Shear $\\tau_{wy}$ (Pa)")
        fa2.set_title(f"TE Sep Onset: {m['te_sep_onset']:.3f}c" if m["te_sep_onset"] else "Attached Flow")
        fa2.grid(True, alpha=0.3)
        fa2.legend(fontsize=8, loc="upper right")
        ffig.suptitle("Phase 2 NACA 4412 Baseline AoA Stall Progression (3D Fine GPU, 25 m/s)", fontweight="bold")
        ffig.tight_layout()
        fp = os.path.join(frame_tmp, f"frame_{idx:02d}_A{a}.png")
        ffig.savefig(fp, dpi=130)
        plt.close(ffig)
        frames.append(fp)
    save_mp4_or_gif(frames, os.path.join(anim_dir, "Phase2_Baseline_Stall_Sweep_0_to_18deg"), fps=1.2)


def build_phase3_charts(rows, p3_post_dir, charts_dir):
    """Generate executive Case A vs B vs C vs D passive flow control charts."""
    p2_3d = [
        r for r in rows
        if r["phase"] == "Phase2_Baseline"
        and r["config"] == "option-a"
        and r["group"] in ("results_3d_polar", "results_3d_gci")
        and "Coarse" not in r["case_tag"]
        and "Medium" not in r["case_tag"]
    ]
    p3_rows = [r for r in rows if r["phase"] == "Phase3_PassiveControl"]
    if not p3_rows:
        return

    # 5. Polar comparison Case A vs B vs C vs D (U=25, GPU steady + Trans-SST + URANS)
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=180)
    styles = {
        "CaseA": ("Case A (Baseline Smooth)", "#444444", "--o"),
        "CaseB": ("Case B (Delta VG)", "#1f77b4", "-s"),
        "CaseC": ("Case C (Serrated VG)", "#2ca02c", "-^"),
        "CaseD": ("Case D (Hybrid + Slot VG)", "#d62728", "-D"),
    }
    for fam in ["CaseA", "CaseB", "CaseC", "CaseD"]:
        lbl, col, fmt = styles[fam]
        pool = p2_3d if fam == "CaseA" else [r for r in p3_rows if r["case_family"] == fam]
        sub = sorted(
            [
                r for r in pool
                if r["mode"] == "kw-sst-gpu" and not r["unsteady"] and r["u_inf_ms"] == 25
                and ("_GCI_" not in r["case_tag"])
            ],
            key=lambda x: x["alpha_deg"],
        )
        if not sub:
            continue
        al = [r["alpha_deg"] for r in sub]
        ax1.plot(al, [r["cl_tail_mean"] for r in sub], fmt, color=col, lw=2.0, ms=6.5, label=lbl)
        ax2.plot(al, [r["cd_tail_mean"] for r in sub], fmt, color=col, lw=2.0, ms=6.5, label=lbl)
        ax3.plot(al, [r["l_over_d_mean"] for r in sub], fmt, color=col, lw=2.0, ms=6.5, label=lbl)

    # Overlay Transition-SST (12 & 14 deg) as open markers
    for fam in ["CaseA", "CaseB", "CaseC", "CaseD"]:
        _, col, _ = styles[fam]
        pool = rows if fam == "CaseA" else p3_rows
        ts = sorted(
            [
                r for r in pool
                if r["case_family"] == fam and r["mode"] == "transition-sst-t4"
                and ("2D" not in r["case_tag"]) and r["u_inf_ms"] == 25
            ],
            key=lambda x: x["alpha_deg"],
        )
        if ts:
            ax1.plot([r["alpha_deg"] for r in ts], [r["cl_tail_mean"] for r in ts], "*", color=col, ms=9, alpha=0.85,
                     label=f"{fam} Trans-SST" if fam == "CaseD" else None)

    for ax, yl, tt in [
        (ax1, "Lift Coefficient $C_L$", "3D Lift Polar $C_L$ vs $\\alpha$"),
        (ax2, "Drag Coefficient $C_D$", "3D Drag Polar $C_D$ vs $\\alpha$"),
        (ax3, "Aerodynamic Efficiency $L/D$", "Efficiency $L/D$ vs $\\alpha$"),
    ]:
        ax.set_xlabel("Angle of Attack $\\alpha$ (deg)")
        ax.set_ylabel(yl)
        ax.set_title(tt)
        ax.grid(True, alpha=0.3)
    ax1.legend(fontsize=7.5, loc="lower right")
    fig.suptitle("Phase 3 Passive Flow Control Polars: Case A vs B vs C vs D ($U_\\infty = 25\\ \\mathrm{m/s}$)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(charts_dir, "05_Phase3_Case_A_vs_B_vs_C_vs_D_Polar.png"), dpi=180)
    plt.close(fig)

    # 6. Separation Reduction % + CFU vs CFD Channel Comparison at 14 & 16 deg
    base_sep = {
        (r["mode"], r["alpha_deg"]): r["total_sep_frac"]
        for r in p2_3d
        if r["u_inf_ms"] == 25 and not r["unsteady"] and r["total_sep_frac"]
    }
    for r in rows:
        if r["phase"] == "Phase2_Baseline" and r["mode"] == "transition-sst-t4" and r["config"] == "option-a" and "2D" not in r["case_tag"]:
            base_sep[("transition-sst-t4", r["alpha_deg"])] = r["total_sep_frac"]

    fig, (s1, s2) = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=180)
    alphas_check = [12.0, 14.0, 16.0, 18.0]
    x_pos = list(range(len(alphas_check)))
    w = 0.24
    for fi, fam in enumerate(["CaseB", "CaseC", "CaseD"]):
        reds = []
        for a in alphas_check:
            bval = base_sep.get(("kw-sst-gpu", a))
            m = [r for r in p3_rows if r["case_family"] == fam and r["mode"] == "kw-sst-gpu" and not r["unsteady"] and r["u_inf_ms"] == 25 and abs(r["alpha_deg"] - a) < 0.1 and "_GCI_" not in r["case_tag"]]
            if m and bval and m[0]["total_sep_frac"] is not None:
                reds.append((bval - m[0]["total_sep_frac"]) / bval * 100.0)
            else:
                reds.append(0.0)
        offs = [xp + (fi - 1) * w for xp in x_pos]
        bars = s1.bar(offs, reds, width=w, color=styles[fam][1], label=styles[fam][0])
        for b, val in zip(bars, reds):
            s1.annotate(f"{val:+.1f}%", (b.get_x() + b.get_width() / 2.0, val), textcoords="offset points", xytext=(0, 3 if val >= 0 else -10), ha="center", fontsize=6.6, rotation=0)
    s1.set_ylim(-14, 94)
    s1.axhline(0.0, color="k", lw=1)
    s1.set_xticks(x_pos)
    s1.set_xticklabels([f"{a:.0f}$^\\circ$" for a in alphas_check])
    s1.set_ylabel("Separation Reduction vs Case A (%)")
    s1.set_title("Upper-Surface Separation Reduction ($\\tau_{wy} \\leq 0$, $25$ m/s)")
    s1.legend(fontsize=7.5)
    s1.grid(True, axis="y", alpha=0.3)

    # Panel 2: Span-Avg vs CFU (x=0mm) vs CFD (|x|>=4.2mm) at alpha=14 deg
    fams_all = ["CaseA", "CaseB", "CaseC", "CaseD"]
    vals_avg, vals_cfu, vals_cfd = [], [], []
    for fam in fams_all:
        pool = p2_3d if fam == "CaseA" else [r for r in p3_rows if r["case_family"] == fam]
        m = [r for r in pool if r["mode"] == "kw-sst-gpu" and not r["unsteady"] and r["u_inf_ms"] == 25 and abs(r["alpha_deg"] - 14.0) < 0.1 and "_GCI_" not in r["case_tag"]]
        if m:
            vals_avg.append((m[0]["total_sep_frac"] or 0.0) * 100.0)
            vals_cfu.append((m[0].get("sep_cfu_frac") if m[0].get("sep_cfu_frac") is not None else (m[0]["total_sep_frac"] or 0.0)) * 100.0)
            vals_cfd.append((m[0].get("sep_cfd_frac") if m[0].get("sep_cfd_frac") is not None else (m[0]["total_sep_frac"] or 0.0)) * 100.0)
        else:
            vals_avg.append(0.0); vals_cfu.append(0.0); vals_cfd.append(0.0)
    xf = list(range(len(fams_all)))
    s2.bar([i - 0.25 for i in xf], vals_avg, width=0.25, color="#555555", label="Span-Avg")
    s2.bar(xf, vals_cfu, width=0.25, color="#ff7f0e", label="CFU Center ($|X| \\leq 1.0$ mm)")
    s2.bar([i + 0.25 for i in xf], vals_cfd, width=0.25, color="#17becf", label="CFD Channel ($|X| \\geq 4.2$ mm)")
    s2.set_xticks(xf)
    s2.set_xticklabels(["Case A", "Case B", "Case C", "Case D"])
    s2.set_ylabel("Separated Suction Chord (%c)")
    s2.set_title("3D Downwash asymmetry: CFU vs CFD at $\\alpha = 14^\\circ$")
    s2.legend(fontsize=7.5)
    s2.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(charts_dir, "06_Phase3_Separation_Reduction_and_CFU_CFD.png"), dpi=180)
    plt.close(fig)

    # 7. Re Sweep (15, 20, 25 m/s at 14 deg) + Case D GCI Convergence
    fig, (r1, r2) = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=180)
    for fam in ["CaseA", "CaseB", "CaseC", "CaseD"]:
        lbl, col, fmt = styles[fam]
        pool = rows if fam == "CaseA" else p3_rows
        sub = sorted(
            [
                r for r in pool
                if r["case_family"] == fam and r["config"] == "option-a"
                and r["mode"] == "kw-sst-gpu" and not r["unsteady"]
                and abs(r["alpha_deg"] - 14.0) < 0.1
                and ("_Coarse" not in r["case_tag"] and "_Medium" not in r["case_tag"] and "_GCI_" not in r["case_tag"])
            ],
            key=lambda x: x["u_inf_ms"],
        )
        if sub:
            r1.plot([r["u_inf_ms"] for r in sub], [r["cl_tail_mean"] for r in sub], fmt, color=col, lw=2, ms=6.5, label=lbl)
    r1.set_xlabel("Freestream Velocity $U_\\infty$ (m/s)")
    r1.set_ylabel("$C_L$ at $\\alpha = 14^\\circ$")
    r1.set_title("Reynolds Number Scaling ($Re_c = 1.23\\mathrm{-}2.05 \\times 10^5$)")
    r1.set_xticks([15, 20, 25])
    r1.grid(True, alpha=0.3)
    r1.legend(fontsize=7.5)

    dgci = sorted([r for r in p3_rows if r["case_family"] == "CaseD" and ("_GCI_" in r["case_tag"] or (abs(r["alpha_deg"] - 14.0) < 0.1 and r["u_inf_ms"] == 25 and r["mode"] == "kw-sst-gpu" and not r["unsteady"]))], key=lambda x: x["wall_faces"] or 0)
    # Deduplicate if Medium appears both in GCI and polar
    seen_wf = set()
    dgci_u = []
    for r in dgci:
        if r["wall_faces"] not in seen_wf:
            seen_wf.add(r["wall_faces"])
            dgci_u.append(r)
    if dgci_u:
        grid_names = {6376: "Coarse\n(260k)", 11698: "Medium\n(462k)", 18242: "Fine\n(676k)"}
        lbls = [grid_names.get(r["wall_faces"], f"{r['wall_faces']//1000}k wf") for r in dgci_u]
        r2.plot(lbls, [r["cl_tail_mean"] for r in dgci_u], "-D", color="#d62728", lw=2, ms=7, label="$C_L$")
        for i, rv in enumerate(dgci_u):
            r2.annotate(f"{rv['cl_tail_mean']:.4f}", (i, rv["cl_tail_mean"]), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
        r2.set_ylim(1.45, 1.56)
        r2.set_ylabel("$C_L$ at $14^\\circ$")
        r2.set_title("Case D 3D GCI ($\\Delta_{Med\\rightarrow Fine}=1.86\\%\\ C_L,\\ 0.98\\%\\ C_D$)")
        r2.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(charts_dir, "07_Phase3_Re_Sweep_and_CaseD_GCI.png"), dpi=180)
    plt.close(fig)

    # 8. 14-Tap Cp Comparison (A vs B vs C vs D at 14 deg) + Wake Near-Wall Velocity Fullness (U_0.5mm / Ue at CFU & CFD)
    p3_bls = {}
    for fp in sorted(glob.glob(os.path.join(p3_post_dir, "bl_taps_*.json"))):
        cname = os.path.basename(fp).replace("bl_taps_", "").replace(".json", "")
        with open(fp, "r", encoding="utf-8") as jf:
            p3_bls[cname] = json.load(jf)
    if p3_bls:
        fig, (b1, b2) = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=180)
        cmap14 = {
            "CaseA_kw_A14": ("Case A Baseline", "#444444", "--o"),
            "CaseB_kw_A14": ("Case B Delta VG", "#1f77b4", "-s"),
            "CaseC_kw_A14": ("Case C Serrated VG", "#2ca02c", "-^"),
            "CaseD_kw_A14": ("Case D Hybrid+Slot", "#d62728", "-D"),
        }
        for key, (lbl, col, fmt) in cmap14.items():
            d = p3_bls.get(key)
            if not d:
                continue
            taps = d.get("taps_cp", [])
            up = sorted([t for t in taps if t["surface"] == "upper"], key=lambda x: x["x/c"])
            lo = sorted([t for t in taps if t["surface"] == "lower"], key=lambda x: x["x/c"])
            if up:
                b1.plot([t["x/c"] for t in up], [t["cp"] for t in up], fmt, color=col, lw=1.8, ms=5, label=f"{lbl} (Upper)")
            if lo:
                b1.plot([t["x/c"] for t in lo], [t["cp"] for t in lo], ":", color=col, lw=1.2, ms=3.5, alpha=0.6)
            bl_cfu = d.get("bl_by_span", {}).get("x=0.00mm") or d.get("bl_profiles", {})
            xs = sorted([float(k.split("=")[1]) for k in bl_cfu])
            u05 = [bl_cfu[f"x/c={x:.2f}"].get("u_at_0p5mm_over_uedge", 0.0) for x in xs]
            if xs:
                b2.plot(xs, u05, fmt, color=col, lw=2.0, ms=6, label=f"{lbl} (CFU X=0)")
        b1.invert_yaxis()
        b1.axvline(0.20, color="navy", ls=":", lw=1.2, label="VG x/c=0.20")
        b1.set_xlabel("Chordwise Position $x/c$")
        b1.set_ylabel("Pressure Coefficient $C_p$ (inverted)")
        b1.set_title("14-Tap Surface $C_p$ Distribution ($\\alpha = 14^\\circ$, $25$ m/s)")
        b1.grid(True, alpha=0.3)
        b1.legend(fontsize=7)

        b2.axvline(0.20, color="navy", ls=":", lw=1.2, label="VG x/c=0.20")
        b2.set_xlabel("Chordwise Station $x/c$")
        b2.set_ylabel("Near-Wall Velocity Ratio $U(0.5\\,\\mathrm{mm}) / U_e$")
        b2.set_title("Boundary-Layer Energizing Behind VGs ($\\alpha = 14^\\circ$)")
        b2.grid(True, alpha=0.3)
        b2.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(os.path.join(charts_dir, "08_Phase3_14Tap_Cp_and_Wake_BL.png"), dpi=180)
        plt.close(fig)


def build_phase4_charts(rows, p4_post_dir, charts_dir, anim_dir):
    """Generate Option B tunnel vs Option A comparison, GCI/corner sep, BL/Cp, and rig prediction charts."""
    optb_runs = collect_optb_runs(PROJ_ROOT)
    if not optb_runs:
        return

    p2_opta = sorted(
        [
            r for r in rows
            if r["phase"] == "Phase2_Baseline"
            and r["config"] == "option-a"
            and r["mode"] == "kw-sst-gpu"
            and not r["unsteady"]
            and r["u_inf_ms"] == 25
            and "Coarse" not in r["case_tag"]
            and "Medium" not in r["case_tag"]
        ],
        key=lambda x: x["alpha_deg"],
    )
    optb_pol = sorted(
        [
            r for r in optb_runs
            if r["mode"] == "kw-sst-gpu"
            and not r["unsteady"]
            and r["u_inf"] == 25.0
            and "Coarse" not in r["case_tag"]
            and "Fine" not in r["case_tag"]
        ],
        key=lambda x: x["alpha_deg"],
    )

    # 9. Option A vs Option B Raw Wing vs Option B Blockage-Corrected vs Wing+Endplate Total & Tare Drag
    if optb_pol and p2_opta:
        fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=180)
        al_a = [r["alpha_deg"] for r in p2_opta]
        al_b = [r["alpha_deg"] for r in optb_pol]
        al_c = [r["alpha_corr"] for r in optb_pol]

        ax1.plot(al_a, [r["cl_tail_mean"] for r in p2_opta], "--o", color="#444444", lw=1.8, ms=6, label="Option A Free-Air (Case A)")
        ax1.plot(al_b, [r["cl_wing"] for r in optb_pol], "-s", color="#1f77b4", lw=2.0, ms=6, label="Option B Wing-Only (Raw)")
        ax1.plot(al_c, [r["cl_corr"] for r in optb_pol], "-^", color="#2ca02c", lw=2.0, ms=6, label="Option B Rae-Pope Corrected")
        ax1.plot(al_b, [r["cl_total"] for r in optb_pol], ":D", color="#d62728", lw=1.6, ms=5, label="Option B Balance Total (w/ Endplate)")
        ax1.set_xlabel("Angle of Attack $\\alpha$ (deg)")
        ax1.set_ylabel("Lift Coefficient $C_L$")
        ax1.set_title("Tunnel Blockage & Aspect-Ratio Lift Effect")
        ax1.grid(True, alpha=0.3)
        ax1.legend(fontsize=7.2, loc="lower right")

        ax2.plot(al_a, [r["cd_tail_mean"] for r in p2_opta], "--o", color="#444444", lw=1.8, ms=6, label="Option A Free-Air $C_D$")
        ax2.plot(al_b, [r["cd_wing"] for r in optb_pol], "-s", color="#1f77b4", lw=2.0, ms=6, label="Option B Wing $C_D$")
        ax2.plot(al_b, [r["cd_total"] for r in optb_pol], "-D", color="#d62728", lw=2.0, ms=6, label="Option B Total $C_D$ (Wing + Endplate)")
        ax2.set_xlabel("Angle of Attack $\\alpha$ (deg)")
        ax2.set_ylabel("Drag Coefficient $C_D$")
        ax2.set_title("Drag Breakdown & Induced/Endplate Penalty")
        ax2.grid(True, alpha=0.3)
        ax2.legend(fontsize=7.2, loc="upper left")

        ax3.bar(al_b, [r["cd_wing"] for r in optb_pol], width=1.6, color="#1f77b4", label="Wing Drag $C_{D,w}$")
        ax3.bar(al_b, [r["cd_endplate_tare"] for r in optb_pol], bottom=[r["cd_wing"] for r in optb_pol], width=1.6, color="#ff7f0e", label="Endplate Tare $\\Delta C_{D,ep}$")
        for x, dw, de, pct in zip(al_b, [r["cd_wing"] for r in optb_pol], [r["cd_endplate_tare"] for r in optb_pol], [r["tare_share_pct"] for r in optb_pol]):
            ax3.annotate(f"{pct:.0f}%", (x, dw + de), textcoords="offset points", xytext=(0, 3), ha="center", fontsize=7.5)
        ax3.set_xlabel("Angle of Attack $\\alpha$ (deg)")
        ax3.set_ylabel("Total Balance Drag $C_{D,\\mathrm{total}}$")
        ax3.set_title("160 mm Endplate Tare Share (% of Total $C_D$)")
        ax3.grid(True, axis="y", alpha=0.3)
        ax3.legend(fontsize=7.5)
        fig.suptitle("Phase 4 Option B Wind Tunnel (300x300 mm) vs Option A Free-Air Baseline ($U_\\infty=25$ m/s)", fontsize=12, fontweight="bold")
        fig.tight_layout()
        fig.savefig(os.path.join(charts_dir, "09_Phase4_OptionA_vs_OptionB_Polar_and_Tare.png"), dpi=180)
        plt.close(fig)

    # 10. Option B Re Sweep + 3-Level GCI + Spanwise Corner Separation Progression
    fig, (g1, g2, g3) = plt.subplots(1, 3, figsize=(15.5, 4.7), dpi=180)
    re_sub = sorted([r for r in optb_runs if r["mode"] == "kw-sst-gpu" and not r["unsteady"] and abs(r["alpha_deg"] - 14.0) < 0.1 and "Coarse" not in r["case_tag"] and "Fine" not in r["case_tag"]], key=lambda x: x["u_inf"])
    if re_sub:
        us = [r["u_inf"] for r in re_sub]
        g1.plot(us, [r["cl_wing"] for r in re_sub], "-s", color="#1f77b4", lw=2, ms=6.5, label="$C_{L,\\mathrm{wing}}$")
        g1.plot(us, [r["cl_total"] for r in re_sub], "--D", color="#d62728", lw=1.8, ms=5.5, label="$C_{L,\\mathrm{total}}$")
        g1.set_xticks([15, 20, 25])
        g1.set_xlabel("Tunnel Speed $U_\\infty$ (m/s)")
        g1.set_ylabel("$C_L$ at $\\alpha = 14^\\circ$")
        g1.set_title("Option B Reynolds Sweep ($14^\\circ$)")
        g1.grid(True, alpha=0.3)
        g1.legend(fontsize=8)

    gci_pts = sorted([r for r in optb_runs if abs(r["alpha_deg"] - 14.0) < 0.1 and r["u_inf"] == 25.0 and r["mode"] == "kw-sst-gpu" and not r["unsteady"] and ("Coarse" in r["case_tag"] or "Fine" in r["case_tag"] or r["subfolder"] == "results_polar")], key=lambda x: x["wall_faces"])
    if gci_pts:
        lbls = [f"{r['wall_faces']//1000}k wf" for r in gci_pts]
        g2.plot(lbls, [r["cl_wing"] for r in gci_pts], "-o", color="#2ca02c", lw=2, ms=7, label="$C_{L,\\mathrm{wing}}$")
        for i, rv in enumerate(gci_pts):
            g2.annotate(f"{rv['cl_wing']:.4f}", (i, rv["cl_wing"]), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
        g2.set_ylim(1.05, 1.50)
        g2.set_ylabel("$C_L$ at $14^\\circ$")
        g2.set_title("Option B GCI (359k / 576k / 835k Cells)")
        g2.grid(True, alpha=0.3)

    if optb_pol:
        sp_a = [r["alpha_deg"] for r in optb_pol if r["sep_midspan"] is not None]
        if sp_a:
            sub_s = [r for r in optb_pol if r["sep_midspan"] is not None]
            g3.plot(sp_a, [r["sep_midspan"] * 100.0 for r in sub_s], "-o", color="#1f77b4", lw=1.8, label="Midspan ($X \\leq 25$ mm)")
            g3.plot(sp_a, [r["sep_midwing"] * 100.0 for r in sub_s], "--s", color="#2ca02c", lw=1.8, label="Mid-Wing ($35\\mathrm{-}65$ mm)")
            g3.plot(sp_a, [r["sep_corner"] * 100.0 for r in sub_s], "-^", color="#d62728", lw=2.0, label="Endplate Corner ($80\\mathrm{-}100$ mm)")
            g3.set_xlabel("Angle of Attack $\\alpha$ (deg)")
            g3.set_ylabel("Separated Suction Chord (%c)")
            g3.set_title("Spanwise Endplate Corner Stall Growth")
            g3.grid(True, alpha=0.3)
            g3.legend(fontsize=7.2)
    fig.tight_layout()
    fig.savefig(os.path.join(charts_dir, "10_Phase4_OptionB_Re_GCI_and_Corner_Sep.png"), dpi=180)
    plt.close(fig)

    # 11. Option B 14-Tap Cp & Spanwise Near-Wall Velocity Ratio U(0.5mm)/Ue
    p4_bls = {}
    for fp in sorted(glob.glob(os.path.join(p4_post_dir, "bl_taps_*.json"))):
        cname = os.path.basename(fp).replace("bl_taps_", "").replace(".json", "")
        with open(fp, "r", encoding="utf-8") as jf:
            p4_bls[cname] = json.load(jf)
    if p4_bls:
        fig, (b1, b2) = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=180)
        for key, lbl, col, fmt in [
            ("OptB_U25_A0", "OptB Steady 0 deg", "#7f7f7f", "--o"),
            ("OptB_U25_A12", "OptB Steady 12 deg", "#1f77b4", "-s"),
            ("OptB_U25_A14", "OptB Steady 14 deg", "#2ca02c", "-^"),
            ("OptB_TransSST_U25_A14", "OptB Trans-SST 14 deg", "#d62728", "-D"),
        ]:
            d = p4_bls.get(key)
            if not d:
                continue
            taps = d.get("taps_cp", [])
            up = sorted([t for t in taps if t["surface"] == "upper"], key=lambda x: x["x/c"])
            lo = sorted([t for t in taps if t["surface"] == "lower"], key=lambda x: x["x/c"])
            if up:
                b1.plot([t["x/c"] for t in up], [t["cp"] for t in up], fmt, color=col, lw=1.8, ms=5, label=f"{lbl} (Upper)")
            if lo:
                b1.plot([t["x/c"] for t in lo], [t["cp"] for t in lo], ":", color=col, lw=1.2, alpha=0.6)
        b1.invert_yaxis()
        b1.set_xlabel("Chordwise Position $x/c$")
        b1.set_ylabel("Pressure Coefficient $C_p$ (inverted)")
        b1.set_title("Option B Tunnel 14-Tap $C_p$ Targets (Case A Baseline)")
        b1.grid(True, alpha=0.3)
        b1.legend(fontsize=7.2)

        d14 = p4_bls.get("OptB_U25_A14")
        if d14 and d14.get("bl_by_span"):
            for skey, slbl, col, fmt in [
                ("x=0.00mm", "Midspan (X=0 mm)", "#1f77b4", "-o"),
                ("x=50.00mm", "Mid-Wing (X=50 mm)", "#2ca02c", "-s"),
                ("x=95.00mm", "Near Endplate (X=95 mm)", "#d62728", "-^"),
            ]:
                sdict = d14["bl_by_span"].get(skey, {})
                xs = sorted([float(k.split("=")[1]) for k in sdict])
                u05 = [sdict[f"x/c={x:.2f}"].get("u_at_0p5mm_over_uedge", 0.0) for x in xs]
                if xs:
                    b2.plot(xs, u05, fmt, color=col, lw=2.0, ms=6, label=slbl)
        b2.set_xlabel("Chordwise Station $x/c$")
        b2.set_ylabel("Near-Wall Velocity Ratio $U(0.5\\,\\mathrm{mm})/U_e$")
        b2.set_title("Option B Spanwise BL Decay Toward Endplate ($\\alpha=14^\\circ$)")
        b2.grid(True, alpha=0.3)
        b2.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(charts_dir, "11_Phase4_OptionB_Cp_Taps_and_Wake_BL.png"), dpi=180)
        plt.close(fig)

    # 12. Predicted Wind Tunnel Rig Polars (Wing + Endplate) for Cases A, B, C, D
    p4_val_json = os.path.join(p4_post_dir, "phase4_validation_metrics.json")
    if os.path.isfile(p4_val_json):
        with open(p4_val_json, "r", encoding="utf-8") as f:
            preds = json.load(f).get("rig_predictions", [])
        if preds:
            fig, (p1, p2) = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=180)
            al_p = [r["alpha_deg"] for r in preds]
            p1.plot(al_p, [r["OptB_CaseA_CLt"] for r in preds], "--o", color="#444444", lw=2, ms=6, label="Case A (Option B CFD Baseline)")
            p2.plot(al_p, [r["OptB_CaseA_CDt"] for r in preds], "--o", color="#444444", lw=2, ms=6, label="Case A (Option B CFD Total)")
            for fam, lbl, col, fmt in [
                ("CaseB", "Case B (Delta VG Rig Pred.)", "#1f77b4", "-s"),
                ("CaseC", "Case C (Serrated VG Rig Pred.)", "#2ca02c", "-^"),
                ("CaseD", "Case D (Hybrid+Slot VG Rig Pred.)", "#d62728", "-D"),
            ]:
                if all(f"{fam}_Pred_CLt" in r for r in preds):
                    p1.plot(al_p, [r[f"{fam}_Pred_CLt"] for r in preds], fmt, color=col, lw=2, ms=6, label=lbl)
                    p2.plot(al_p, [r[f"{fam}_Pred_CDt"] for r in preds], fmt, color=col, lw=2, ms=6, label=lbl)
            p1.set_xlabel("Tunnel Geometric Angle $\\alpha$ (deg)")
            p1.set_ylabel("Predicted Rig Balance $C_{L,\\mathrm{total}}$")
            p1.set_title("Expected Wind Tunnel Force-Balance Lift Polar (w/ Endplate)")
            p1.grid(True, alpha=0.3)
            p1.legend(fontsize=7.5, loc="lower right")
            p2.set_xlabel("Tunnel Geometric Angle $\\alpha$ (deg)")
            p2.set_ylabel("Predicted Rig Balance $C_{D,\\mathrm{total}}$")
            p2.set_title("Expected Wind Tunnel Total Drag Polar (Wing + 160 mm Endplate)")
            p2.grid(True, alpha=0.3)
            p2.legend(fontsize=7.5, loc="upper left")
            fig.tight_layout()
            fig.savefig(os.path.join(charts_dir, "12_Phase4_WindTunnel_Prediction_Cases_ABCD.png"), dpi=180)
            plt.close(fig)

    # Frame-by-frame Option A vs Option B sweep animation
    if optb_pol and p2_opta:
        frame_tmp = os.path.join(TMP_DIR, "p4_anim_frames")
        os.makedirs(frame_tmp, exist_ok=True)
        al_a = [r["alpha_deg"] for r in p2_opta]
        cl_a = [r["cl_tail_mean"] for r in p2_opta]
        al_b = [r["alpha_deg"] for r in optb_pol]
        cl_b = [r["cl_wing"] for r in optb_pol]
        cd_b_tot = [r["cd_total"] for r in optb_pol]
        cd_b_w = [r["cd_wing"] for r in optb_pol]
        frames = []
        for idx, rb in enumerate(optb_pol):
            ffig, (fa1, fa2) = plt.subplots(1, 2, figsize=(11.5, 4.5), dpi=130)
            fa1.plot(al_a, cl_a, "--o", color="#666666", lw=1.6, ms=5, label="Option A Free-Air")
            fa1.plot(al_b[: idx + 1], cl_b[: idx + 1], "-s", color="#1f77b4", lw=2.2, ms=6.5, label="Option B Tunnel Wing")
            fa1.plot([al_b[idx]], [cl_b[idx]], "o", color="crimson", ms=10)
            fa1.set_xlim(-1, 19)
            fa1.set_ylim(0.2, 1.50)
            fa1.set_xlabel("Angle of Attack $\\alpha$ (deg)")
            fa1.set_ylabel("$C_L$")
            fa1.set_title(f"Option B Tunnel Lift at $\\alpha={rb['alpha_deg']:.0f}^\\circ$ ($C_L={rb['cl_wing']:.3f}$)")
            fa1.grid(True, alpha=0.3)
            fa1.legend(fontsize=8)

            fa2.bar(al_b[: idx + 1], cd_b_w[: idx + 1], width=1.6, color="#1f77b4", label="Wing $C_D$")
            fa2.bar(al_b[: idx + 1], [t - w for t, w in zip(cd_b_tot[: idx + 1], cd_b_w[: idx + 1])], bottom=cd_b_w[: idx + 1], width=1.6, color="#ff7f0e", label="Endplate Tare")
            fa2.set_xlim(-2, 20)
            fa2.set_ylim(0, 0.25)
            fa2.set_xlabel("Angle of Attack $\\alpha$ (deg)")
            fa2.set_ylabel("Total Drag $C_D$")
            fa2.set_title(f"Wing={rb['cd_wing']:.4f} + Endplate={rb['cd_endplate_tare']:.4f} ({rb['tare_share_pct']:.0f}% tare)")
            fa2.grid(True, alpha=0.3)
            fa2.legend(fontsize=8)
            ffig.suptitle("Phase 4 Option B 300x300 mm Wind Tunnel Sweep (Case A, 25 m/s)", fontweight="bold")
            ffig.tight_layout()
            fp = os.path.join(frame_tmp, f"frame_{idx:02d}_A{int(rb['alpha_deg'])}.png")
            ffig.savefig(fp, dpi=130)
            plt.close(ffig)
            frames.append(fp)
        save_mp4_or_gif(frames, os.path.join(anim_dir, "Phase4_OptionB_Tunnel_Polar_Sweep_0_to_18deg"), fps=1.2)


def main():
    p = argparse.ArgumentParser(description="Build Project_Results_Archive on D:")
    p.add_argument("--phase3", action="store_true", help="Include Phase 3 comparison outputs once generated")
    p.add_argument("--phase4", action="store_true", help="Include Phase 4 Option B wind tunnel outputs once generated")
    args = p.parse_args()

    arc = os.path.join(PROJ_ROOT, "Project_Results_Archive")
    data_dir = os.path.join(arc, "00_Master_Index_and_Data")
    charts_dir = os.path.join(data_dir, "Executive_Results_Charts")
    anim_dir = os.path.join(arc, "03_Animations_and_Recordings")
    os.makedirs(charts_dir, exist_ok=True)
    os.makedirs(anim_dir, exist_ok=True)

    rows = load_all_summaries(os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline"), "Phase2_Baseline")
    if (args.phase3 or args.phase4) and os.path.isdir(os.path.join(PROJ_ROOT, "CFD_Runs", "Phase3_PassiveControl")):
        rows.extend(load_all_summaries(os.path.join(PROJ_ROOT, "CFD_Runs", "Phase3_PassiveControl"), "Phase3_PassiveControl"))
    if args.phase4 and os.path.isdir(os.path.join(PROJ_ROOT, "CFD_Runs", "Phase4_WindTunnel")):
        rows.extend(load_all_summaries(os.path.join(PROJ_ROOT, "CFD_Runs", "Phase4_WindTunnel"), "Phase4_WindTunnel"))

    write_master_csv(rows, os.path.join(data_dir, "Master_CFD_Summary.csv"))
    bl_records = export_bl_taps_csv(
        os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline", "postproc"),
        os.path.join(data_dir, "Baseline_BL_and_PressureTaps.csv"),
    )
    build_phase2_charts(rows, bl_records, charts_dir, anim_dir)
    if args.phase3 or args.phase4:
        export_bl_taps_csv(
            os.path.join(PROJ_ROOT, "CFD_Runs", "Phase3_PassiveControl", "postproc"),
            os.path.join(data_dir, "Phase3_BL_and_PressureTaps.csv"),
        )
        build_phase3_charts(rows, os.path.join(PROJ_ROOT, "CFD_Runs", "Phase3_PassiveControl", "postproc"), charts_dir)
    if args.phase4:
        export_bl_taps_csv(
            os.path.join(PROJ_ROOT, "CFD_Runs", "Phase4_WindTunnel", "postproc"),
            os.path.join(data_dir, "Phase4_BL_and_PressureTaps.csv"),
        )
        build_phase4_charts(rows, os.path.join(PROJ_ROOT, "CFD_Runs", "Phase4_WindTunnel", "postproc"), charts_dir, anim_dir)
    print(f"[Archive Done] Indexed {len(rows)} simulation runs -> {data_dir}")


if __name__ == "__main__":
    main()
