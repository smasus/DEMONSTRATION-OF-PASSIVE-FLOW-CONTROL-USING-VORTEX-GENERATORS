"""
Export complete end-of-simulation official ANSYS Fluent & CFD-Post reports
for all converged runs across Phase 2, Phase 3, and Phase 4.

Outputs are written strictly on D:\ under:
  Project_Results_Archive\01_ANSYS_Official_Reports\
    - Fluent_Simulation_Reports\*_Fluent_Final_Report.txt  (all 84 runs)
    - CFDPost_Validation_Reports\*.htm (+ _files\ images)   (25 milestone cases)
    - 00_Reports_Index.csv / 00_Reports_Index.md
"""

import argparse
import csv
import glob
import math
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
CFD_RUNS = os.path.join(ROOT, "CFD_Runs")
ARCHIVE_DIR = os.path.join(ROOT, "Project_Results_Archive", "01_ANSYS_Official_Reports")
FLUENT_REP_DIR = os.path.join(ARCHIVE_DIR, "Fluent_Simulation_Reports")
CFDPOST_REP_DIR = os.path.join(ARCHIVE_DIR, "CFDPost_Validation_Reports")
INDEX_CSV = os.path.join(ARCHIVE_DIR, "00_Reports_Index.csv")
INDEX_MD = os.path.join(ARCHIVE_DIR, "00_Reports_Index.md")
TMP_DIR = os.path.join(ROOT, "_tmp")
WORK_DIR = os.path.join(TMP_DIR, "rep_work")
CFDPOST_EXE = r"D:\ANSYS\ANSYS Inc\ANSYS Student\v261\CFD-Post\bin\cfdpost.exe"

sys.path.insert(0, os.path.join(ROOT, "CFD_Prep"))
import fluent_post_utils as fpu  # noqa: E402


CFDPOST_MILESTONES = {
    # Phase 2 Baseline (7)
    "P2_3D_OptA_kwSST_U25_A0",
    "P2_3D_OptA_kwSST_U25_A12",
    "P2_3D_OptA_kwSST_U25_A14_Fine",
    "P2_3D_OptA_kwSST_U25_A18",
    "P2_3D_OptA_TransSST_U25_A14",
    "P2_3D_OptA_URANS_U25_A16",
    "P2_OptB_Tunnel_kwSST_U25_A0",
    # Phase 3 Passive Control (10)
    "P3_CaseB_DeltaVG_kwSST_U25_A12",
    "P3_CaseB_DeltaVG_kwSST_U25_A14",
    "P3_CaseB_DeltaVG_URANS_U25_A16",
    "P3_CaseC_SerratedVG_kwSST_U25_A14",
    "P3_CaseC_SerratedVG_TransSST_U25_A14",
    "P3_CaseD_Hybrid_kwSST_U25_A12",
    "P3_CaseD_Hybrid_kwSST_U25_A14_Fine",
    "P3_CaseD_Hybrid_kwSST_U25_A18",
    "P3_CaseD_Hybrid_TransSST_U25_A14",
    "P3_CaseD_Hybrid_URANS_U25_A16",
    # Phase 4 Option B Wind Tunnel (8)
    "P4_OptB_Tunnel_kwSST_U25_A4",
    "P4_OptB_Tunnel_kwSST_U25_A12",
    "P4_OptB_Tunnel_kwSST_U25_A14",
    "P4_OptB_Tunnel_kwSST_U25_A14_Fine",
    "P4_OptB_Tunnel_kwSST_U25_A16",
    "P4_OptB_Tunnel_kwSST_U25_A18",
    "P4_OptB_Tunnel_TransSST_U25_A14",
    "P4_OptB_Tunnel_URANS_U25_A16",
}


