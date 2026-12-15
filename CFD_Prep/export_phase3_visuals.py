"""
Phase 3 ANSYS Visuals, VG/Slot Oblique Views, Crossflow Comparisons,
URANS Vortex-Shedding Movies, and Official CFD-Post HTML Validation Reports.
"""
import argparse
import glob
import os
import subprocess
import time

from PIL import Image, ImageDraw, ImageFont

import sys
CFD_PREP = os.path.dirname(os.path.abspath(__file__))
if CFD_PREP not in sys.path:
    sys.path.insert(0, CFD_PREP)

from fluent_post_utils import (
    ensure_pyfluent_path,
    launch_fluent_safe,
    redirect_temp_to_d,
    win_long_path,
)


def matching_zones(solver, prefixes):
    zones = []
    try:
        walls = solver.settings.setup.boundary_conditions.wall
        names = list(walls.get_object_names())
        zones = [z for z in names if any(z.startswith(p) for p in prefixes)]
    except Exception:
        pass
    return zones or [prefixes[0]]
from build_results_archive import PROJ_ROOT, save_mp4_or_gif
from export_ansys_visuals import CFDPOST_EXE, TMP_DIR, export_case_visuals, export_mesh_views

redirect_temp_to_d()
ensure_pyfluent_path()
import ansys.fluent.core as pyfluent


def wait_fluent_exit():
    for _ in range(30):
        chk = subprocess.run(["tasklist", "/FI", "IMAGENAME eq fl2610.exe"], capture_output=True, text=True)
        if "fl2610.exe" not in (chk.stdout or ""):
            break
        time.sleep(1.0)
    time.sleep(2.0)


def make_2x2_grid(image_map, out_path, suptitle=""):
    """Combine up to 4 1920x1080 PNGs into one labelled 2x2 comparative figure."""
    panels = []
    tw, th = 960, 540
    for title, path in image_map:
        if path and os.path.isfile(path):
            im = Image.open(path).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        else:
            im = Image.new("RGB", (tw, th), (240, 240, 240))
        draw = ImageDraw.Draw(im)
        draw.rectangle([12, 10, 480, 44], fill=(15, 25, 45))
        draw.text((22, 18), title, fill=(255, 255, 255))
        panels.append(im)

    while len(panels) < 4:
        panels.append(Image.new("RGB", (tw, th), (245, 245, 245)))

    banner = 48 if suptitle else 0
    canvas = Image.new("RGB", (tw * 2, th * 2 + banner), (20, 25, 35))
    if suptitle:
        cd = ImageDraw.Draw(canvas)
        cd.text((24, 14), suptitle, fill=(255, 255, 255))
    canvas.paste(panels[0], (0, banner))
    canvas.paste(panels[1], (tw, banner))
    canvas.paste(panels[2], (0, th + banner))
    canvas.paste(panels[3], (tw, th + banner))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.save(out_path)
    print(f"[2x2 Grid] Saved -> {out_path}", flush=True)


def render_vg_mesh_zoom(solver, msh_path, tag, out_img_dir):
    """Save oblique close-up mesh view showing VG blades, serration teeth, and Case D bleed slot."""
    solver.settings.file.read_case(file_name=win_long_path(msh_path))
    vg_walls = matching_zones(solver, ("wall_airfoil", "wall_vg", "wall_slot"))
    meshes = solver.settings.results.graphics.mesh
    views = solver.settings.results.graphics.views
    pic = solver.settings.results.graphics.picture
    pic.use_window_resolution = False
    pic.x_resolution = 1920
    pic.y_resolution = 1080
    meshes["vg_zoom"] = {"surfaces_list": vg_walls, "options": {"edges": True, "faces": True}}
    meshes["vg_zoom"].display()
    views.restore_view(view_name="isometric")
    cam = views.camera
    cam.projection = "perspective"
    cam.target = [0.0015, 0.0245, 0.0115]
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.position = [0.014, 0.036, 0.021]
    cam.field = [0.016, 0.009]
    out_p = os.path.join(out_img_dir, f"{tag}_vg_slot_zoom_mesh.png")
    pic.save_picture(file_name=out_p)
    print(f"  [Mesh Zoom PNG] {out_p}", flush=True)


