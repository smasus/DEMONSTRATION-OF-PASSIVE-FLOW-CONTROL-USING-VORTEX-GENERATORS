"""
Parameterized ANSYS Fluent 2026 R1 (v261) 2D Baseline Driver (PyFluent)
Targets OptionA_2D_CaseA_Baseline_Surface (Chord = +X, Lift = +Y, Z = 0).

- Automatically detects PyFluentCore and launches 2ddp on CPU (4 cores).
- Automatically splits imported `part-boundary` edge zones into `inlet`, `outlet`,
  `bottom`, `top`, and `wall_airfoil`.
- Exports `.cas.h5`/`.dat.h5`, `_forces.out`, 3-col `_tau_wx.xy`, `_cp.xy`, and
  `_summary.json` (with CL/CD/CM, last-200 stability %, and wall y+ statistics).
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


def _split_and_assign_2d_zones(solver, alpha_deg=14.0):
    """Split single `part-boundary` 2D edge zone into inlet/outlet/bottom/top/wall_airfoil and set farfield types."""
    from ansys.fluent.core.field_data_interfaces import SurfaceDataType, SurfaceFieldDataRequest

    bcs = solver.settings.setup.boundary_conditions
    mz = solver.settings.mesh.modify_zones
    walls = list(bcs.wall.get_object_names())
    if "wall_airfoil" not in walls or "inlet" not in (
        list(bcs.velocity_inlet.get_object_names()) + list(bcs.wall.get_object_names())
    ):
        if "part-boundary" in walls and len(walls) == 1:
            mz.sep_face_zone_angle(face_zone_name="part-boundary", angle=math.radians(40), move_faces=True)
            walls = list(bcs.wall.get_object_names())

        if walls:
            sdata = solver.fields.field_data.get_field_data(
                SurfaceFieldDataRequest(data_types=[SurfaceDataType.Vertices], surfaces=walls)
            )
            verts_by_zone = {
                w: sdata[w].vertices for w in walls if sdata[w].vertices is not None and len(sdata[w].vertices)
            }
            if verts_by_zone:
                g_xmin = min(float(v[:, 0].min()) for v in verts_by_zone.values())
                g_xmax = max(float(v[:, 0].max()) for v in verts_by_zone.values())
                g_ymin = min(float(v[:, 1].min()) for v in verts_by_zone.values())
                g_ymax = max(float(v[:, 1].max()) for v in verts_by_zone.values())
                tol = 1e-3

                groups = {"inlet": [], "outlet": [], "bottom": [], "top": [], "wall_airfoil": []}
                for w, v in verts_by_zone.items():
                    xmin, xmax = float(v[:, 0].min()), float(v[:, 0].max())
                    ymin, ymax = float(v[:, 1].min()), float(v[:, 1].max())
                    if abs(xmin - g_xmin) < tol and abs(xmax - g_xmin) < tol:
                        groups["inlet"].append(w)
                    elif abs(xmin - g_xmax) < tol and abs(xmax - g_xmax) < tol:
                        groups["outlet"].append(w)
                    elif abs(ymin - g_ymin) < tol and abs(ymax - g_ymin) < tol:
                        groups["bottom"].append(w)
                    elif abs(ymin - g_ymax) < tol and abs(ymax - g_ymax) < tol:
                        groups["top"].append(w)
                    else:
                        groups["wall_airfoil"].append(w)

                for target, zlist in groups.items():
                    if not zlist:
                        continue
                    if len(zlist) > 1:
                        mz.merge_zones(zone_names=zlist)
                    cur_walls = set(bcs.wall.get_object_names())
                    kept = [z for z in zlist if z in cur_walls]
                    if kept and kept[0] != target:
                        mz.zone_name(zone_name=kept[0], new_name=target)

    avail = set(
        list(bcs.wall.get_object_names())
        + list(bcs.velocity_inlet.get_object_names())
        + list(bcs.pressure_outlet.get_object_names())
        + list(bcs.symmetry.get_object_names())
    )
    if "inlet" in avail:
        mz.zone_type(zone_names=["inlet"], new_type="velocity-inlet")
    if "outlet" in avail:
        mz.zone_type(zone_names=["outlet"], new_type="pressure-outlet")
    tb = [z for z in ("top", "bottom") if z in avail]
    if tb:
        if abs(alpha_deg) <= 0.1:
            mz.zone_type(zone_names=tb, new_type="symmetry")
        elif alpha_deg > 0.1:
            if "bottom" in avail:
                mz.zone_type(zone_names=["bottom"], new_type="velocity-inlet")
            if "top" in avail:
                mz.zone_type(zone_names=["top"], new_type="pressure-outlet")
        else:
            if "top" in avail:
                mz.zone_type(zone_names=["top"], new_type="velocity-inlet")
            if "bottom" in avail:
                mz.zone_type(zone_names=["bottom"], new_type="pressure-outlet")


def run_2d_case(
    mesh_path,
    u_inf,
    alpha_deg,
    mode="transition-sst-t4",
    iterations=2000,
    out_dir="results_2d",
    tag="",
    save_cas=True,
):
    ensure_pyfluent_path()
    import ansys.fluent.core as pyfluent

    abs_mesh = win_long_path(mesh_path)
    abs_out = win_long_path(out_dir)
    os.makedirs(abs_out, exist_ok=True)
    suffix = f"_{tag}" if tag else ""
    case_tag = f"OptA_2D_{mode}_U{int(round(u_inf))}_A{alpha_deg:g}{suffix}"

    if mode == "kw-sst-gpu":
        print("[Note] Fluent 2D solver does not support -gpu; running kw-sst on 4 CPU cores.")

    orig_cwd = win_long_path(os.getcwd())
    os.chdir(abs_out)
    solver = launch_fluent_safe(
        pyfluent,
        dimension=2,
        precision="double",
        processor_count=4,
        mode="solver",
    )

    try:
        solver.settings.file.read_mesh(file_name=abs_mesh)
        _split_and_assign_2d_zones(solver, alpha_deg=alpha_deg)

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

        ref = solver.settings.setup.reference_values
        ref.area = 0.120
        ref.density = 1.225
        ref.length = 0.120
        ref.velocity = float(u_inf)
        ref.viscosity = 1.7894e-5

        alpha_rad = math.radians(alpha_deg)
        ux = u_inf * math.cos(alpha_rad)
        uy = u_inf * math.sin(alpha_rad)

        turb_spec = (
            "Intermittency, Intensity and Viscosity Ratio"
            if mode == "transition-sst-t4"
            else "Intensity and Viscosity Ratio"
        )
        bcs = solver.settings.setup.boundary_conditions
        for in_name in ("inlet", "bottom"):
            if in_name in bcs.velocity_inlet.get_object_names():
                vin = bcs.velocity_inlet[in_name]
                vin.momentum.velocity_specification_method = "Components"
                vin.momentum.velocity_components = [ux, uy]
                vin.turbulence.turbulence_specification = turb_spec
                vin.turbulence.turbulent_intensity = 0.005
                vin.turbulence.turbulent_viscosity_ratio = 10.0

        for out_name in ("outlet", "top"):
            if out_name in bcs.pressure_outlet.get_object_names():
                pout = bcs.pressure_outlet[out_name]
                pout.momentum.gauge_pressure = 0.0
                pout.turbulence.turbulence_specification = turb_spec
                pout.turbulence.backflow_turbulent_intensity = 0.005
                pout.turbulence.backflow_turbulent_viscosity_ratio = 10.0

        airfoil_walls = [w for w in bcs.wall.get_object_names() if w.startswith("wall_airfoil")]
        rdefs = solver.settings.solution.report_definitions
        rdefs.drag["cd-mon"] = {"zones": airfoil_walls, "force_vector": [math.cos(alpha_rad), math.sin(alpha_rad)]}
        rdefs.lift["cl-mon"] = {"zones": airfoil_walls, "force_vector": [-math.sin(alpha_rad), math.cos(alpha_rad)]}
        rdefs.moment["cm-mon"] = {"zones": airfoil_walls, "mom_center": [0.030, 0.004125]}

        force_file = os.path.join(abs_out, f"{case_tag}_forces.out")
        solver.settings.solution.monitor.report_files["force-history"] = {
            "report_defs": ["cl-mon", "cd-mon", "cm-mon"],
            "file_name": force_file,
        }

        crit = solver.settings.solution.monitor.residual.equations
        for eq in crit.get_object_names():
            crit[eq].absolute_criteria = 1e-5

        solver.settings.solution.initialization.hybrid_initialize()
        solver.settings.solution.run_calculation.iterate(iter_count=iterations)

        if save_cas:
            cas_path = os.path.join(abs_out, f"{case_tag}.cas.h5")
            solver.settings.file.write_case_data(file_name=cas_path)

        xy_path = os.path.join(abs_out, f"{case_tag}_tau_wx.xy")
        cp_path = os.path.join(abs_out, f"{case_tag}_cp.xy")
        n_pts = export_surface_scalars(
            solver, airfoil_walls, xy_path, chord_axis=0, vert_axis=1, scalar_field="x-wall-shear"
        )
        export_surface_scalars(
            solver, airfoil_walls, cp_path, chord_axis=0, vert_axis=1, scalar_field="pressure-coefficient"
        )
        yplus = get_wall_yplus_stats(solver, airfoil_walls)
        forces = summarize_forces_out(force_file, window=200)

        payload = {
            "case_tag": case_tag,
            "mesh": abs_mesh,
            "u_inf": u_inf,
            "alpha_deg": alpha_deg,
            "mode": mode,
            "wall_faces": n_pts,
            "yplus": yplus,
            "forces": forces,
        }
        write_case_summary(os.path.join(abs_out, f"{case_tag}_summary.json"), payload)
        fin = forces.get("final", {})
        print(
            f"[2D Done] {case_tag}: CL={fin.get('cl-mon', float('nan')):.4f} "
            f"CD={fin.get('cd-mon', float('nan')):.4f} "
            f"y+max={yplus.get('max', float('nan')):.2f} -> {xy_path}"
        )
    finally:
        os.chdir(orig_cwd)
        solver.exit()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Parameterized Fluent 2D Baseline Driver (Option A)")
    p.add_argument("--mesh", required=True, help="Path to exported 2D .msh.h5 mesh")
    p.add_argument("--uinf", type=float, default=25.0, help="Freestream velocity (m/s), e.g. 15, 20, 25")
    p.add_argument("--alpha", type=float, default=14.0, help="Angle of attack (deg)")
    p.add_argument(
        "--mode",
        default="transition-sst-t4",
        choices=["kw-sst-cpu", "transition-sst-t4", "kw-sst-gpu"],
        help="Turbulence/execution mode (kw-sst-gpu automatically maps to 4-core CPU in 2D)",
    )
    p.add_argument("--iters", type=int, default=2000)
    p.add_argument("--tag", default="", help="Optional case tag suffix (e.g. Medium, Fine)")
    p.add_argument("--no-cas", action="store_true", help="Skip writing .cas.h5/.dat.h5 checkpoints")
    p.add_argument("--out-dir", default="results_2d")
    args = p.parse_args()
    run_2d_case(
        args.mesh,
        args.uinf,
        args.alpha,
        mode=args.mode,
        iterations=args.iters,
        out_dir=args.out_dir,
        tag=args.tag,
        save_cas=not args.no_cas,
    )