def wait_for_ansys_exit(timeout_s=60):
    """Ensure Student single-session license is released between Fluent sessions."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process -Name 'fl2610','fl_mpi2610','cx2610','fluent' -ErrorAction SilentlyContinue | Measure-Object | Select-Object -ExpandProperty Count"],
            capture_output=True, text=True
        )
        try:
            cnt = int((res.stdout or "0").strip().splitlines()[-1])
        except Exception:
            cnt = 0
        if cnt == 0:
            time.sleep(2.0)
            return
        time.sleep(2.0)


def parse_case_metadata(rel_dir, stem):
    """Map directory + file stem cleanly into standardized Phase/ID metadata."""
    norm = rel_dir.replace("\\", "/")
    m_u = re.search(r"_U(\d+)_", stem)
    m_a = re.search(r"_A(\d+)", stem)
    u_ms = int(m_u.group(1)) if m_u else 25
    alpha = int(m_a.group(1)) if m_a else 0

    if "urans" in stem.lower():
        model = "URANS"
        model_full = "k-omega SST URANS (Transient)"
    elif "transition-sst" in stem.lower():
        model = "TransSST"
        model_full = "Transition SST (4-eqn Gamma-ReTheta)"
    else:
        model = "kwSST"
        model_full = "k-omega SST (Steady RANS)"

    suffix = ""
    if "Coarse" in stem:
        suffix = "_Coarse"
    elif "Fine" in stem:
        suffix = "_Fine"
    elif "Medium" in stem and "results_3d_gci" in norm:
        suffix = "_Med"

    if norm == "Phase2_Baseline/results_2d":
        phase_group = "2d"
        phase_label = "Phase 2 (2D Baseline)"
        domain_type = "OptionA_2D"
        config_label = "Smooth NACA 4412 (2D)"
        rep_id = f"P2_2D_OptA_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 2
    elif norm in ("Phase2_Baseline/results_3d_polar", "Phase2_Baseline/results_3d_gci"):
        phase_group = "p2_3d"
        phase_label = "Phase 2 (3D Smooth Baseline)"
        domain_type = "OptionA_3D"
        config_label = "Smooth NACA 4412 (3D)"
        rep_id = f"P2_3D_OptA_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 3
    elif norm == "Phase2_Baseline/results_optb":
        phase_group = "p2_3d"
        phase_label = "Phase 2 (Option B Reference A0)"
        domain_type = "OptionB_3D"
        config_label = "Option B Wind Tunnel (A0)"
        rep_id = f"P2_OptB_Tunnel_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 3
    elif norm == "Phase3_PassiveControl/results_caseb":
        phase_group = "p3_b"
        phase_label = "Phase 3 (Case B Delta VGs)"
        domain_type = "OptionA_3D"
        config_label = "Case B - Delta VGs"
        rep_id = f"P3_CaseB_DeltaVG_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 3
    elif norm == "Phase3_PassiveControl/results_casec":
        phase_group = "p3_c"
        phase_label = "Phase 3 (Case C Serrated VGs)"
        domain_type = "OptionA_3D"
        config_label = "Case C - Serrated VGs"
        rep_id = f"P3_CaseC_SerratedVG_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 3
    elif norm in ("Phase3_PassiveControl/results_cased", "Phase3_PassiveControl/results_gci"):
        phase_group = "p3_d"
        phase_label = "Phase 3 (Case D Hybrid VG+Slot)"
        domain_type = "OptionA_3D"
        config_label = "Case D - Hybrid VG + Leading Slot"
        rep_id = f"P3_CaseD_Hybrid_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 3
    elif norm.startswith("Phase4_WindTunnel"):
        phase_group = "p4"
        phase_label = "Phase 4 (Option B 300x300 Wind Tunnel)"
        domain_type = "OptionB_3D"
        config_label = "Option B Wind Tunnel + Ø160 Endplate"
        rep_id = f"P4_OptB_Tunnel_{model}_U{u_ms}_A{alpha}{suffix}"
        dim = 3
    else:
        raise ValueError(f"Unmapped directory: {rel_dir} / {stem}")

    return {
        "report_id": rep_id,
        "phase_group": phase_group,
        "phase_label": phase_label,
        "domain_type": domain_type,
        "config_label": config_label,
        "model": model,
        "model_full": model_full,
        "u_ms": u_ms,
        "alpha": alpha,
        "dim": dim,
        "mesh_tier": suffix.strip("_") or "Med",
    }


def discover_all_cases():
    """Find every .cas.h5 + .dat.h5 converged checkpoint across CFD_Runs."""
    cases = []
    for dat_path in sorted(glob.glob(os.path.join(CFD_RUNS, "**", "*.dat.h5"), recursive=True)):
        stem = os.path.basename(dat_path)[:-len(".dat.h5")]
        cas_path = os.path.join(os.path.dirname(dat_path), stem + ".cas.h5")
        if not os.path.exists(cas_path):
            continue
        out_path = os.path.join(os.path.dirname(dat_path), stem + "_forces.out")
        rel_dir = os.path.relpath(os.path.dirname(dat_path), CFD_RUNS)
        meta = parse_case_metadata(rel_dir, stem)
        meta.update({
            "stem": stem,
            "cas_path": cas_path,
            "dat_path": dat_path,
            "out_path": out_path if os.path.exists(out_path) else "",
        })
        cases.append(meta)
    return cases


def clean_legacy_reports():
    """Remove old setup-only Fluent summaries and minimal GenericReport HTML stubs."""
    os.makedirs(FLUENT_REP_DIR, exist_ok=True)
    os.makedirs(CFDPOST_REP_DIR, exist_ok=True)
    for fn in glob.glob(os.path.join(FLUENT_REP_DIR, "*_Fluent_Summary.txt")):
        os.remove(fn)
    for item in os.listdir(CFDPOST_REP_DIR):
        p = os.path.join(CFDPOST_REP_DIR, item)
        # Keep new phase-prefixed files only when overwrite/clean explicitly replaces legacy ones
        if os.path.isdir(p) and not item.startswith(("P2_", "P3_", "P4_")):
            shutil.rmtree(p, ignore_errors=True)
        elif os.path.isfile(p) and item.endswith(".htm") and not item.startswith(("P2_", "P3_", "P4_")):
            os.remove(p)


def read_text_safe(path):
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    return ""


def read_out_tail(out_path, n=8):
    if not out_path or not os.path.exists(out_path):
        return ("N/A", [])
    with open(out_path, "r", encoding="utf-8", errors="replace") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    header = [ln for ln in lines[:5] if not ln[0].isdigit()]
    data = [ln for ln in lines if ln and (ln[0].isdigit() or ln[0] == "-")]
    total_iters = data[-1].split()[0] if data else "0"
    tail_block = header[-1:] + data[-n:] if data else lines[-n:]
    return (total_iters, tail_block)


def load_index_csv():
    rows = {}
    if os.path.exists(INDEX_CSV):
        with open(INDEX_CSV, "r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                rows[row["report_id"]] = row
    return rows


def save_index_csv(rows_dict):
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    fieldnames = [
        "report_id", "phase_label", "domain_type", "config_label", "model_full",
        "u_ms", "alpha", "mesh_tier", "dim", "cells_or_area_info",
        "cl", "cd", "ld_ratio", "cm", "cl_total", "cd_total", "cm_total",
        "lift_force_n", "drag_force_n", "mass_imbalance_kgs",
        "yplus_avg", "yplus_max", "wall_shear_avg_pa", "wetted_area_m2",
        "vmax_ms", "pmin_pa", "pmax_pa", "monitor_last_step",
        "wall_zones", "flow_zones", "cas_path",
        "fluent_report_file", "cfdpost_report_file",
    ]
    ordered = [rows_dict[k] for k in sorted(rows_dict.keys())]
    with open(INDEX_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for r in ordered:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def export_fluent_reports(cases, args):
    """Run persistent 2D / 3D Fluent sessions to write full post-solve reports."""
    os.makedirs(FLUENT_REP_DIR, exist_ok=True)
    os.makedirs(WORK_DIR, exist_ok=True)
    rows_dict = load_index_csv()

    # Select pending runs
    target_cases = []
    for c in cases:
        rep_path = os.path.join(FLUENT_REP_DIR, f"{c['report_id']}_Fluent_Final_Report.txt")
        if args.skip_existing and os.path.exists(rep_path) and c["report_id"] in rows_dict:
            continue
        target_cases.append(c)

    if not target_cases:
        print("[Fluent] All selected Fluent final reports already exist.", flush=True)
        return

    os.makedirs(TMP_DIR, exist_ok=True)
    os.chdir(TMP_DIR)
    fpu.redirect_temp_to_d()
    fpu.ensure_pyfluent_path()
    import ansys.fluent.core as pyfluent

    # Split into 2D session and 3D batches (<= 22 runs per session to keep memory fresh)
    cases_2d = [c for c in target_cases if c["dim"] == 2]
    cases_3d = [c for c in target_cases if c["dim"] == 3]
    batches = []
    if cases_2d:
        batches.append((2, cases_2d))
    chunk = 22
    for i in range(0, len(cases_3d), chunk):
        batches.append((3, cases_3d[i:i + chunk]))

    for b_idx, (dim, batch) in enumerate(batches, 1):
        wait_for_ansys_exit()
        print(f"\n[Fluent Batch {b_idx}/{len(batches)}] Launching {dim}D session for {len(batch)} runs...", flush=True)
        solver = fpu.launch_fluent_safe(pyfluent, precision="double", processor_count=4, dimension=dim)
        try:
            for idx, c in enumerate(batch, 1):
                t0 = time.time()
                rid = c["report_id"]
                cas = c["cas_path"]
                print(f"  [{idx}/{len(batch)}] {rid} ...", end=" ", flush=True)

                solver.settings.file.read_case_data(file_name=cas)
                rep = solver.settings.results.report
                rdefs = solver.settings.solution.report_definitions
                rkeys = list(rdefs.keys()) if hasattr(rdefs, "keys") else []
                bcs = solver.settings.setup.boundary_conditions

                # Discover boundary zones accurately
                all_walls = list(bcs.wall.keys()) if hasattr(bcs, "wall") else []
                aero_walls = [w for w in all_walls if any(k in w for k in ("airfoil", "vg", "slot"))]
                if not aero_walls:
                    aero_walls = [w for w in all_walls if "tunnel" not in w]
                inlets = (list(bcs.velocity_inlet.keys()) if hasattr(bcs, "velocity_inlet") else []) + \
                         (list(bcs.mass_flow_inlet.keys()) if hasattr(bcs, "mass_flow_inlet") else [])
                outlets = list(bcs.pressure_outlet.keys()) if hasattr(bcs, "pressure_outlet") else []
                flow_zones = sorted(set(inlets + outlets))

                # Determine force/moment vectors from saved report definitions (exact match!)
                rad = math.radians(c["alpha"])
                if c["domain_type"] == "OptionB_3D":
                    lift_vec_def = [0.0, 0.0, 1.0]
                    drag_vec_def = [0.0, 1.0, 0.0]
                    mom_center_def = [0.0, 0.03, 0.004125]
                elif dim == 2:
                    lift_vec_def = [-math.sin(rad), math.cos(rad)]
                    drag_vec_def = [math.cos(rad), math.sin(rad)]
                    mom_center_def = [0.03, 0.004125, 0.0]
                else:
                    lift_vec_def = [0.0, -math.sin(rad), math.cos(rad)]
                    drag_vec_def = [0.0, math.cos(rad), math.sin(rad)]
                    mom_center_def = [0.0, 0.03, 0.004125]

                if "cl-mon" in rkeys:
                    st_cl = rdefs["cl-mon"].get_state()
                    lift_zones = st_cl.get("zones") or aero_walls
                    lift_vec = st_cl.get("force_vector") or lift_vec_def
                else:
                    lift_zones, lift_vec = aero_walls, lift_vec_def

                if "cd-mon" in rkeys:
                    st_cd = rdefs["cd-mon"].get_state()
                    drag_zones = st_cd.get("zones") or lift_zones
                    drag_vec = st_cd.get("force_vector") or drag_vec_def
                else:
                    drag_zones, drag_vec = lift_zones, drag_vec_def

                if "cm-mon" in rkeys:
                    st_cm = rdefs["cm-mon"].get_state()
                    mom_zones = st_cm.get("zones") or lift_zones
                    mc = st_cm.get("mom_center") or mom_center_def
                    if len(mc) == 2:
                        mc = [mc[0], mc[1], 0.0]
                    mom_center = mc
                    mom_axis = st_cm.get("mom_axis") or ([0.0, 0.0, 1.0] if dim == 2 else [1.0, 0.0, 0.0])
                else:
                    mom_zones, mom_center = lift_zones, mom_center_def
                    mom_axis = [0.0, 0.0, 1.0] if dim == 2 else [1.0, 0.0, 0.0]

                # Programmatic queries for headline numbers
                f_lift = rep.get_forces(wall_zones=lift_zones, direction_vector=lift_vec)
                f_drag = rep.get_forces(wall_zones=drag_zones, direction_vector=drag_vec)
                cl_val = float(f_lift["net-along-direction"]["net-total-force-coeff-along-direction"])
                cd_val = float(f_drag["net-along-direction"]["net-total-force-coeff-along-direction"])
                lift_n = float(f_lift["net-along-direction"]["net-total-force-along-direction"])
                drag_n = float(f_drag["net-along-direction"]["net-total-force-along-direction"])
                ld_val = cl_val / cd_val if abs(cd_val) > 1e-9 else 0.0

                cl_tot_val = cd_tot_val = cm_tot_val = ""
                if "cl-total-mon" in rkeys:
                    st_clt = rdefs["cl-total-mon"].get_state()
                    flt = rep.get_forces(wall_zones=st_clt["zones"], direction_vector=st_clt["force_vector"])
                    cl_tot_val = f"{float(flt['net-along-direction']['net-total-force-coeff-along-direction']):.6f}"
                if "cd-total-mon" in rkeys:
                    st_cdt = rdefs["cd-total-mon"].get_state()
                    fdt = rep.get_forces(wall_zones=st_cdt["zones"], direction_vector=st_cdt["force_vector"])
                    cd_tot_val = f"{float(fdt['net-along-direction']['net-total-force-coeff-along-direction']):.6f}"

                mflow = rep.fluxes.get_mass_flow(zones=flow_zones) if flow_zones else {}
                mass_imb = float(mflow.get("Net", 0.0))

                yplus_avg_d = rep.surface_integrals.get_area_weighted_avg(surface_names=lift_zones, report_of="y-plus")
                yplus_max_d = rep.surface_integrals.get_facet_max(surface_names=lift_zones, report_of="y-plus")
                shear_d = rep.surface_integrals.get_area_weighted_avg(surface_names=lift_zones, report_of="wall-shear")
                area_d = rep.surface_integrals.get_area(surface_names=lift_zones)

                key_net = "Net" if "Net" in yplus_avg_d else lift_zones[0]
                yp_avg = float(yplus_avg_d.get(key_net, 0.0))
                yp_max = float(yplus_max_d.get(key_net, 0.0))
                sh_avg = float(shear_d.get(key_net, 0.0))
                area_tot = float(area_d.get(key_net, 0.0))

                # Volume max velocity & pressure range
                cell_zones = list(solver.settings.setup.cell_zone_conditions.fluid.keys()) if hasattr(solver.settings.setup.cell_zone_conditions, "fluid") else []
                vmax = pmin = pmax = 0.0
                if cell_zones:
                    vmax_d = rep.volume_integrals.get_maximum(cell_zones=cell_zones, cell_function="velocity-magnitude")
                    pmin_d = rep.volume_integrals.get_minimum(cell_zones=cell_zones, cell_function="pressure")
                    pmax_d = rep.volume_integrals.get_maximum(cell_zones=cell_zones, cell_function="pressure")
                    zk = "Net" if "Net" in vmax_d else cell_zones[0]
                    vmax = float(vmax_d[zk])
                    pmin = float(pmin_d[zk])
                    pmax = float(pmax_d[zk])

                # Write temporary ANSYS Fluent text report snippets (append_data=False)
                for fn in glob.glob(os.path.join(WORK_DIR, "*.txt")):
                    os.remove(fn)

                p_fl = os.path.join(WORK_DIR, "01_forces_lift.txt")
                p_fd = os.path.join(WORK_DIR, "02_forces_drag.txt")
                p_fm = os.path.join(WORK_DIR, "03_moments.txt")
                p_fx = os.path.join(WORK_DIR, "04_fluxes.txt")
                p_yp = os.path.join(WORK_DIR, "05a_yplus_avg.txt")
                p_ym = os.path.join(WORK_DIR, "05b_yplus_max.txt")
                p_sh = os.path.join(WORK_DIR, "05c_wall_shear.txt")
                p_ar = os.path.join(WORK_DIR, "05d_area.txt")
                p_sum = os.path.join(WORK_DIR, "07_summary.txt")

                rep.forces(option="forces", wall_zones=lift_zones, direction_vector=lift_vec, write_to_file=True, append_data=False, file_name=p_fl)
                rep.forces(option="forces", wall_zones=drag_zones, direction_vector=drag_vec, write_to_file=True, append_data=False, file_name=p_fd)
                mom_dir = [0.0, 0.0, 1.0] if dim == 2 else mom_axis
                rep.forces(option="moments", wall_zones=mom_zones, direction_vector=mom_dir, momentum_axis=mom_axis, momentum_center=mom_center, write_to_file=True, append_data=False, file_name=p_fm)

                p_fmtot = ""
                if "cm-total-mon" in rkeys:
                    st_cmt = rdefs["cm-total-mon"].get_state()
                    p_fmtot = os.path.join(WORK_DIR, "03b_moments_total.txt")
                    rep.forces(option="moments", wall_zones=st_cmt["zones"], direction_vector=mom_dir, momentum_axis=mom_axis, momentum_center=mom_center, write_to_file=True, append_data=False, file_name=p_fmtot)

                if flow_zones:
                    rep.fluxes.mass_flow(zones=flow_zones, write_to_file=True, append_data=False, file_name=p_fx)
                rep.surface_integrals.area_weighted_avg(surface_names=lift_zones, report_of="y-plus", write_to_file=True, append_data=False, file_name=p_yp)
                rep.surface_integrals.facet_max(surface_names=lift_zones, report_of="y-plus", write_to_file=True, append_data=False, file_name=p_ym)
                rep.surface_integrals.area_weighted_avg(surface_names=lift_zones, report_of="wall-shear", write_to_file=True, append_data=False, file_name=p_sh)
                rep.surface_integrals.area(surface_names=lift_zones, write_to_file=True, append_data=False, file_name=p_ar)
                rep.summary(write_to_file=True, file_name=p_sum)

                # Extract CM scalar from p_fm cleanly
                cm_val = 0.0
                mom_txt = read_text_safe(p_fm)
                m_net_cm = re.findall(r"^Net\s+.*", mom_txt, flags=re.M)
                if m_net_cm:
                    toks = m_net_cm[-1].split()
                    try:
                        cm_val = float(toks[-1])
                    except Exception:
                        cm_val = 0.0
                if p_fmtot:
                    mtot_txt = read_text_safe(p_fmtot)
                    m_nt = re.findall(r"^Net\s+.*", mtot_txt, flags=re.M)
                    if m_nt:
                        try:
                            cm_tot_val = f"{float(m_nt[-1].split()[-1]):.6f}"
                        except Exception:
                            pass

                # Parse Ref values, Residual criteria, Monitor tail
                ref_vals = solver.settings.setup.reference_values.get_state()
                res_eqs = solver.settings.solution.monitor.residual.get_state().get("equations", {})
                mon_last_step, mon_tail = read_out_tail(c["out_path"])

                # Assemble Official Complete ANSYS Fluent Post-Solve Report
                rep_file = os.path.join(FLUENT_REP_DIR, f"{rid}_Fluent_Final_Report.txt")
                sep = "=" * 96
                lines = [
                    sep,
                    f"ANSYS FLUENT 2026 R1 - OFFICIAL END-OF-SIMULATION POST-SOLVE REPORT",
                    sep,
                    f"Report ID          : {rid}",
                    f"Phase / Study      : {c['phase_label']}",
                    f"Configuration      : {c['config_label']} ({c['mesh_tier']})",
                    f"Turbulence Model   : {c['model_full']}",
                    f"Flow Conditions    : U_inf = {c['u_ms']} m/s | AoA = {c['alpha']} deg | Dimension = {dim}D",
                    f"Case File (.cas.h5): {c['cas_path']}",
                    f"Data File (.dat.h5): {c['dat_path']}",
                    f"Generated At       : {time.strftime('%Y-%m-%d %H:%M:%S')}",
                    sep,
                    "EXECUTIVE CONVERGED RESULTS SUMMARY",
                    sep,
                    f"  Lift Coefficient (CL)             : {cl_val:+.6f}   (Total Lift Force = {lift_n:+.6f} N)",
                    f"  Drag Coefficient (CD)             : {cd_val:+.6f}   (Total Drag Force = {drag_n:+.6f} N)",
                    f"  Aerodynamic Efficiency (L/D)      : {ld_val:+.4f}",
                    f"  Pitching Moment Coeff (CM)        : {cm_val:+.6f}",
                ]
                if cl_tot_val:
                    lines.extend([
                        f"  Wing+Endplate CL_total            : {float(cl_tot_val):+.6f}",
                        f"  Wing+Endplate CD_total            : {float(cd_tot_val):+.6f}",
                        f"  Wing+Endplate CM_total            : {cm_tot_val}",
                    ])
                lines.extend([
                    f"  Net Mass Flow Imbalance           : {mass_imb:+.6e} kg/s",
                    f"  Boundary Layer Wall y+ (Avg/Max)  : {yp_avg:.4f} / {yp_max:.4f}",
                    f"  Area-Avg Wall Shear Stress        : {sh_avg:.4f} Pa   (Wetted Area = {area_tot:.6e} m^2)",
                    f"  Domain Velocity Max               : {vmax:.3f} m/s",
                    f"  Domain Static Pressure [Min, Max] : [{pmin:.2f}, {pmax:.2f}] Pa",
                    f"  Final Solver Iteration / Step     : {mon_last_step}",
                    "",
                    sep,
                    "SECTION 1: POST-SOLVE AERODYNAMIC FORCES REPORT (LIFT DIRECTION)",
                    sep,
                    read_text_safe(p_fl),
                    "",
                    sep,
                    "SECTION 2: POST-SOLVE AERODYNAMIC FORCES REPORT (DRAG DIRECTION)",
                    sep,
                    read_text_safe(p_fd),
                    "",
                    sep,
                    "SECTION 3: POST-SOLVE PITCHING MOMENT REPORT",
                    sep,
                    mom_txt,
                ])
                if p_fmtot:
                    lines.extend(["", "--- Wing + Endplate Total Moment Report ---", read_text_safe(p_fmtot)])
                lines.extend([
                    "",
                    sep,
                    "SECTION 4: POST-SOLVE MASS CONSERVATION FLUX REPORT",
                    sep,
                    read_text_safe(p_fx),
                    "",
                    sep,
                    "SECTION 5: POST-SOLVE BOUNDARY LAYER y+, WALL SHEAR & WETTED AREA",
                    sep,
                    read_text_safe(p_yp),
                    "",
                    read_text_safe(p_ym),
                    "",
                    read_text_safe(p_sh),
                    "",
                    read_text_safe(p_ar),
                    "",
                    sep,
                    "SECTION 6: REFERENCE VALUES, CONVERGENCE CRITERIA & FINAL MONITOR HISTORY",
                    sep,
                    f"Reference Values: Area={ref_vals.get('area')} m^2 | Length={ref_vals.get('length')} m | Velocity={ref_vals.get('velocity')} m/s | Density={ref_vals.get('density')} kg/m^3 | Viscosity={ref_vals.get('viscosity')} Pa-s",
                    "Residual Convergence Targets:",
                ])
                for eq_name, eq_cfg in res_eqs.items():
                    lines.append(f"  - {eq_name:16s}: criteria = {eq_cfg.get('absolute_criteria')} (monitor={eq_cfg.get('monitor')}, check={eq_cfg.get('check_convergence')})")
                if mon_tail:
                    lines.append(f"\nForce Monitor Tail ({os.path.basename(c['out_path'])}):")
                    lines.extend(["  " + ln for ln in mon_tail])
                lines.extend([
                    "",
                    sep,
                    "SECTION 7: OFFICIAL FLUENT CASE & SOLVER SETUP SUMMARY",
                    sep,
                    read_text_safe(p_sum),
                    "",
                ])
                with open(rep_file, "w", encoding="utf-8") as fh:
                    fh.write("\n".join(lines))

                rows_dict[rid] = {
                    "report_id": rid,
                    "phase_label": c["phase_label"],
                    "domain_type": c["domain_type"],
                    "config_label": c["config_label"],
                    "model_full": c["model_full"],
                    "u_ms": c["u_ms"],
                    "alpha": c["alpha"],
                    "mesh_tier": c["mesh_tier"],
                    "dim": dim,
                    "cells_or_area_info": f"{dim}D",
                    "cl": f"{cl_val:.6f}",
                    "cd": f"{cd_val:.6f}",
                    "ld_ratio": f"{ld_val:.4f}",
                    "cm": f"{cm_val:.6f}",
                    "cl_total": cl_tot_val,
                    "cd_total": cd_tot_val,
                    "cm_total": cm_tot_val,
                    "lift_force_n": f"{lift_n:.6f}",
                    "drag_force_n": f"{drag_n:.6f}",
                    "mass_imbalance_kgs": f"{mass_imb:.4e}",
                    "yplus_avg": f"{yp_avg:.4f}",
                    "yplus_max": f"{yp_max:.4f}",
                    "wall_shear_avg_pa": f"{sh_avg:.4f}",
                    "wetted_area_m2": f"{area_tot:.6e}",
                    "vmax_ms": f"{vmax:.3f}",
                    "pmin_pa": f"{pmin:.2f}",
                    "pmax_pa": f"{pmax:.2f}",
                    "monitor_last_step": mon_last_step,
                    "wall_zones": ",".join(lift_zones),
                    "flow_zones": ",".join(flow_zones),
                    "cas_path": c["cas_path"],
                    "fluent_report_file": f"Fluent_Simulation_Reports/{rid}_Fluent_Final_Report.txt",
                    "cfdpost_report_file": rows_dict.get(rid, {}).get("cfdpost_report_file", ""),
                }
                save_index_csv(rows_dict)
                print(f"CL={cl_val:.4f}, CD={cd_val:.4f}, MassNet={mass_imb:.2e} ({time.time()-t0:.1f}s)", flush=True)
        finally:
            try:
                solver.exit()
            except Exception:
                pass
            wait_for_ansys_exit()


def build_cfdpost_cse(row, htm_out_path, cse_out_path):
    """Create customized CFD-Post .cse script with full post-solve results & contours."""
    rid = row["report_id"]
    cas_fwd = row["cas_path"].replace("\\", "/")
    htm_fwd = htm_out_path.replace("\\", "/")
    is_optb = row["domain_type"] == "OptionB_3D"

    wall_zones = [w for w in row["wall_zones"].split(",") if w]
    wing_walls = [w for w in wall_zones if "endplate" not in w] or ["wall_airfoil"]
    main_wing = "wall_airfoil" if "wall_airfoil" in wing_walls else wing_walls[0]
    all_target_walls = ",".join(wall_zones) if wall_zones else main_wing
    wing_walls_str = ",".join(wing_walls)

    flow_zones = [z for z in row["flow_zones"].split(",") if z]
    if is_optb:
        mass_net_expr = "massFlow()@inlet + massFlow()@outlet"
        mid_x = "0.002 [m]"
        mid_pivot = "0.002, 0.06, 0.005"
        mid_scale = "4.2"
        # Look from -X midspan side so Ø160 endplate acts as backdrop rather than occluding the wing
        iso_pivot = "0.04, 0.03, 0.005"
        iso_quat = "-0.237818, 0.456844, 0.760317, 0.395796"
        iso_scale = "7.0"
        lift_expr = f"force_z()@{main_wing}"
        drag_expr = f"force_y()@{main_wing}"
        mid_wing_contour_name = "/CONTOUR:WingSurfaceOverlay"
    else:
        terms = [f"massFlow()@{z}" for z in flow_zones] or ["massFlow()@inlet", "massFlow()@outlet"]
        mass_net_expr = " + ".join(terms)
        alpha_deg = row["alpha"]
        mid_x = "0.0 [m]"
        mid_pivot = "0.0, 0.08, 0.015"
        mid_scale = "4.5"
        iso_pivot = "0.0, 0.06, 0.01"
        iso_quat = "0.237818, 0.456844, 0.760317, -0.395796"
        iso_scale = "12.0"
        lift_expr = f"force_z()@{main_wing} * cos({alpha_deg} [degree]) - force_y()@{main_wing} * sin({alpha_deg} [degree])"
        drag_expr = f"force_y()@{main_wing} * cos({alpha_deg} [degree]) + force_z()@{main_wing} * sin({alpha_deg} [degree])"
        mid_wing_contour_name = "/CONTOUR:AirfoilPressure"

    u_max = max(float(row["u_ms"]) * 1.4, 30.0)
    yp_in_expr = "Wall Yplus"

    extra_endplate_row = ""
    if row["cl_total"]:
        extra_endplate_row = f"<br><b>Wing + Endplate Total:</b> CL_total = {row['cl_total']}, CD_total = {row['cd_total']}, CM_total = {row['cm_total']}"

    exec_comment = (
        f"<p><b>Phase / Configuration:</b> {row['phase_label']} &mdash; {row['config_label']} ({row['mesh_tier']})<br>"
        f"<b>Turbulence Model:</b> {row['model_full']} | <b>Conditions:</b> U_inf = {row['u_ms']} m/s, AoA = {row['alpha']} deg<br>"
        f"<b>Fluent Converged Aerodynamic Coefficients:</b> CL = {row['cl']}, CD = {row['cd']}, L/D = {row['ld_ratio']}, CM = {row['cm']}{extra_endplate_row}<br>"
        f"<b>Converged Force Totals (All Mapped Zones):</b> Lift = {row['lift_force_n']} N, Drag = {row['drag_force_n']} N | "
        f"<b>Net Mass Imbalance:</b> {row['mass_imbalance_kgs']} kg/s | <b>Final Iteration:</b> {row['monitor_last_step']}</p>"
    )

    cse = f"""COMMAND FILE:
  CFX Post Version = 26.1
