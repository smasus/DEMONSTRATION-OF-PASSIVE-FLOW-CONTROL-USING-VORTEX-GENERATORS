"""
Phase 4 Option B Wind-Tunnel ANSYS Visuals, Endplate-Junction Views,
Tunnel Velocity Sweep & URANS Vortex-Shedding Movies, and Official CFD-Post HTML Reports.
"""
import argparse
import ctypes
import glob
import os
import shutil
import subprocess
import sys
import time

CFD_PREP = os.path.dirname(os.path.abspath(__file__))
if CFD_PREP not in sys.path:
    sys.path.insert(0, CFD_PREP)

from build_results_archive import PROJ_ROOT, save_mp4_or_gif
from export_ansys_visuals import CFDPOST_EXE, TMP_DIR, export_case_visuals, export_mesh_views
from export_phase3_visuals import make_2x2_grid, matching_zones, wait_fluent_exit
from fluent_post_utils import (
    ensure_pyfluent_path,
    launch_fluent_safe,
    redirect_temp_to_d,
    win_long_path,
)

redirect_temp_to_d()
ensure_pyfluent_path()
import ansys.fluent.core as pyfluent


def _short_path(p):
    buf = ctypes.create_unicode_buffer(1024)
    res = ctypes.windll.kernel32.GetShortPathNameW(os.path.abspath(p), buf, 1024)
    return buf.value if res else p


def export_fluent_summary_safe(solver, out_rep_dir, tag):
    os.makedirs(out_rep_dir, exist_ok=True)
    tmp_short = os.path.join(_short_path(TMP_DIR), f"{tag}_sum.txt")
    dst = os.path.join(out_rep_dir, f"{tag}_Fluent_Summary.txt")
    try:
        solver.settings.results.report.summary(write_to_file=True, file_name=tmp_short)
        if os.path.isfile(tmp_short):
            shutil.copy2(tmp_short, dst)
            os.remove(tmp_short)
            print(f"  [Fluent Report] {dst}", flush=True)
    except Exception as exc:
        print(f"  [Warn] Fluent summary text failed for {tag}: {exc}", flush=True)
    if os.path.isfile(r"D:\MANSOOR"):
        try:
            os.remove(r"D:\MANSOOR")
        except OSError:
            pass


def render_optb_corner_and_endplate(solver, cas_path, tag, out_img_dir):
    """Render near-endplate slice (X=95 mm), oblique 3D wing+endplate junction shear, and wake YZ vorticity."""
    abs_cas = win_long_path(cas_path)
    dat_path = abs_cas[:-7] + ".dat.h5" if abs_cas.endswith(".cas.h5") else ""
    solver.settings.file.read_case(file_name=abs_cas)
    if dat_path and os.path.isfile(dat_path):
        solver.settings.file.read_data(file_name=dat_path)

    planes = solver.settings.results.surfaces.plane_surface
    planes["endplate_x95"] = {"method": "yz-plane", "x": 0.095}
    planes["midspan_x0"] = {"method": "yz-plane", "x": 0.002}
    planes["wake_y145"] = {"method": "zx-plane", "y": 0.145}

    cnts = solver.settings.results.graphics.contour
    views = solver.settings.results.graphics.views
    pic = solver.settings.results.graphics.picture
    pic.use_window_resolution = False
    pic.x_resolution = 1920
    pic.y_resolution = 1080
    cam = views.camera

    # 1. Near-endplate X=95 mm velocity contour
    cnts["cnt_ep95_vel"] = {
        "field": "velocity-magnitude",
        "surfaces_list": ["endplate_x95"],
        "filled": True,
        "node_values": True,
        "range_options": {"auto_range": False, "minimum": 0.0, "maximum": 42.0, "clip_to_range": False},
    }
    cnts["cnt_ep95_vel"].display()
    views.restore_view(view_name="right")
    cam.projection = "orthographic"
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.target = [0.095, 0.09, 0.01]
    cam.position = [0.55, 0.09, 0.01]
    cam.field = [0.36, 0.20]
    out_ep = os.path.join(out_img_dir, f"{tag}_endplate_x95_velocity.png")
    pic.save_picture(file_name=out_ep)
    print(f"  [PNG] {out_ep}", flush=True)

    # 2. Oblique 3D wing + endplate wall shear + wake vortex Y=145 mm
    walls = matching_zones(solver, ("wall_airfoil", "wall_endplate"))
    cnts["cnt_corner_3d"] = {
        "field": "y-wall-shear",
        "surfaces_list": walls,
        "filled": True,
        "node_values": True,
        "range_options": {"auto_range": False, "minimum": -2.0, "maximum": 12.0, "clip_to_range": False},
    }
    cnts["cnt_corner_3d"].display()
    views.restore_view(view_name="isometric")
    cam.projection = "perspective"
    cam.target = [0.060, 0.060, 0.000]
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.position = [0.015, -0.110, 0.140]
    cam.field = [0.22, 0.125]
    out_cnr = os.path.join(out_img_dir, f"{tag}_corner_junction_3d.png")
    pic.save_picture(file_name=out_cnr)
    print(f"  [PNG] {out_cnr}", flush=True)

    # 3. Wake tip/endplate vortex at Y=145 mm (helicity / vorticity-mag + airfoil walls)
    vort_field = "vorticity-mag"
    try:
        cnts["cnt_wake_vort"] = {}
        allowed = cnts["cnt_wake_vort"].field.allowed_values()
        for cand in ["y-vorticity", "helicity", "vorticity-mag"]:
            if cand in allowed:
                vort_field = cand
                break
    except Exception:
        pass
    vmin, vmax = (-2500.0, 2500.0) if "vorticity" in vort_field and "mag" not in vort_field else (0.0, 5000.0)
    cnts["cnt_wake_vort"] = {
        "field": vort_field,
        "surfaces_list": ["wake_y145"] + walls,
        "filled": True,
        "node_values": True,
        "range_options": {"auto_range": False, "minimum": vmin, "maximum": vmax, "clip_to_range": False},
    }
    cnts["cnt_wake_vort"].display()
    views.restore_view(view_name="isometric")
    cam.projection = "perspective"
    cam.target = [0.060, 0.100, -0.005]
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.position = [-0.045, 0.255, 0.085]
    cam.field = [0.22, 0.125]
    out_vort = os.path.join(out_img_dir, f"{tag}_wake_vortex_y145_3d.png")
    pic.save_picture(file_name=out_vort)
    print(f"  [PNG] {out_vort} ({vort_field})", flush=True)