def render_vg_crossflow_and_slot(solver, cas_path, tag, out_img_dir, has_slot=False):
    """Render CFD channel (X=5.5mm), downstream YZ crossflow vorticity slices, and Case D bleed slot cut."""
    abs_cas = win_long_path(cas_path)
    dat_path = abs_cas[:-7] + ".dat.h5" if abs_cas.endswith(".cas.h5") else ""
    solver.settings.file.read_case(file_name=abs_cas)
    if dat_path and os.path.isfile(dat_path):
        solver.settings.file.read_data(file_name=dat_path)

    planes = solver.settings.results.surfaces.plane_surface
    # 1. CFD symmetry channel velocity (X = 0.0055 m)
    planes["cfd_chan_x"] = {"method": "yz-plane", "x": 0.0055}
    # 2. Case D oval bleed slot cut (X = 0.0030 m)
    if has_slot:
        planes["slot_cut_x"] = {"method": "yz-plane", "x": 0.0030}
    # 3. Three downstream YZ crossflow planes (Y = 32, 55, 85 mm -> 0.27c, 0.46c, 0.71c)
    planes["yz_wake_32"] = {"method": "zx-plane", "y": 0.032}
    planes["yz_wake_55"] = {"method": "zx-plane", "y": 0.055}
    planes["yz_wake_85"] = {"method": "zx-plane", "y": 0.085}

    cnts = solver.settings.results.graphics.contour
    views = solver.settings.results.graphics.views
    pic = solver.settings.results.graphics.picture
    pic.use_window_resolution = False
    pic.x_resolution = 1920
    pic.y_resolution = 1080
    cam = views.camera

    # Export CFD channel velocity (same orientation as right view at X=0.0055)
    cnts["cnt_cfd_vel"] = {
        "field": "velocity-magnitude",
        "surfaces_list": ["cfd_chan_x"],
        "filled": True,
        "node_values": True,
        "range_options": {"auto_range": False, "minimum": 0.0, "maximum": 42.0, "clip_to_range": False},
    }
    cnts["cnt_cfd_vel"].display()
    views.restore_view(view_name="right")
    cam.projection = "orthographic"
    cam.target = [0.0055, 0.062, 0.005]
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.position = [0.40, 0.062, 0.005]
    cam.field = [0.16, 0.09]
    out_cfd = os.path.join(out_img_dir, f"{tag}_cfd_x5p5_velocity.png")
    pic.save_picture(file_name=out_cfd)
    print(f"  [PNG] {out_cfd}", flush=True)

    # Export zoomed bleed slot slice if Case D
    if has_slot:
        cnts["cnt_slot_vel"] = {
            "field": "velocity-magnitude",
            "surfaces_list": ["slot_cut_x"],
            "filled": True,
            "node_values": True,
            "range_options": {"auto_range": False, "minimum": 0.0, "maximum": 42.0, "clip_to_range": False},
        }
        cnts["cnt_slot_vel"].display()
        views.restore_view(view_name="right")
        cam.projection = "orthographic"
        cam.target = [0.0030, 0.0255, 0.0112]
        cam.up_vector = [0.0, 0.0, 1.0]
        cam.position = [0.12, 0.0255, 0.0112]
        cam.field = [0.022, 0.0124]
        out_slot = os.path.join(out_img_dir, f"{tag}_slot_x3_zoom_velocity.png")
        pic.save_picture(file_name=out_slot)
        print(f"  [PNG] {out_slot}", flush=True)

    # Export oblique 3D crossflow streamwise vorticity (fallback vorticity-mag) + airfoil/VG skin
    wing_walls = matching_zones(solver, ("wall_airfoil", "wall_vg", "wall_slot"))
    vort_field = "y-vorticity"
    try:
        cnts["cnt_crossflow_vort"] = {}
        allowed = cnts["cnt_crossflow_vort"].field.allowed_values()
        for cand in ["y-vorticity", "streamwise-vorticity", "helicity", "vorticity-mag"]:
            if cand in allowed:
                vort_field = cand
                break
    except Exception:
        vort_field = "vorticity-mag"

    vmin, vmax = (-8000.0, 8000.0) if "vorticity" in vort_field and "mag" not in vort_field else (0.0, 12000.0)
    cnts["cnt_crossflow_vort"] = {
        "field": vort_field,
        "surfaces_list": ["yz_wake_32", "yz_wake_55", "yz_wake_85"] + wing_walls,
        "filled": True,
        "node_values": True,
        "range_options": {"auto_range": False, "minimum": vmin, "maximum": vmax, "clip_to_range": False},
    }
    cnts["cnt_crossflow_vort"].display()
    views.restore_view(view_name="isometric")
    cam.projection = "perspective"
    cam.target = [0.0, 0.052, 0.010]
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.position = [0.075, 0.140, 0.055]
    cam.field = [0.075, 0.042]
    out_vort = os.path.join(out_img_dir, f"{tag}_crossflow_vortices_3d.png")
    pic.save_picture(file_name=out_vort)
    print(f"  [PNG] {out_vort} ({vort_field})", flush=True)


