"""
Parameterized ANSYS Fluent 2026 R1 (v261) 3D CFD Driver (PyFluent)
Supports:
- `--config option-a`: Option A 12 mm periodic slice (Chord=+Y, Lift=+Z, Span=X, A_ref=0.00144 m^2).
- `--config option-b`: Option B 300x300 mm wind tunnel half-span (Y_flow=+Y, Lift=+Z, X_span=0..150 mm, A_ref=0.012 m^2).
- `--alphas 0,4,8,12,14,16,18`: Persistent-session multi-angle sweep with warm-starting across angles.
- `--init-dat <path.dat.h5>`: Warm-start initialization (e.g., initialize Transition-SST or URANS from steady GPU solution).
- `--frame-dir` / `--frame-every`: Automatic zoomed 1080p velocity-contour PNG capture during URANS sweeps.

Exports `.cas.h5`/`.dat.h5`, `_forces.out`, 3-column `_tau_wy.xy` & `_cp.xy`, `_span_channels.csv`, and `_summary.json`.
"""
import argparse
import math
import os

from fluent_post_utils import (
    ensure_pyfluent_path,
    export_surface_scalars,
    get_wall_yplus_stats,
    launch_fluent_safe,
    summarize_forces_out,
    win_long_path,
    write_case_summary,
)


def _match_prefix_zones(zone_names, prefixes):
    return [z for z in zone_names if z.startswith(prefixes)]


def _export_span_channels_csv(solver, wall_zones, out_csv, rotate_body_deg=0.0):
    """Export 5-column (x_span_m, y_chord_m, z_vert_m, tau_wy, cp) for CFD/CFU/span extraction."""
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    surf_data = solver.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(data_types=[SurfaceDataType.FacesCentroid], surfaces=wall_zones)
    )
    tau_data = solver.fields.field_data.get_field_data(
        ScalarFieldDataRequest(field_name="y-wall-shear", surfaces=wall_zones, node_value=False)
    )
    cp_data = solver.fields.field_data.get_field_data(
        ScalarFieldDataRequest(field_name="pressure-coefficient", surfaces=wall_zones, node_value=False)
    )
    z_shear = None
    if abs(rotate_body_deg) > 1e-6:
        z_shear = solver.fields.field_data.get_field_data(
            ScalarFieldDataRequest(field_name="z-wall-shear", surfaces=wall_zones, node_value=False)
        )

    th = math.radians(rotate_body_deg)
    cth, sth = math.cos(th), math.sin(th)
    c_piv, v_piv = 0.030, 0.004125
    rows = []
    for wz in wall_zones:
        cents = surf_data[wz].face_centroids
        tvals = tau_data[wz]
        cvals = cp_data[wz]
        if cents is None or len(cents) == 0:
            continue
        zvals = z_shear[wz] if z_shear is not None else None
        for idx, (c, tv, cv) in enumerate(zip(cents, tvals, cvals)):
            xm, ym, zm = float(c[0]), float(c[1]), float(c[2])
            tau = float(tv)
            if abs(rotate_body_deg) > 1e-6:
                dy = ym - c_piv
                dz = zm - v_piv
                ym = c_piv + dy * cth - dz * sth
                zm = v_piv + dy * sth + dz * cth
                if zvals is not None:
                    tau = float(tv) * cth - float(zvals[idx]) * sth
            rows.append((xm, ym, zm, tau, float(cv)))

    rows.sort(key=lambda r: (r[1], r[0]))
    with open(out_csv, "w", encoding="utf-8") as f:
        f.write("x_span_m,y_chord_m,z_vert_m,tau_wy,cp\n")
        for xm, ym, zm, tau, cv in rows:
            f.write(f"{xm:.8e},{ym:.8e},{zm:.8e},{tau:.8e},{cv:.8e}\n")
    return len(rows)