def run_phase4_archive():
    arc = os.path.join(PROJ_ROOT, "Project_Results_Archive")
    p2 = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline")
    p4 = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase4_WindTunnel")

    mesh_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase1_CAD_and_Meshes")
    p2_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase2_Baseline_CaseA")
    p4_wt_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase4_WindTunnel_OptionB")
    comp_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase4_CaseA_vs_B_vs_C_vs_D")
    rep_dir = os.path.join(arc, "01_ANSYS_Official_Reports", "Fluent_Simulation_Reports")
    cfdpost_dir = os.path.join(arc, "01_ANSYS_Official_Reports", "CFDPost_Validation_Reports")
    anim_dir = os.path.join(arc, "03_Animations_and_Recordings")
    for d in (mesh_img_dir, p4_wt_img_dir, comp_dir, rep_dir, cfdpost_dir, anim_dir):
        os.makedirs(d, exist_ok=True)

    orig = win_long_path(os.getcwd())
    os.chdir(TMP_DIR)
    solver = launch_fluent_safe(pyfluent, dimension=3, precision="double", processor_count=1, mode="solver")
    optb_vel_frames = []
    try:
        # 1. Option B Pitched Mesh Views
        for tag, mpath in [
            ("OptionB_CaseA_A14_Med", os.path.join(p4, "meshes", "OptionB_CaseA_A14.msh.h5")),
            ("OptionB_CaseA_A14_Fine", os.path.join(p4, "meshes", "OptionB_CaseA_A14_Fine.msh.h5")),
        ]:
            if os.path.isfile(mpath) and not os.path.isfile(os.path.join(mesh_img_dir, f"{tag}_mesh_side.png")):
                export_mesh_views(solver, mpath, tag, mesh_img_dir, optb_view=True)

        # Include A0 velocity frame for continuous 0->18 deg sweep movie
        a0_vel = os.path.join(p2_img_dir, "OptionB_CaseA_Tunnel_U25_A0_velocity.png")
        if os.path.isfile(a0_vel):
            optb_vel_frames.append(a0_vel)

        # 2. Flow Contours, Official Reports & Endplate/Corner Views
        cases = [
            ("OptB_U25_A4",           os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A4.cas.h5"),                    False, False),
            ("OptB_U25_A8",           os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A8.cas.h5"),                    False, False),
            ("OptB_U25_A12",          os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A12.cas.h5"),                   True,  False),
            ("OptB_U25_A14",          os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A14.cas.h5"),                   True,  True),
            ("OptB_U25_A16",          os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A16.cas.h5"),                   False, False),
            ("OptB_U25_A18",          os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A18.cas.h5"),                   True,  False),
            ("OptB_U25_A14_Fine",     os.path.join(p4, "results_gci",   "optionb_kw-sst-gpu_U25_A14_Fine.cas.h5"),              True,  True),
            ("OptB_TransSST_U25_A12", os.path.join(p4, "results_urans", "optionb_transition-sst-t4_U25_A12_OptBTrans.cas.h5"), True,  False),
            ("OptB_TransSST_U25_A14", os.path.join(p4, "results_urans", "optionb_transition-sst-t4_U25_A14_OptBTrans.cas.h5"), True,  True),
            ("OptB_URANS_U25_A16",    os.path.join(p4, "results_urans", "optionb_kw-sst-gpu_urans_U25_A16.cas.h5"),             True,  True),
        ]
        for tag, cpath, do_rep, do_corner in cases:
            if not os.path.isfile(cpath):
                continue
            vpng = os.path.join(p4_wt_img_dir, f"{tag}_velocity.png")
            if os.path.isfile(vpng):
                imgs = [vpng]
            else:
                imgs = export_case_visuals(
                    solver, cpath, tag, p4_wt_img_dir, out_rep_dir=None, export_report=False, oblique_vg=False, optb_view=True
                )
            if do_rep:
                export_fluent_summary_safe(solver, rep_dir, tag)
            if tag.startswith("OptB_U25_A") and "_Fine" not in tag:
                vimgs = [p for p in imgs if p.endswith("_velocity.png")]
                if vimgs:
                    optb_vel_frames.append(vimgs[0])
            if do_corner and not os.path.isfile(os.path.join(p4_wt_img_dir, f"{tag}_corner_junction_3d.png")):
                render_optb_corner_and_endplate(solver, cpath, tag, p4_wt_img_dir)
    finally:
        os.chdir(orig)
        solver.exit()

    wait_fluent_exit()

    # 3. Compile Option B AoA Contour Movie & URANS A16 Shedding Movie
    if optb_vel_frames:
        save_mp4_or_gif(optb_vel_frames, os.path.join(anim_dir, "Phase4_OptionB_Tunnel_Velocity_0_to_18deg"), fps=1.2)
    f16_dir = os.path.join(p4, "results_urans", "frames_a16")
    if os.path.isdir(f16_dir):
        frames = sorted(glob.glob(os.path.join(f16_dir, "*.png")))
        if len(frames) > 2:
            frames = frames[1:]
        if frames:
            save_mp4_or_gif(frames, os.path.join(anim_dir, "Phase4_OptionB_URANS_A16_VortexShedding"), fps=6.0)

    # 4. Comparative Option A vs Option B 2x2 Summary Grids
    make_2x2_grid(
        [
            ("Option A Free-Air (14 deg Midspan)", os.path.join(p2_img_dir, "CaseA_3D_Fine_U25_A14_velocity.png")),
            ("Option B Tunnel Mid-Wing (X=40 mm)", os.path.join(p4_wt_img_dir, "OptB_U25_A14_velocity.png")),
            ("Option B Near Endplate (X=95 mm)", os.path.join(p4_wt_img_dir, "OptB_U25_A14_endplate_x95_velocity.png")),
            ("Option B 3D Corner Wall Shear (14 deg)", os.path.join(p4_wt_img_dir, "OptB_U25_A14_corner_junction_3d.png")),
        ],
        os.path.join(comp_dir, "Comparison_OptA_vs_OptB_A14_Tunnel_Corner.png"),
        suptitle="Option A Free-Air vs Option B 300x300 mm Wind Tunnel & Endplate Corner Flow (alpha=14 deg, 25 m/s)",
    )
    make_2x2_grid(
        [
            ("Option B k-w SST Med (14 deg)", os.path.join(p4_wt_img_dir, "OptB_U25_A14_wall_shear_3d.png")),
            ("Option B k-w SST Fine (14 deg)", os.path.join(p4_wt_img_dir, "OptB_U25_A14_Fine_wall_shear_3d.png")),
            ("Option B Trans-SST (14 deg)", os.path.join(p4_wt_img_dir, "OptB_TransSST_U25_A14_wall_shear_3d.png")),
            ("Option B URANS Shedding Wake (16 deg)", os.path.join(p4_wt_img_dir, "OptB_URANS_U25_A16_wake_vortex_y145_3d.png")),
        ],
        os.path.join(comp_dir, "Comparison_OptB_Turbulence_GCI_and_Wake.png"),
        suptitle="Phase 4 Option B Mesh Refinement, Transition-SST, and URANS Endplate Wake (25 m/s)",
    )

    # 5. Official ANSYS CFD-Post HTML Reports
    for rtag, rcas in [
        ("OptionB_CaseA_Tunnel_U25_A14", os.path.join(p4, "results_polar", "optionb_kw-sst-gpu_U25_A14.cas.h5")),
        ("OptionB_CaseA_Tunnel_TransSST_A14", os.path.join(p4, "results_urans", "optionb_transition-sst-t4_U25_A14_OptBTrans.cas.h5")),
        ("OptionB_CaseA_Tunnel_URANS_A16", os.path.join(p4, "results_urans", "optionb_kw-sst-gpu_urans_U25_A16.cas.h5")),
    ]:
        if os.path.isfile(rcas) and os.path.isfile(CFDPOST_EXE):
            print(f"[CFD-Post Report] Generating {rtag}...", flush=True)
            subprocess.run(
                [CFDPOST_EXE, "-report", "auto", "-outdir", cfdpost_dir, "-name", rtag, win_long_path(rcas)],
                check=False,
            )
            time.sleep(2.0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Export Phase 4 Option B ANSYS visuals, movies, and CFD-Post reports")
    p.add_argument("--phase4", action="store_true")
    run_phase4_archive()