END

> load filename={cas_fwd}

LIBRARY:
  CEL:
    EXPRESSIONS:
      InletMass = massFlow()@inlet
      OutletMass = massFlow()@outlet
      MassNet = {mass_net_expr}
      MainWingLift = {lift_expr}
      MainWingDrag = {drag_expr}
      YplusAvg = areaAve({yp_in_expr})@{main_wing}
      YplusMax = maxVal({yp_in_expr})@{main_wing}
      WallShearAvg = areaAve(Wall Shear)@{main_wing}
      WingArea = area()@{main_wing}
    END
  END
END

PLANE:MidspanPlane
  Option = YZ Plane
  X = {mid_x}
  Colour Mode = Variable
  Colour Variable = Velocity
  Colour Variable Boundary Values = Conservative
  Max = {u_max:.1f} [m s^-1]
  Min = 0 [m s^-1]
  Range = User Specified
  Draw Faces = On
  Draw Lines = Off
  Visibility = On
END

CONTOUR:AirfoilPressure
  Colour Variable = Pressure
  Colour Variable Boundary Values = Conservative
  Constant Contour Colour = Off
  Contour Range = Local
  Draw Contours = On
  Fringe Fill = On
  Location List = {all_target_walls}
  Number of Contours = 21
  Visibility = On