def compile_urans_movies(p3_dir, anim_dir):
    for label, sub in [
        ("Phase3_CaseD_URANS_A16_VortexShedding", os.path.join(p3_dir, "results_cased", "urans_frames_A16")),
        ("Phase3_CaseD_URANS_A18_VortexShedding", os.path.join(p3_dir, "results_cased", "urans_frames_A18")),
        ("Phase3_CaseC_URANS_A16_VortexShedding", os.path.join(p3_dir, "results_casec", "urans_frames_A16")),
        ("Phase3_CaseB_URANS_A16_VortexShedding", os.path.join(p3_dir, "results_caseb", "urans_frames_A16")),
    ]:
        if not os.path.isdir(sub):
            continue
        frames = sorted(glob.glob(os.path.join(sub, "*.png")))
        if len(frames) > 2:
            # Skip first timestep frame where initial Fluent auto-fit precedes locked camera
            frames = frames[1:]
        if frames:
            save_mp4_or_gif(frames, os.path.join(anim_dir, label), fps=6.0)


def run_phase3_archive():
    arc = os.path.join(PROJ_ROOT, "Project_Results_Archive")
    p2 = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase2_Baseline")
    p3 = os.path.join(PROJ_ROOT, "CFD_Runs", "Phase3_PassiveControl")
    mesh_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase1_CAD_and_Meshes")
    p3_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase3_VG_Cases_BCD")
    p4_img_dir = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase4_CaseA_vs_B_vs_C_vs_D")
    rep_dir = os.path.join(arc, "01_ANSYS_Official_Reports", "Fluent_Simulation_Reports")
    cfdpost_dir = os.path.join(arc, "01_ANSYS_Official_Reports", "CFDPost_Validation_Reports")
    anim_dir = os.path.join(arc, "03_Animations_and_Recordings")
    for d in [mesh_img_dir, p3_img_dir, p4_img_dir, rep_dir, cfdpost_dir, anim_dir]:
        os.makedirs(d, exist_ok=True)

    orig = win_long_path(os.getcwd())
    os.chdir(TMP_DIR)
    solver = launch_fluent_safe(pyfluent, dimension=3, precision="double", processor_count=1, mode="solver")
    cased_vel_frames = []
    try:
        # 1. Phase 3 VG/Slot Meshes
        for tag, mpath in [
            ("CaseB_3D_Medium", os.path.join(p3, "meshes", "CaseB_3D_Medium.msh.h5")),
            ("CaseC_3D_Medium", os.path.join(p3, "meshes", "CaseC_3D_Medium.msh.h5")),
            ("CaseD_3D_Medium", os.path.join(p3, "meshes", "CaseD_3D_Medium.msh.h5")),
            ("CaseD_3D_Fine", os.path.join(p3, "meshes", "CaseD_3D_Fine.msh.h5")),
        ]:
            if os.path.isfile(mpath):
                if not os.path.isfile(os.path.join(mesh_img_dir, f"{tag}_mesh_side.png")):
                    export_mesh_views(solver, mpath, tag, mesh_img_dir, optb_view=False)
                if "Fine" not in tag and not os.path.isfile(os.path.join(mesh_img_dir, f"{tag}_vg_slot_zoom_mesh.png")):
                    render_vg_mesh_zoom(solver, mpath, tag, mesh_img_dir)

        # 2. Steady & Transition-SST Flow Contours + Official Fluent Summary Reports
        cases = [
            ("CaseB_U25_A12", os.path.join(p3, "results_caseb", "optiona_kw-sst-gpu_U25_A12_CaseB_Med.cas.h5"), False, True, False),
            ("CaseB_U25_A14", os.path.join(p3, "results_caseb", "optiona_kw-sst-gpu_U25_A14_CaseB_Med.cas.h5"), True, True, False),
            ("CaseB_U25_A16", os.path.join(p3, "results_caseb", "optiona_kw-sst-gpu_U25_A16_CaseB_Med.cas.h5"), False, False, False),
            ("CaseC_U25_A12", os.path.join(p3, "results_casec", "optiona_kw-sst-gpu_U25_A12_CaseC_Med.cas.h5"), False, True, False),
            ("CaseC_U25_A14", os.path.join(p3, "results_casec", "optiona_kw-sst-gpu_U25_A14_CaseC_Med.cas.h5"), True, True, False),
            ("CaseC_U25_A16", os.path.join(p3, "results_casec", "optiona_kw-sst-gpu_U25_A16_CaseC_Med.cas.h5"), False, False, False),
            ("CaseD_U25_A0",  os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A0_CaseD_Med.cas.h5"),  False, False, False),
            ("CaseD_U25_A4",  os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A4_CaseD_Med.cas.h5"),  False, False, False),
            ("CaseD_U25_A8",  os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A8_CaseD_Med.cas.h5"),  False, False, False),
            ("CaseD_U25_A12", os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A12_CaseD_Med.cas.h5"), True, True, False),
            ("CaseD_U25_A14", os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A14_CaseD_Med.cas.h5"), True, True, True),
            ("CaseD_U25_A16", os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A16_CaseD_Med.cas.h5"), False, False, False),
            ("CaseD_U25_A18", os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A18_CaseD_Med.cas.h5"), True, False, False),
            ("CaseB_TransSST_U25_A14", os.path.join(p3, "results_caseb", "optiona_transition-sst-t4_U25_A14_CaseB_MedTrans.cas.h5"), True, False, False),
            ("CaseC_TransSST_U25_A14", os.path.join(p3, "results_casec", "optiona_transition-sst-t4_U25_A14_CaseC_MedTrans.cas.h5"), True, False, False),
            ("CaseD_TransSST_U25_A14", os.path.join(p3, "results_cased", "optiona_transition-sst-t4_U25_A14_CaseD_MedTrans.cas.h5"), True, True, True),
            ("CaseD_URANS_U25_A16", os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_urans_U25_A16_CaseD_Med.cas.h5"), True, False, False),
        ]
        for tag, cpath, do_rep, ob_vg, has_slot in cases:
            if not os.path.isfile(cpath):
                continue
            vpng = os.path.join(p3_img_dir, f"{tag}_velocity.png")
            if os.path.isfile(vpng):
                imgs = [vpng]
            else:
                imgs = export_case_visuals(
                    solver, cpath, tag, p3_img_dir, out_rep_dir=rep_dir, export_report=do_rep, oblique_vg=ob_vg, optb_view=False
                )
            if tag.startswith("CaseD_U25_A") and "TransSST" not in tag:
                vimgs = [p for p in imgs if p.endswith("_velocity.png")]
                if vimgs:
                    cased_vel_frames.append(vimgs[0])
            if tag.endswith("_A14") and "TransSST" not in tag:
                if not os.path.isfile(os.path.join(p3_img_dir, f"{tag}_crossflow_vortices_3d.png")):
                    render_vg_crossflow_and_slot(solver, cpath, tag, p3_img_dir, has_slot=has_slot)
    finally:
        os.chdir(orig)
        solver.exit()

    # Wait for license release before CFD-Post
    wait_fluent_exit()

    # 3. Compile Case D AoA Contour Movie & URANS Shedding Movies
    if cased_vel_frames:
        save_mp4_or_gif(cased_vel_frames, os.path.join(anim_dir, "Phase3_CaseD_ANSYS_Velocity_0_to_18deg"), fps=1.2)
    compile_urans_movies(p3, anim_dir)

    # 4. Build 2x2 Comparative Summary Boards (Case A vs B vs C vs D) in Phase4_CaseA_vs_B_vs_C_vs_D
    p2_img = os.path.join(arc, "02_Screenshots_ANSYS_and_Flow", "Phase2_Baseline_CaseA")
    make_2x2_grid(
        [
            ("Case A: Smooth Baseline (14 deg)", os.path.join(p2_img, "CaseA_3D_Fine_U25_A14_velocity.png")),
            ("Case B: Cropped-Delta VG (14 deg)", os.path.join(p3_img_dir, "CaseB_U25_A14_velocity.png")),
            ("Case C: Bio-Serrated VG (14 deg)", os.path.join(p3_img_dir, "CaseC_U25_A14_velocity.png")),
            ("Case D: Hybrid VG + Slot (14 deg)", os.path.join(p3_img_dir, "CaseD_U25_A14_velocity.png")),
        ],
        os.path.join(p4_img_dir, "Comparison_A14_Velocity_CaseA_vs_B_vs_C_vs_D.png"),
        suptitle="Midspan CFU (X=0 mm) Velocity Comparison at Stall-Onset (alpha=14 deg, U=25 m/s)",
    )
    make_2x2_grid(
        [
            ("Case A: Smooth Baseline Wall Shear", os.path.join(p2_img, "CaseA_3D_Fine_U25_A14_wall_shear_3d.png")),
            ("Case B: Delta VG Wall Shear", os.path.join(p3_img_dir, "CaseB_U25_A14_wall_shear_3d.png")),
            ("Case C: Serrated VG Wall Shear", os.path.join(p3_img_dir, "CaseC_U25_A14_wall_shear_3d.png")),
            ("Case D: Hybrid VG+Slot Wall Shear", os.path.join(p3_img_dir, "CaseD_U25_A14_wall_shear_3d.png")),
        ],
        os.path.join(p4_img_dir, "Comparison_A14_WallShear_CaseA_vs_B_vs_C_vs_D.png"),
        suptitle="Suction-Surface Wall Shear tau_wy (14 deg k-omega SST, 25 m/s)",
    )
    make_2x2_grid(
        [
            ("Case A: Baseline Trans-SST (14 deg)", os.path.join(p2_img, "CaseA_3D_Med_TransSST_U25_A14_wall_shear_3d.png")),
            ("Case B: Delta VG Trans-SST (14 deg)", os.path.join(p3_img_dir, "CaseB_TransSST_U25_A14_wall_shear_3d.png")),
            ("Case C: Serrated VG Trans-SST (14 deg)", os.path.join(p3_img_dir, "CaseC_TransSST_U25_A14_wall_shear_3d.png")),
            ("Case D: Hybrid+Slot Trans-SST (14 deg)", os.path.join(p3_img_dir, "CaseD_TransSST_U25_A14_wall_shear_3d.png")),
        ],
        os.path.join(p4_img_dir, "Comparison_TransSST_A14_WallShear_CaseA_vs_B_vs_C_vs_D.png"),
        suptitle="Transition-SST Stall & LSB Recovery (14 deg, 25 m/s)",
    )
    make_2x2_grid(
        [
            ("Case B: Delta VG Crossflow Vorticity", os.path.join(p3_img_dir, "CaseB_U25_A14_crossflow_vortices_3d.png")),
            ("Case C: Serrated VG Crossflow Vorticity", os.path.join(p3_img_dir, "CaseC_U25_A14_crossflow_vortices_3d.png")),
            ("Case D: Hybrid+Slot Crossflow Vorticity", os.path.join(p3_img_dir, "CaseD_U25_A14_crossflow_vortices_3d.png")),
            ("Case D: Bleed Slot Cut (X=3.0 mm)", os.path.join(p3_img_dir, "CaseD_U25_A14_slot_x3_zoom_velocity.png")),
        ],
        os.path.join(p4_img_dir, "Comparison_A14_Crossflow_Vortices_CaseB_vs_C_vs_D.png"),
        suptitle="VG Counter-Rotating Wake Vortices (Y=32, 55, 85 mm) & Hybrid Bleed Slot Jet",
    )

    # 5. Official ANSYS CFD-Post HTML Reports for Phase 3 Key Cases
    for rtag, rcas in [
        ("CaseB_DeltaVG_U25_A14", os.path.join(p3, "results_caseb", "optiona_kw-sst-gpu_U25_A14_CaseB_Med.cas.h5")),
        ("CaseC_SerratedVG_U25_A14", os.path.join(p3, "results_casec", "optiona_kw-sst-gpu_U25_A14_CaseC_Med.cas.h5")),
        ("CaseD_HybridVG_U25_A14", os.path.join(p3, "results_cased", "optiona_kw-sst-gpu_U25_A14_CaseD_Med.cas.h5")),
        ("CaseD_HybridVG_TransSST_A14", os.path.join(p3, "results_cased", "optiona_transition-sst-t4_U25_A14_CaseD_MedTrans.cas.h5")),
    ]:
        if os.path.isfile(rcas) and os.path.isfile(CFDPOST_EXE):
            print(f"[CFD-Post Report] Generating {rtag}...", flush=True)
            subprocess.run(
                [CFDPOST_EXE, "-report", "auto", "-outdir", cfdpost_dir, "-name", rtag, win_long_path(rcas)],
                check=False,
            )
            time.sleep(2.0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Export Phase 3 ANSYS visuals, URANS movies, and CFD-Post HTML reports")
    p.add_argument("--phase3", action="store_true")
    p.add_argument("--urans-only", action="store_true")
    args = p.parse_args()
    if args.urans_only:
        compile_urans_movies(
            os.path.join(PROJ_ROOT, "CFD_Runs", "Phase3_PassiveControl"),
            os.path.join(PROJ_ROOT, "Project_Results_Archive", "03_Animations_and_Recordings"),
        )
    else:
        run_phase3_archive()
