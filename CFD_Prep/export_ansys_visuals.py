"""
Generate Official ANSYS Fluent 2026 R1 Simulation Reports (HTML + PDF),
high-res (1920x1080) zoomed contour screenshots, and ANSYS contour sweep animations
inside D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\Project_Results_Archive\.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

PROJ_ROOT = r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
CFDPOST_EXE = r"D:\ANSYS\ANSYS Inc\ANSYS Student\v261\CFD-Post\bin\cfdpost.exe"
TMP_DIR = os.path.join(PROJ_ROOT, "_tmp")
os.makedirs(TMP_DIR, exist_ok=True)
os.environ["TEMP"] = TMP_DIR
os.environ["TMP"] = TMP_DIR

sys.path.insert(0, os.path.join(PROJ_ROOT, "CFD_Prep"))
from fluent_post_utils import ensure_pyfluent_path, launch_fluent_safe, win_long_path

ensure_pyfluent_path()
import ansys.fluent.core as pyfluent
from PIL import Image


def _setup_side_camera(solver, target=(0.000, 0.10, 0.01), dist=0.55, field=(0.34, 0.19)):
    views = solver.settings.results.graphics.views
    views.restore_view(view_name="right")
    cam = views.camera
    cam.projection = "orthographic"
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.target = list(target)
    cam.position = [target[0] + dist, target[1], target[2]]
    cam.field = list(field)


def _setup_iso_camera(solver):
    views = solver.settings.results.graphics.views
    views.restore_view(view_name="isometric")
    cam = views.camera
    cam.projection = "orthographic"
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.target = [0.006, 0.040, 0.008]
    cam.position = [0.075, -0.045, 0.055]
    cam.field = [0.095, 0.055]


def _setup_graphics_defaults(solver):
    try:
        lt = solver.settings.results.graphics.lighting
        lt.grid_plane = "disable"
        lt.anti_aliasing = "enable"
    except Exception:
        pass
    pic = solver.settings.results.graphics.picture
    pic.x_resolution = 1920
    pic.y_resolution = 1080
    pic.use_window_resolution = False
    pic.invert_background = False


def export_case_visuals(
    solver,
    cas_path,
    tag,
    out_img_dir,
    out_rep_dir=None,
    export_report=True,
    oblique_vg=False,
    optb_view=False,
):
    os.makedirs(out_img_dir, exist_ok=True)
    abs_cas = win_long_path(cas_path)
    solver.settings.file.read_case_data(file_name=abs_cas)
    _setup_graphics_defaults(solver)

    # Identify symmetry/mid planes and walls dynamically
    bcs = solver.settings.setup.boundary_conditions
    wall_zones = list(bcs.wall.get_object_names())
    airfoil_walls = [w for w in wall_zones if w.startswith("wall_airfoil")]
    vg_walls = [w for w in wall_zones if w.startswith(("wall_vg", "wall_slot", "wall_airfoil"))]
    sym_zones = list(bcs.symmetry.get_object_names())

    # Prefer internal mid-span YZ plane (X=0.000 m for Option A [-6,+6]mm; X=0.040 m for Option B)
    plane_name = None
    try:
        ps = solver.settings.results.surfaces.plane_surface
        ps.create(name="vis_midspan")
        ps["vis_midspan"].method = "yz-plane"
        ps["vis_midspan"].x = 0.040 if optb_view else 0.000
        plane_name = "vis_midspan"
    except Exception:
        cand = [s for s in sym_zones if s.startswith(("sym_left", "sym_midspan"))]
        if cand:
            plane_name = cand[0]
        elif sym_zones:
            plane_name = sym_zones[0]

    cnt = solver.settings.results.graphics.contour
    pic = solver.settings.results.graphics.picture
    saved_imgs = []

    if plane_name:
        for fname, field, rng in [
            ("velocity", "velocity-magnitude", (0.0, 42.0)),
            ("pressure_cp", "pressure-coefficient", (-3.5, 1.0)),
            ("tke", "turb-kinetic-energy", None),
        ]:
            cname = f"cnt_{fname}"
            try:
                cfg = {
                    "field": field,
                    "surfaces_list": [plane_name],
                    "filled": True,
                    "node_values": True,
                }
                if rng is not None:
                    cfg["range_options"] = {
                        "auto_range": False,
                        "minimum": float(rng[0]),
                        "maximum": float(rng[1]),
                        "clip_to_range": False,
                    }
                else:
                    cfg["range_options"] = {"auto_range": True}
                cnt[cname] = cfg
                cnt[cname].display()
                if optb_view:
                    _setup_side_camera(solver, target=(0.040, 0.09, 0.01), dist=0.55, field=(0.36, 0.20))
                else:
                    _setup_side_camera(solver, target=(0.000, 0.10, 0.01), dist=0.55, field=(0.34, 0.19))
                img_path = os.path.join(out_img_dir, f"{tag}_{fname}.png")
                pic.save_picture(file_name=img_path)
                saved_imgs.append(img_path)
                print(f"  [PNG] {img_path}", flush=True)
            except Exception as exc:
                print(f"  [Warn] {tag} {fname} contour failed: {exc}", flush=True)

    # Upper-wing wall-shear stress & Cp surface map (iso/top view)
    if airfoil_walls:
        try:
            cnt["cnt_tauw"] = {
                "field": "y-wall-shear",
                "surfaces_list": vg_walls if oblique_vg else airfoil_walls,
                "filled": True,
                "node_values": True,
                "range_options": {
                    "auto_range": False,
                    "minimum": -2.0,
                    "maximum": 12.0,
                    "clip_to_range": False,
                },
            }
            cnt["cnt_tauw"].display()
            if oblique_vg:
                _setup_iso_camera(solver)
            elif optb_view:
                views = solver.settings.results.graphics.views
                views.restore_view(view_name="top")
                cam = views.camera
                cam.projection = "orthographic"
                cam.up_vector = [-1.0, 0.0, 0.0]
                cam.target = [0.050, 0.060, 0.005]
                cam.position = [0.050, 0.060, 0.50]
                cam.field = [0.24, 0.14]
            else:
                views = solver.settings.results.graphics.views
                views.restore_view(view_name="top")
                cam = views.camera
                cam.projection = "orthographic"
                cam.up_vector = [-1.0, 0.0, 0.0]
                cam.target = [0.000, 0.060, 0.005]
                cam.position = [0.000, 0.060, 0.40]
                cam.field = [0.16, 0.09]
            img_path = os.path.join(out_img_dir, f"{tag}_wall_shear_3d.png")
            pic.save_picture(file_name=img_path)
            saved_imgs.append(img_path)
            print(f"  [PNG] {img_path}", flush=True)
        except Exception as exc:
            print(f"  [Warn] {tag} wall-shear screenshot failed: {exc}", flush=True)

    # Export official Fluent case/force/BC text report cleanly via Settings API (handles spaces!)
    if export_report and out_rep_dir:
        os.makedirs(out_rep_dir, exist_ok=True)
        try:
            rep_txt = os.path.join(out_rep_dir, f"{tag}_Fluent_Summary.txt")
            solver.settings.results.report.summary(write_to_file=True, file_name=rep_txt)
            print(f"  [Fluent Report] {rep_txt}", flush=True)
        except Exception as exc:
            print(f"  [Warn] Fluent summary text failed for {tag}: {exc}", flush=True)

    return saved_imgs


def export_mesh_views(solver, msh_path, tag, out_img_dir, optb_view=False):
    os.makedirs(out_img_dir, exist_ok=True)
    solver.settings.file.read_mesh(file_name=win_long_path(msh_path))
    _setup_graphics_defaults(solver)
    bcs = solver.settings.setup.boundary_conditions
    walls = [w for w in bcs.wall.get_object_names() if w.startswith(("wall_airfoil", "wall_vg", "wall_slot"))]
    syms = list(bcs.symmetry.get_object_names())
    msh = solver.settings.results.graphics.mesh
    pic = solver.settings.results.graphics.picture

    try:
        surf_list = ([s for s in syms if s.startswith(("sym_left", "sym_midspan"))][:1]) + walls
        msh["mesh_zoom"] = {"surfaces_list": surf_list, "options": {"edges": True, "faces": False}}
        msh["mesh_zoom"].display()
        if optb_view:
            _setup_iso_camera(solver)
            solver.settings.results.graphics.views.camera.target = [0.05, 0.05, 0.01]
            solver.settings.results.graphics.views.camera.position = [-0.25, -0.22, 0.18]
            solver.settings.results.graphics.views.camera.field = [0.35, 0.20]
        else:
            _setup_side_camera(solver, target=(0.006, 0.06, 0.006), dist=0.45, field=(0.18, 0.10))
        out1 = os.path.join(out_img_dir, f"{tag}_mesh_side.png")
        pic.save_picture(file_name=out1)
        print(f"  [Mesh PNG] {out1}", flush=True)
        if any(w.startswith(("wall_vg", "wall_slot")) for w in walls):
            msh["mesh_vg"] = {"surfaces_list": walls, "options": {"edges": True, "faces": True}}
            msh["mesh_vg"].display()
            _setup_iso_camera(solver)
            out2 = os.path.join(out_img_dir, f"{tag}_mesh_vg_zoom.png")
            pic.save_picture(file_name=out2)
            print(f"  [Mesh PNG] {out2}", flush=True)
    except Exception as exc:
        print(f"  [Warn] Mesh screenshot failed for {tag}: {exc}", flush=True)


def run_phase2_archive():
    arc = os.path.join(PROJ_ROOT, "Project_Results_Archive")
    p2 = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline")
    mesh_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase1_CAD_and_Meshes")
    p2_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase2_Baseline_CaseA")
    rep_dir = os.path.join(arc, "01_ANSYS_Official_Reports", "Fluent_Simulation_Reports")
    anim_dir = os.path.join(arc, "03_Animations_and_Recordings")

    orig = win_long_path(os.getcwd())
    os.chdir(TMP_DIR)
    solver = launch_fluent_safe(pyfluent, dimension=3, precision="double", processor_count=1, mode="solver")
    vel_frames = []
    try:
        # 1. Mesh screenshots
        for tag, mpath, is_b in [
            ("CaseA_3D_Medium", os.path.join(p2, "meshes", "CaseA_3D_Medium.msh.h5"), False),
            ("CaseA_3D_Fine", os.path.join(p2, "meshes", "CaseA_3D_Fine.msh.h5"), False),
            ("OptionB_CaseA_Tunnel", os.path.join(p2, "meshes", "OptionB_CaseA_0deg.msh.h5"), True),
        ]:
            if os.path.isfile(mpath):
                export_mesh_views(solver, mpath, tag, mesh_img_dir, optb_view=is_b)

        # 2. Steady AoA checkpoints -> zoomed contours + ANSYS reports on key cases
        sweep = [
            ("CaseA_3D_Fine_U25_A0", os.path.join(p2, "results_3d_polar", "optiona_kw-sst-gpu_U25_A0.cas.h5"), True, False),
            ("CaseA_3D_Fine_U25_A4", os.path.join(p2, "results_3d_polar", "optiona_kw-sst-gpu_U25_A4.cas.h5"), False, False),
            ("CaseA_3D_Fine_U25_A8", os.path.join(p2, "results_3d_polar", "optiona_kw-sst-gpu_U25_A8.cas.h5"), False, False),
            ("CaseA_3D_Fine_U25_A12", os.path.join(p2, "results_3d_polar", "optiona_kw-sst-gpu_U25_A12.cas.h5"), True, False),
            ("CaseA_3D_Fine_U25_A14", os.path.join(p2, "results_3d_gci", "optiona_kw-sst-gpu_U25_A14_Fine.cas.h5"), True, False),
            ("CaseA_3D_Fine_U25_A16", os.path.join(p2, "results_3d_polar", "optiona_kw-sst-gpu_U25_A16.cas.h5"), False, False),
            ("CaseA_3D_Fine_U25_A18", os.path.join(p2, "results_3d_polar", "optiona_kw-sst-gpu_U25_A18.cas.h5"), True, False),
            ("CaseA_3D_Med_TransSST_U25_A12", os.path.join(p2, "results_3d_polar", "optiona_transition-sst-t4_U25_A12_MedTrans.cas.h5"), True, False),
            ("CaseA_3D_Med_TransSST_U25_A14", os.path.join(p2, "results_3d_polar", "optiona_transition-sst-t4_U25_A14_MedTrans.cas.h5"), True, False),
            ("OptionB_CaseA_Tunnel_U25_A0", os.path.join(p2, "results_optb", "optionb_kw-sst-gpu_U25_A0.cas.h5"), True, True),
        ]
        for tag, cpath, do_rep, is_b in sweep:
            if os.path.isfile(cpath):
                imgs = export_case_visuals(
                    solver, cpath, tag, p2_img_dir, out_rep_dir=rep_dir, export_report=do_rep, optb_view=is_b
                )
                if tag.startswith("CaseA_3D_Fine_U25_A"):
                    vimgs = [p for p in imgs if p.endswith("_velocity.png")]
                    if vimgs:
                        vel_frames.append(vimgs[0])
    finally:
        os.chdir(orig)
        solver.exit()

    # Wait briefly for Fluent processes (fl2610/cx2610) to release the single Student license seat
    import time
    for _ in range(30):
        chk = subprocess.run(["tasklist", "/FI", "IMAGENAME eq fl2610.exe"], capture_output=True, text=True)
        if "fl2610.exe" not in (chk.stdout or ""):
            break
        time.sleep(1.0)
    time.sleep(2.0)

    # Build ANSYS Fluent velocity-contour AoA animation (.gif & .mp4)
    if vel_frames:
        from build_results_archive import save_mp4_or_gif
        save_mp4_or_gif(vel_frames, os.path.join(anim_dir, "Phase2_ANSYS_Velocity_Contours_0_to_18deg"), fps=1.2)

    # Generate Official ANSYS CFD-Post HTML Reports for benchmark Phase 2 cases
    export_phase2_cfdpost_reports()


def export_phase2_cfdpost_reports():
    arc = os.path.join(PROJ_ROOT, "Project_Results_Archive")
    p2 = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline")
    cfdpost_rep_dir = os.path.join(arc, "01_ANSYS_Official_Reports", "CFDPost_Validation_Reports")
    os.makedirs(cfdpost_rep_dir, exist_ok=True)
    import time
    for rtag, rcas in [
        ("CaseA_3D_Fine_U25_A14", os.path.join(p2, "results_3d_gci", "optiona_kw-sst-gpu_U25_A14_Fine.cas.h5")),
        ("CaseA_3D_Med_TransSST_U25_A12", os.path.join(p2, "results_3d_polar", "optiona_transition-sst-t4_U25_A12_MedTrans.cas.h5")),
        ("OptionB_CaseA_Tunnel_U25_A0", os.path.join(p2, "results_optb", "optionb_kw-sst-gpu_U25_A0.cas.h5")),
    ]:
        if os.path.isfile(rcas) and os.path.isfile(CFDPOST_EXE):
            print(f"[CFD-Post Report] Generating {rtag}...", flush=True)
            subprocess.run(
                [CFDPOST_EXE, "-report", "auto", "-outdir", cfdpost_rep_dir, "-name", rtag, win_long_path(rcas)],
                check=False,
            )
            time.sleep(2.0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Export ANSYS Fluent screenshots, HTML/PDF reports, and contour movies")
    p.add_argument("--phase2", action="store_true", help="Render Phase 2 Baseline archive visuals & reports")
    p.add_argument("--phase2-cfdpost-only", action="store_true", help="Regenerate only Phase 2 CFD-Post HTML reports")
    p.add_argument("--single-test", action="store_true", help="Test single zoomed screenshot + HTML/PDF report on A14 Fine")
    args = p.parse_args()

    if args.phase2_cfdpost_only:
        export_phase2_cfdpost_reports()
    elif args.single_test:
        arc = os.path.join(PROJ_ROOT, "Project_Results_Archive")
        cas = os.path.join(PROJ_ROOT, r"CFD_Runs\Phase2_Baseline\results_3d_gci\optiona_kw-sst-gpu_U25_A14_Fine.cas.h5")
        orig = win_long_path(os.getcwd())
        os.chdir(TMP_DIR)
        s = launch_fluent_safe(pyfluent, dimension=3, precision="double", processor_count=1, mode="solver")
        try:
            export_case_visuals(
                s,
                cas,
                "Test_A14_Fine",
                TMP_DIR,
                out_rep_dir=TMP_DIR,
                export_report=True,
            )
        finally:
            os.chdir(orig)
            s.exit()
    elif args.phase2:
        run_phase2_archive()