END

CONTOUR:WingSurfaceOverlay
  Colour Variable = Pressure
  Colour Variable Boundary Values = Conservative
  Constant Contour Colour = Off
  Contour Range = Local
  Draw Contours = On
  Fringe Fill = On
  Location List = {wing_walls_str}
  Number of Contours = 21
  Visibility = On
END

CONTOUR:WallYplusContour
  Colour Variable = Wall Yplus
  Colour Variable Boundary Values = Conservative
  Constant Contour Colour = Off
  Contour Range = User Specified
  Min = 0
  Max = 3
  Draw Contours = On
  Fringe Fill = On
  Location List = {all_target_walls}
  Number of Contours = 16
  Visibility = On
END

LEGEND:LegendMidspan
  Colour = 0, 0, 0
  Font = Sans Serif
  Legend Aspect = 0.06
  Legend Format = %6.1f
  Legend Orientation = Vertical
  Legend Plot = /PLANE:MidspanPlane
  Legend Position = 0.02, 0.50
  Legend X Justification = Left
  Legend Y Justification = Center
  Legend Resolution = 256
  Legend Shading = Smooth
  Legend Size = 0.60
  Legend Ticks = 6
  Legend Title Mode = Variable
  Show Legend Units = On
  Text Colour Mode = Default
  Text Height = 0.024
  Visibility = On