def _configure_bcs_and_monitors(
    solver,
    config,
    mode,
    u_inf,
    alpha_deg,
    cad_pitch_deg,
    wing_walls,
    endplate_walls,
):
    bcs = solver.settings.setup.boundary_conditions
    ref = solver.settings.setup.reference_values
    ref.density = 1.225
    ref.length = 0.120
    ref.velocity = float(u_inf)
    ref.viscosity = 1.7894e-5

    alpha_rad = math.radians(alpha_deg)
    rdefs = solver.settings.solution.report_definitions
    mon_names = []

    if config == "option-a":
        mz = solver.settings.mesh.modify_zones
        tb_pool = _match_prefix_zones(
            list(bcs.velocity_inlet.get_object_names())
            + list(bcs.pressure_outlet.get_object_names())
            + list(bcs.symmetry.get_object_names()),
            ("top", "bottom"),
        )
        top_z = [z for z in tb_pool if z.startswith("top")]
        bot_z = [z for z in tb_pool if z.startswith("bottom")]
        if abs(alpha_deg) <= 0.1 and tb_pool:
            mz.zone_type(zone_names=tb_pool, new_type="symmetry")
        elif alpha_deg > 0.1 and tb_pool:
            if bot_z:
                mz.zone_type(zone_names=bot_z, new_type="velocity-inlet")
            if top_z:
                mz.zone_type(zone_names=top_z, new_type="pressure-outlet")
        elif alpha_deg < -0.1 and tb_pool:
            if top_z:
                mz.zone_type(zone_names=top_z, new_type="velocity-inlet")
            if bot_z:
                mz.zone_type(zone_names=bot_z, new_type="pressure-outlet")

        turb_spec_a = (
            "Intermittency, Intensity and Viscosity Ratio"
            if mode == "transition-sst-t4"
            else "Intensity and Viscosity Ratio"
        )
        ref.area = 0.00144
        uy = u_inf * math.cos(alpha_rad)
        uz = u_inf * math.sin(alpha_rad)

        for in_name in _match_prefix_zones(bcs.velocity_inlet.get_object_names(), ("inlet", "bottom", "top")):
            vin = bcs.velocity_inlet[in_name]
            vin.momentum.velocity_specification_method = "Components"
            vin.momentum.velocity_components = [0.0, uy, uz]
            vin.turbulence.turbulence_specification = turb_spec_a
            vin.turbulence.turbulent_intensity = 0.005
            vin.turbulence.turbulent_viscosity_ratio = 10.0

        for out_name in _match_prefix_zones(bcs.pressure_outlet.get_object_names(), ("outlet", "top", "bottom")):
            pout = bcs.pressure_outlet[out_name]
            pout.momentum.gauge_pressure = 0.0
            pout.turbulence.turbulence_specification = turb_spec_a
            pout.turbulence.backflow_turbulent_intensity = 0.005
            pout.turbulence.backflow_turbulent_viscosity_ratio = 10.0

        drag_vec = [0.0, math.cos(alpha_rad), math.sin(alpha_rad)]
        lift_vec = [0.0, -math.sin(alpha_rad), math.cos(alpha_rad)]
        rdefs.drag["cd-mon"] = {"zones": wing_walls, "force_vector": drag_vec}
        rdefs.lift["cl-mon"] = {"zones": wing_walls, "force_vector": lift_vec}
        rdefs.moment["cm-mon"] = {
            "zones": wing_walls,
            "mom_center": [0.0, 0.030, 0.004125],
            "mom_axis": [1.0, 0.0, 0.0],
        }
        mon_names = ["cl-mon", "cd-mon", "cm-mon"]
        rotate_body_deg = 0.0

    elif config == "option-b":
        turb_spec_b = (
            "Intermittency, Intensity and Hydraulic Diameter"
            if mode == "transition-sst-t4"
            else "Intensity and Hydraulic Diameter"
        )
        if abs(alpha_deg - cad_pitch_deg) > 1e-3:
            print(
                f"[Note] Option B tunnel walls enforce +Y freestream; CAD wing pitch is {cad_pitch_deg:g} deg "
                f"(--alpha {alpha_deg:g} ignored for tunnel flow direction; pass --cad-pitch for pitched CAD)."
            )
        ref.area = 0.012
        for in_name in _match_prefix_zones(bcs.velocity_inlet.get_object_names(), ("inlet",)):
            vin = bcs.velocity_inlet[in_name]
            vin.momentum.velocity_specification_method = "Components"
            vin.momentum.velocity_components = [0.0, float(u_inf), 0.0]
            vin.turbulence.turbulence_specification = turb_spec_b
            vin.turbulence.turbulent_intensity = 0.005
            vin.turbulence.hydraulic_diameter = 0.30

        for out_name in _match_prefix_zones(bcs.pressure_outlet.get_object_names(), ("outlet",)):
            pout = bcs.pressure_outlet[out_name]
            pout.momentum.gauge_pressure = 0.0
            pout.turbulence.turbulence_specification = turb_spec_b
            pout.turbulence.backflow_turbulent_intensity = 0.005
            pout.turbulence.backflow_hydraulic_diameter = 0.30

        drag_vec = [0.0, 1.0, 0.0]
        lift_vec = [0.0, 0.0, 1.0]
        rdefs.drag["cd-mon"] = {"zones": wing_walls, "force_vector": drag_vec}
        rdefs.lift["cl-mon"] = {"zones": wing_walls, "force_vector": lift_vec}
        rdefs.moment["cm-mon"] = {
            "zones": wing_walls,
            "mom_center": [0.0, 0.030, 0.004125],
            "mom_axis": [1.0, 0.0, 0.0],
        }
        mon_names = ["cl-mon", "cd-mon", "cm-mon"]
        if endplate_walls:
            total_walls = wing_walls + endplate_walls
            rdefs.drag["cd-total-mon"] = {"zones": total_walls, "force_vector": drag_vec}
            rdefs.lift["cl-total-mon"] = {"zones": total_walls, "force_vector": lift_vec}
            rdefs.moment["cm-total-mon"] = {
                "zones": total_walls,
                "mom_center": [0.0, 0.030, 0.004125],
                "mom_axis": [1.0, 0.0, 0.0],
            }
            mon_names.extend(["cl-total-mon", "cd-total-mon", "cm-total-mon"])
        rotate_body_deg = float(cad_pitch_deg)
    else:
        raise ValueError(f"Unsupported config: {config}")

    return mon_names, rotate_body_deg


