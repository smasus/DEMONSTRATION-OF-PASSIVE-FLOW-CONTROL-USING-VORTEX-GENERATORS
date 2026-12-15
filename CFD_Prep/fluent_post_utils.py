"""
Shared PyFluent environment, launch, wall scalar extraction, and force-convergence helpers
used by fluent_2d_driver.py, fluent_3d_driver.py, and fluent_mesh_pipeline.py.
"""
import json
import math
import os
import shlex
import sys


def redirect_temp_to_d():
    """Route TEMP/TMP onto D: project _tmp directory so C: is never burdened."""
    proj_tmp = r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\_tmp"
    os.makedirs(proj_tmp, exist_ok=True)
    os.environ["TEMP"] = proj_tmp
    os.environ["TMP"] = proj_tmp
    return proj_tmp


def ensure_pyfluent_path():
    """Ensure ANSYS v261 bundled PyFluentCore and D: _libs are importable."""
    redirect_temp_to_d()
    libs_dir = r"D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\CFD_Prep\_libs"
    if os.path.isdir(libs_dir) and libs_dir not in sys.path:
        sys.path.insert(0, libs_dir)
    try:
        import ansys.fluent.core  # noqa: F401
        return
    except ImportError:
        pass
    candidates = []
    awp = os.environ.get("AWP_ROOT261")
    if awp:
        candidates.append(
            os.path.join(awp, "commonfiles", "CPython", "3_10", "winx64", "Release", "Ansys", "PyFluentCore")
        )
    candidates.append(
        r"D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\Ansys\PyFluentCore"
    )
    for c in candidates:
        if os.path.isdir(c) and c not in sys.path:
            sys.path.insert(0, c)
            return


def win_long_path(path_str):
    """Expand Windows 8.3 short paths (containing '~') to full long paths cleanly."""
    p = os.path.abspath(path_str)
    if os.name == "nt":
        import ctypes

        buf_len = 32768
        buf = ctypes.create_unicode_buffer(buf_len)
        res = ctypes.windll.kernel32.GetLongPathNameW(p, buf, buf_len)
        if res and res < buf_len:
            p = buf.value
    return p


def launch_fluent_safe(pyfluent, **kwargs):
    """Launch Fluent cleanly on D: temp space with generous startup timeout."""
    redirect_temp_to_d()
    kwargs.setdefault("start_watchdog", False)
    kwargs.setdefault("start_timeout", 180)
    return pyfluent.launch_fluent(**kwargs)


def summarize_forces_out(filepath, window=200):
    """
    Parse *_forces.out history and return final values plus peak-to-peak stability (%)
    over the last `window` samples.
    """
    headers = []
    rows = []
    if not os.path.isfile(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("("):
                if s.startswith("(") and '"' in s:
                    headers = shlex.split(s.strip("()"))
                continue
            parts = s.split()
            try:
                rows.append([float(p) for p in parts])
            except ValueError:
                continue
    if not rows:
        return {}

    last = rows[-1]
    if headers and len(headers) == len(last):
        col_names = headers
    else:
        col_names = [f"col_{i}" for i in range(len(last))]

    tail = rows[-min(window, len(rows)):]
    summary = {"samples": len(rows), "final": dict(zip(col_names, last)), "tail_mean": {}, "tail_band_pct": {}}
    for idx, name in enumerate(col_names):
        vals = [r[idx] for r in tail]
        mean_v = sum(vals) / len(vals)
        span = max(vals) - min(vals)
        summary["tail_mean"][name] = mean_v
        if name.lower() not in ("iteration", "time step", "flow time"):
            denom = max(abs(mean_v), 1e-6)
            summary["tail_band_pct"][name] = (span / denom) * 100.0
    return summary


def get_wall_yplus_stats(solver, wall_zones):
    """Query min, mean, and max wall-y+ over wall_zones cleanly (if field available)."""
    from ansys.fluent.core.field_data_interfaces import ScalarFieldDataRequest

    try:
        info = solver.fields.field_info.get_scalar_fields_info()
    except Exception:
        info = {}
    field_name = "wall-yplus" if "wall-yplus" in info else ("y-plus" if "y-plus" in info else None)
    if field_name is None:
        return {}

    try:
        data = solver.fields.field_data.get_field_data(
            ScalarFieldDataRequest(field_name=field_name, surfaces=wall_zones, node_value=False)
        )
        vals = []
        for wz in wall_zones:
            arr = data[wz]
            if arr is not None and len(arr):
                vals.extend(float(v) for v in arr)
        if not vals:
            return {}
        return {
            "field": field_name,
            "min": min(vals),
            "mean": sum(vals) / len(vals),
            "max": max(vals),
            "n_faces": len(vals),
        }
    except Exception:
        return {}


def export_surface_scalars(
    solver,
    wall_zones,
    out_xy_path,
    chord_axis=0,
    vert_axis=1,
    scalar_field="x-wall-shear",
    aux_z_shear_field=None,
    rotate_body_deg=0.0,
):
    """
    Export 3-column (chord_m, vert_m, scalar_val) for `wall_zones`.
    When `rotate_body_deg != 0` and `aux_z_shear_field` is provided in 3D, rotates centroids
    and vector shear components back into chord-aligned body coordinates.
    """
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    surf_data = solver.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(data_types=[SurfaceDataType.FacesCentroid], surfaces=wall_zones)
    )
    prim_data = solver.fields.field_data.get_field_data(
        ScalarFieldDataRequest(field_name=scalar_field, surfaces=wall_zones, node_value=False)
    )
    aux_data = None
    if aux_z_shear_field and abs(rotate_body_deg) > 1e-6:
        aux_data = solver.fields.field_data.get_field_data(
            ScalarFieldDataRequest(field_name=aux_z_shear_field, surfaces=wall_zones, node_value=False)
        )

    th = math.radians(rotate_body_deg)
    cth, sth = math.cos(th), math.sin(th)
    c_piv, v_piv = 0.030, 0.004125

    rows = []
    for wz in wall_zones:
        cents = surf_data[wz].face_centroids
        pvals = prim_data[wz]
        if cents is None or len(cents) == 0 or len(pvals) == 0:
            continue
        avals = aux_data[wz] if aux_data is not None else None
        for idx, (c, pval) in enumerate(zip(cents, pvals)):
            pos_m, vert_m = float(c[chord_axis]), float(c[vert_axis])
            val = float(pval)
            if abs(rotate_body_deg) > 1e-6:
                dp = pos_m - c_piv
                dv = vert_m - v_piv
                pos_m = c_piv + dp * cth - dv * sth
                vert_m = v_piv + dp * sth + dv * cth
                if avals is not None:
                    val = float(pval) * cth - float(avals[idx]) * sth
            rows.append((pos_m, vert_m, val))

    rows.sort(key=lambda r: r[0])
    with open(out_xy_path, "w", encoding="utf-8") as f:
        f.write(f"# chord_m\tvert_m\t{scalar_field}\n")
        for pos_m, vert_m, val in rows:
            f.write(f"{pos_m:.8e}\t{vert_m:.8e}\t{val:.8e}\n")
    return len(rows)


def write_case_summary(summary_path, payload):
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