END

LEGEND:LegendPressure
  Colour = 0, 0, 0
  Font = Sans Serif
  Legend Aspect = 0.06
  Legend Format = %7.0f
  Legend Orientation = Vertical
  Legend Plot = /CONTOUR:AirfoilPressure
  Legend Position = 0.02, 0.50
  Legend X Justification = Left
  Legend Y Justification = Center
  Legend Resolution = 256
  Legend Shading = Smooth
  Legend Size = 0.60
  Legend Ticks = 6
  Legend Title Mode = Variable
  Show Legend Units = On
  Text Colour Mode = Default
  Text Height = 0.024
  Visibility = On
END

LEGEND:LegendYplus
  Colour = 0, 0, 0
  Font = Sans Serif
  Legend Aspect = 0.06
  Legend Format = %4.2f
  Legend Orientation = Vertical
  Legend Plot = /CONTOUR:WallYplusContour
  Legend Position = 0.02, 0.50
  Legend X Justification = Left
  Legend Y Justification = Center
  Legend Resolution = 256
  Legend Shading = Smooth
  Legend Size = 0.60
  Legend Ticks = 7
  Legend Title Mode = Variable
  Show Legend Units = On
  Text Colour Mode = Default
  Text Height = 0.024
  Visibility = On
END

VIEW:Midspan Velocity View
  Axis Visibility = On
  Border Visibility = Off
  Camera Mode = User Specified
  Object Visibility List = /PLANE:MidspanPlane,{mid_wing_contour_name},/LEGEND:LegendMidspan
  Projection = Orthographic
  CAMERA:
    Option = Pivot Point and Quaternion
    Pivot Point = {mid_pivot}
    Rotation Quaternion = 0.5, 0.5, 0.5, -0.5
    Scale = {mid_scale}
    Send To Viewer = True
  END
  OBJECT REPORT OPTIONS:
    Report Caption = Midspan YZ Velocity Contour
  END