def _setup_urans_frame_capture(solver):
    bcs = solver.settings.setup.boundary_conditions
    syms = list(bcs.symmetry.get_object_names())
    plane_name = None
    try:
        ps = solver.settings.results.surfaces.plane_surface
        ps.create(name="urans_mid")
        ps["urans_mid"].method = "yz-plane"
        ps["urans_mid"].x = 0.000
        plane_name = "urans_mid"
    except Exception:
        if syms:
            plane_name = syms[0]
    if not plane_name:
        return None
    try:
        lt = solver.settings.results.graphics.lighting
        lt.grid_plane = "disable"
        lt.anti_aliasing = "enable"
    except Exception:
        pass
    pic = solver.settings.results.graphics.picture
    pic.x_resolution = 1600
    pic.y_resolution = 900
    pic.use_window_resolution = False
    solver.settings.results.graphics.contour["urans_vel"] = {
        "field": "velocity-magnitude",
        "surfaces_list": [plane_name],
        "filled": True,
        "node_values": True,
        "range_options": {"auto_range": False, "minimum": 0.0, "maximum": 42.0, "clip_to_range": False},
    }
    return "urans_vel"


def _save_urans_frame(solver, cnt_name, out_png):
    solver.settings.results.graphics.contour[cnt_name].display()
    views = solver.settings.results.graphics.views
    views.auto_scale()
    cam = views.camera
    cam.projection = "orthographic"
    cam.up_vector = [0.0, 0.0, 1.0]
    cam.target = [0.000, 0.11, 0.01]
    cam.position = [0.550, 0.11, 0.01]
    cam.field = [0.36, 0.20]
    solver.settings.results.graphics.picture.save_picture(file_name=out_png)