END

VIEW:Airfoil Pressure View
  Axis Visibility = On
  Border Visibility = Off
  Camera Mode = User Specified
  Object Visibility List = /CONTOUR:AirfoilPressure,/LEGEND:LegendPressure
  Projection = Orthographic
  CAMERA:
    Option = Pivot Point and Quaternion
    Pivot Point = {iso_pivot}
    Rotation Quaternion = {iso_quat}
    Scale = {iso_scale}
    Send To Viewer = True
  END
  OBJECT REPORT OPTIONS:
    Report Caption = Airfoil and VG Static Pressure Contour (Isometric)
  END
END

VIEW:Wall Yplus View
  Axis Visibility = On
  Border Visibility = Off
  Camera Mode = User Specified
  Object Visibility List = /CONTOUR:WallYplusContour,/LEGEND:LegendYplus
  Projection = Orthographic
  CAMERA:
    Option = Pivot Point and Quaternion
    Pivot Point = {iso_pivot}
    Rotation Quaternion = {iso_quat}
    Scale = {iso_scale}
    Send To Viewer = True
  END
  OBJECT REPORT OPTIONS:
    Report Caption = Near-Wall Yplus Verification Contour (Isometric)
  END
END

TABLE:Converged Aerodynamic Results
  Export Table Only = True
  Table Exists = True
  TABLE CELLS:
    A1 = "Post-Solve Metric", False, False, False, Left, True, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B1 = "CFD-Post Live Value", False, False, False, Left, True, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    A2 = "Main Airfoil Lift Force", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B2 = "=MainWingLift", False, False, False, Right, False, 0, Font Name, 1|1, %10.4f, True, ffffff, 000000, True
    A3 = "Main Airfoil Drag Force", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B3 = "=MainWingDrag", False, False, False, Right, False, 0, Font Name, 1|1, %10.5f, True, ffffff, 000000, True
    A4 = "Inlet Mass Flow Rate", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B4 = "=InletMass", False, False, False, Right, False, 0, Font Name, 1|1, %10.4e, True, ffffff, 000000, True
    A5 = "Outlet Mass Flow Rate", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B5 = "=OutletMass", False, False, False, Right, False, 0, Font Name, 1|1, %10.4e, True, ffffff, 000000, True
    A6 = "Domain Net Mass Imbalance", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B6 = "=MassNet", False, False, False, Right, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    A7 = "Main Airfoil Area-Avg y+", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B7 = "=YplusAvg", False, False, False, Right, False, 0, Font Name, 1|1, %10.3f, True, ffffff, 000000, True
    A8 = "Main Airfoil Max y+", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B8 = "=YplusMax", False, False, False, Right, False, 0, Font Name, 1|1, %10.3f, True, ffffff, 000000, True
    A9 = "Main Airfoil Area-Avg Wall Shear", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B9 = "=WallShearAvg", False, False, False, Right, False, 0, Font Name, 1|1, %10.3f, True, ffffff, 000000, True
    A10 = "Main Airfoil Wetted Area", False, False, False, Left, False, 0, Font Name, 1|1, %10.3e, True, ffffff, 000000, True
    B10 = "=WingArea", False, False, False, Right, False, 0, Font Name, 1|1, %10.4e, True, ffffff, 000000, True
  END
  OBJECT REPORT OPTIONS:
    Report Caption = CFD-Post Live-Evaluated Aerodynamic Forces, Mass Conservation and y+
  END