def run_3d_sweep(
    mesh_path,
    u_inf,
    alphas_deg,
    mode,
    config="option-a",
    cad_pitch_deg=0.0,
    unsteady=False,
    iterations=1500,
    warm_iters=None,
    time_step=1e-4,
    time_steps=2000,
    sub_iters=20,
    out_dir="results_3d",
    tag="",
    save_cas=True,
    init_dat=None,
    frame_dir=None,
    frame_every=0,
):
    ensure_pyfluent_path()
    import ansys.fluent.core as pyfluent

    abs_mesh = win_long_path(mesh_path)
    abs_out = win_long_path(out_dir)
    os.makedirs(abs_out, exist_ok=True)
    abs_init = win_long_path(init_dat) if init_dat else None

    orig_cwd = win_long_path(os.getcwd())
    os.chdir(abs_out)

    if mode == "kw-sst-gpu":
        solver = launch_fluent_safe(
            pyfluent,
            dimension=3,
            precision="double",
            processor_count=1,
            additional_arguments="-gpu",
            mode="solver",
        )
    elif mode == "transition-sst-t4":
        solver = launch_fluent_safe(
            pyfluent,
            dimension=3,
            precision="double",
            processor_count=4,
            mode="solver",
        )
    else:
        os.chdir(orig_cwd)
        raise ValueError(f"Unsupported mode: {mode}")

    try:
        solver.settings.file.read_mesh(file_name=abs_mesh)

        if unsteady:
            solver.settings.setup.general.solver.time = "unsteady-1st-order"
        else:
            solver.settings.setup.general.solver.time = "steady"

        viscous = solver.settings.setup.models.viscous
        if mode == "transition-sst-t4":
            viscous.model = "transition-sst"
        else:
            viscous.model = "k-omega"
            viscous.k_omega_model = "sst"

        air = solver.settings.setup.materials.fluid["air"]
        air.density.value = 1.225
        air.viscosity.value = 1.7894e-5

        bcs = solver.settings.setup.boundary_conditions
        all_walls = list(bcs.wall.get_object_names())
        wing_walls = _match_prefix_zones(all_walls, ("wall_airfoil", "wall_vg", "wall_slot"))
        airfoil_walls = _match_prefix_zones(all_walls, ("wall_airfoil",))
        endplate_walls = _match_prefix_zones(all_walls, ("wall_endplate",))

        crit = solver.settings.solution.monitor.residual.equations
        for eq in crit.get_object_names():
            crit[eq].absolute_criteria = 1e-5

        suffix = f"_{tag}" if tag else ""
        urans_tag = "_urans" if unsteady else ""
        rf = solver.settings.solution.monitor.report_files

        for idx, alpha_deg in enumerate(alphas_deg):
            case_tag = f"{config.replace('-', '')}_{mode}{urans_tag}_U{int(round(u_inf))}_A{alpha_deg:g}{suffix}"
            mon_names, rotate_body_deg = _configure_bcs_and_monitors(
                solver, config, mode, u_inf, alpha_deg, cad_pitch_deg, wing_walls, endplate_walls
            )

            # Reset clean per-angle report file (never append prior angle's iterations)
            for old_key in list(rf.get_object_names()):
                if old_key.startswith("force-history"):
                    try:
                        rf.delete(object_name=old_key)
                    except Exception:
                        pass
            force_file = os.path.join(abs_out, f"{case_tag}_forces.out")
            if os.path.isfile(force_file):
                os.remove(force_file)
            rep_key = f"force-history-{idx}"
            rf[rep_key] = {"report_defs": mon_names, "file_name": force_file}

            if idx == 0:
                if abs_init and os.path.isfile(abs_init):
                    solver.settings.solution.initialization.hybrid_initialize()
                    try:
                        solver.settings.file.read_data(file_name=abs_init)
                        print(f"[Warm-Init] Loaded data from {abs_init}", flush=True)
                    except Exception as exc:
                        print(f"[Warm-Init Note] Fallback to hybrid_initialize ({exc})", flush=True)
                else:
                    solver.settings.solution.initialization.hybrid_initialize()
            else:
                print(f"[Warm-Start] Continuing {case_tag} from A={alphas_deg[idx - 1]:g} deg flowfield", flush=True)

            if unsteady:
                tc = solver.settings.solution.run_calculation.transient_controls
                tc.time_step_size = float(time_step)
                tc.max_iter_per_time_step = int(sub_iters)
                if frame_dir and frame_every > 0:
                    abs_fdir = win_long_path(frame_dir)
                    os.makedirs(abs_fdir, exist_ok=True)
                    cnt_name = _setup_urans_frame_capture(solver)
                    done_steps = 0
                    while done_steps < int(time_steps):
                        step_chunk = min(int(frame_every), int(time_steps) - done_steps)
                        tc.time_step_count = int(step_chunk)
                        solver.settings.solution.run_calculation.calculate()
                        done_steps += step_chunk
                        if cnt_name:
                            _save_urans_frame(
                                solver,
                                cnt_name,
                                os.path.join(abs_fdir, f"{case_tag}_step{done_steps:04d}.png"),
                            )
                else:
                    tc.time_step_count = int(time_steps)
                    solver.settings.solution.run_calculation.calculate()
            else:
                n_iters = int(warm_iters if (idx > 0 and warm_iters is not None) else iterations)
                solver.settings.solution.run_calculation.iterate(iter_count=n_iters)

            if save_cas:
                cas_path = os.path.join(abs_out, f"{case_tag}.cas.h5")
                solver.settings.file.write_case_data(file_name=cas_path)

            n_pts = 0
            yplus = {}
            if airfoil_walls:
                xy_path = os.path.join(abs_out, f"{case_tag}_tau_wy.xy")
                cp_path = os.path.join(abs_out, f"{case_tag}_cp.xy")
                span_csv = os.path.join(abs_out, f"{case_tag}_span_channels.csv")
                n_pts = export_surface_scalars(
                    solver,
                    airfoil_walls,
                    xy_path,
                    chord_axis=1,
                    vert_axis=2,
                    scalar_field="y-wall-shear",
                    aux_z_shear_field="z-wall-shear",
                    rotate_body_deg=rotate_body_deg,
                )
                export_surface_scalars(
                    solver,
                    airfoil_walls,
                    cp_path,
                    chord_axis=1,
                    vert_axis=2,
                    scalar_field="pressure-coefficient",
                    rotate_body_deg=rotate_body_deg,
                )
                _export_span_channels_csv(solver, airfoil_walls, span_csv, rotate_body_deg=rotate_body_deg)
                yplus = get_wall_yplus_stats(solver, wing_walls if wing_walls else airfoil_walls)

            forces = summarize_forces_out(force_file, window=200)
            payload = {
                "case_tag": case_tag,
                "mesh": abs_mesh,
                "config": config,
                "u_inf": u_inf,
                "alpha_deg": alpha_deg,
                "mode": mode,
                "unsteady": unsteady,
                "wall_faces": n_pts,
                "yplus": yplus,
                "forces": forces,
            }
            write_case_summary(os.path.join(abs_out, f"{case_tag}_summary.json"), payload)
            fin = forces.get("final", {})
            print(
                f"[3D Done] {case_tag}: CL={fin.get('cl-mon', float('nan')):.4f} "
                f"CD={fin.get('cd-mon', float('nan')):.4f} "
                f"y+max={yplus.get('max', float('nan')):.2f} (n={n_pts})",
                flush=True,
            )
    finally:
        os.chdir(orig_cwd)
        solver.exit()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Parameterized Fluent 3D Driver (Option A & Option B)")
    p.add_argument("--mesh", required=True, help="Path to 3D .msh / .msh.h5")
    p.add_argument("--config", default="option-a", choices=["option-a", "option-b"], help="Domain configuration")
    p.add_argument("--uinf", type=float, default=25.0, help="Freestream velocity (m/s), e.g. 15, 20, 25")
    p.add_argument("--alpha", type=float, default=14.0, help="Single angle of attack (deg)")
    p.add_argument("--alphas", default=None, help="Comma-separated AoA list for warm-started single-session sweep")
    p.add_argument("--cad-pitch", type=float, default=0.0, help="Geometric wing pitch in Option B CAD (deg)")
    p.add_argument("--mode", default="kw-sst-gpu", choices=["kw-sst-gpu", "transition-sst-t4"])
    p.add_argument("--unsteady", action="store_true", help="Use URANS (default dt=1e-4 s) for post-stall runs")
    p.add_argument("--iters", type=int, default=1500, help="Steady iterations (first angle)")
    p.add_argument("--warm-iters", type=int, default=None, help="Iterations for warm-started angles (default: --iters)")
    p.add_argument("--dt", type=float, default=1e-4, help="Unsteady time step size (s)")
    p.add_argument("--tsteps", type=int, default=2000, help="Unsteady time step count")
    p.add_argument("--subiters", type=int, default=20, help="Max iterations per unsteady time step")
    p.add_argument("--init-dat", default=None, help="Optional .dat.h5 file for warm-start initialization")
    p.add_argument("--frame-dir", default=None, help="Optional directory to save URANS PNG frames")
    p.add_argument("--frame-every", type=int, default=0, help="Save a URANS velocity PNG every N time steps")
    p.add_argument("--tag", default="", help="Optional case tag suffix (e.g. Coarse, Medium, Fine)")
    p.add_argument("--no-cas", action="store_true", help="Skip writing .cas.h5/.dat.h5 checkpoints")
    p.add_argument("--out-dir", default="results_3d")
    args = p.parse_args()

    alpha_list = [float(x) for x in args.alphas.split(",") if x.strip()] if args.alphas else [args.alpha]
    run_3d_sweep(
        args.mesh,
        args.uinf,
        alpha_list,
        args.mode,
        config=args.config,
        cad_pitch_deg=args.cad_pitch,
        unsteady=args.unsteady,
        iterations=args.iters,
        warm_iters=args.warm_iters,
        time_step=args.dt,
        time_steps=args.tsteps,
        sub_iters=args.subiters,
        out_dir=args.out_dir,
        tag=args.tag,
        save_cas=not args.no_cas,
        init_dat=args.init_dat,
        frame_dir=args.frame_dir,
        frame_every=args.frame_every,
    )