END

COMMENT: Results Summary Section
  Comment Exists = True
  Comment Heading = Post-Solve Results Summary
  Comment Text = {exec_comment}
  Heading Level = 1
END

REPORT:
  Report Items = /TITLE PAGE,/REPORT/FILE INFORMATION OPTIONS,/REPORT/MESH STATISTICS OPTIONS,/REPORT/PHYSICS SUMMARY OPTIONS,/COMMENT:Results Summary Section,/TABLE:Converged Aerodynamic Results,/VIEW:Midspan Velocity View,/VIEW:Airfoil Pressure View,/VIEW:Wall Yplus View
  PUBLISH:
    Default Report Name = {rid}
    Report Format = HTML
    Report Path = {htm_fwd}
    Save Images In Separate Folder = On
    This Exists = true
    OUTPUT SETTINGS:
      Figure Image Type = png
      Figure Size = 1024 x 768
      Fit Views = Off
      This Exists = true
    END
  END
END
TITLE PAGE:
  Include ANSYS Logo = On
  Include Date = On
  Include TOC = On
  Report Title = ANSYS Official Final Validation Report - {rid}
  Show Captions in TOC = On
  Title Page Exists = true
END

> report save
"""
    with open(cse_out_path, "w", encoding="utf-8") as fh:
        fh.write(cse)


def export_cfdpost_reports(args):
    """Run CFD-Post batch session reports on 25 milestone/final configurations."""
    os.makedirs(CFDPOST_REP_DIR, exist_ok=True)
    os.makedirs(WORK_DIR, exist_ok=True)
    wait_for_ansys_exit()

    rows_dict = load_index_csv()
    env = os.environ.copy()
    env["TEMP"] = TMP_DIR
    env["TMP"] = TMP_DIR

    targets = [rid for rid in sorted(CFDPOST_MILESTONES) if rid in rows_dict]
    print(f"\n[CFD-Post] Exporting {len(targets)} official validation HTML reports...", flush=True)
    for idx, rid in enumerate(targets, 1):
        row = rows_dict[rid]
        htm_path = os.path.join(CFDPOST_REP_DIR, f"{rid}.htm")
        if args.skip_existing and os.path.exists(htm_path) and os.path.isdir(os.path.join(CFDPOST_REP_DIR, rid)):
            row["cfdpost_report_file"] = f"CFDPost_Validation_Reports/{rid}.htm"
            continue

        cse_path = os.path.join(WORK_DIR, f"{rid}.cse")
        build_cfdpost_cse(row, htm_path, cse_path)
        t0 = time.time()
        print(f"  [{idx}/{len(targets)}] {rid}.htm ...", end=" ", flush=True)
        res = subprocess.run([CFDPOST_EXE, "-batch", cse_path], env=env, capture_output=True, text=True)
        if res.returncode != 0 or not os.path.exists(htm_path):
            print(f"FAILED (rc={res.returncode})\n{res.stdout}\n{res.stderr}", flush=True)
            sys.exit(1)
        row["cfdpost_report_file"] = f"CFDPost_Validation_Reports/{rid}.htm"
        save_index_csv(rows_dict)
        print(f"OK ({time.time()-t0:.1f}s)", flush=True)


def write_markdown_index():
    """Generate clean Markdown report catalog inside 01_ANSYS_Official_Reports."""
    rows_dict = load_index_csv()
    ordered = [rows_dict[k] for k in sorted(rows_dict.keys())]
    n_fluent = sum(1 for r in ordered if r.get("fluent_report_file"))
    n_cfdpost = sum(1 for r in ordered if r.get("cfdpost_report_file"))

    md = [
        "# ANSYS Official End-of-Simulation Reports Index",
        "",
        f"- **Fluent Final Post-Solve Reports (`.txt`):** `{n_fluent}` / `{len(ordered)}` simulations (Models, BCs, Lift/Drag Forces, Pitching Moments, Mass Flux Conservation, Surface `y+` & Wall Shear, Residual Criteria, Final Monitor Tail)",
        f"- **CFD-Post Final Validation Reports (`.htm`):** `{n_cfdpost}` milestone & final configurations across Phase 2, Phase 3, and Phase 4 (Mesh Stats, Boundary Physics, Live CFD-Post Force/Conservation/y+ Tables, Midspan Velocity, Static Pressure & Wall `y+` Contours)",
        "",
        "| Report ID | Phase | Model | U (m/s) | AoA | CL | CD | L/D | CM | Net Mass Imb (kg/s) | y+ (Avg / Max) | Fluent Report | CFD-Post HTML |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for r in ordered:
        fl_link = f"[TXT]({r['fluent_report_file']})" if r.get("fluent_report_file") else "-"
        cp_link = f"[HTML]({r['cfdpost_report_file']})" if r.get("cfdpost_report_file") else "-"
        yp = f"{float(r['yplus_avg']):.2f} / {float(r['yplus_max']):.2f}"
        md.append(
            f"| `{r['report_id']}` | {r['phase_label']} | {r['model_full'].split(' (')[0]} | {r['u_ms']} | {r['alpha']}° | "
            f"{float(r['cl']):.4f} | {float(r['cd']):.4f} | {float(r['ld_ratio']):.2f} | {float(r['cm']):.4f} | "
            f"{r['mass_imbalance_kgs']} | {yp} | {fl_link} | {cp_link} |"
        )
    with open(INDEX_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"[Index] Wrote {INDEX_CSV} and {INDEX_MD} ({n_fluent} Fluent, {n_cfdpost} CFD-Post).", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", default="all",
                        choices=["all", "2d", "p2_3d", "p3", "p3_b", "p3_c", "p3_d", "p4", "cfdpost", "index"])
    parser.add_argument("--skip-existing", action="store_true", default=True)
    parser.add_argument("--overwrite", action="store_true", default=False)
    parser.add_argument("--clean-old", action="store_true", default=False)
    args = parser.parse_args()
    if args.overwrite:
        args.skip_existing = False

    if args.clean_old:
        clean_legacy_reports()

    cases = discover_all_cases()
    print(f"Discovered {len(cases)} total .cas.h5/.dat.h5 checkpoints across CFD_Runs.", flush=True)

    if args.phase != "index":
        if args.phase == "cfdpost":
            export_cfdpost_reports(args)
        else:
            if args.phase == "all":
                sel = cases
            elif args.phase == "p3":
                sel = [c for c in cases if c["phase_group"].startswith("p3")]
            else:
                sel = [c for c in cases if c["phase_group"] == args.phase]
            export_fluent_reports(sel, args)
            if args.phase == "all":
                export_cfdpost_reports(args)

    write_markdown_index()


if __name__ == "__main__":
    main()
