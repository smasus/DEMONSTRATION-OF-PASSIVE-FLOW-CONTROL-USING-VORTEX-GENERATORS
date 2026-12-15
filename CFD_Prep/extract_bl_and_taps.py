"""
Extract Boundary Layer Thickness (delta_99 at x/c = 0.15 and 0.20) and Pressure Tap
Cp predictions (U1..U10, L1..L4) from a converged 2D or 3D Fluent .cas.h5 / .dat.h5 case.
"""
import argparse
import json
import math
import os

from fluent_post_utils import (
    ensure_pyfluent_path,
    launch_fluent_safe,
    win_long_path,
)

# 14 Experimental Taps from WindTunnel_Test_Matrix_and_PressureTaps.md (chord=0.120 m)
TAP_SPECS = [
    ("U1", "upper", 0.025, -0.0030, 0.00242, 0.00367),
    ("U2", "upper", 0.060, 0.0030, 0.00643, 0.00587),
    ("U3", "upper", 0.100, -0.0045, 0.01117, 0.00766),
    ("U4", "upper", 0.150, 0.0045, 0.01720, 0.00929),
    ("U5", "upper", 0.250, 0.0060, 0.02947, 0.01123),
    ("U6", "upper", 0.350, -0.0060, 0.04182, 0.01186),
    ("U7", "upper", 0.500, 0.0060, 0.06014, 0.01102),
    ("U8", "upper", 0.650, -0.0060, 0.07828, 0.00892),
    ("U9", "upper", 0.800, 0.0060, 0.09628, 0.00580),
    ("U10", "upper", 0.920, -0.0060, 0.11056, 0.00262),
    ("L1", "lower", 0.050, 0.0000, 0.00674, -0.00308),
    ("L2", "lower", 0.200, -0.0030, 0.02469, -0.00325),
    ("L3", "lower", 0.450, 0.0030, 0.05393, -0.00193),
    ("L4", "lower", 0.750, 0.0000, 0.08971, -0.00061),
]


def naca4412_upper_point_and_normal(xc, chord=0.120, cad_pitch_deg=0.0):
    """Exact NACA 4412 upper-surface (s_m, z_m) and outward unit normal (ns, nz), optionally pitched by -cad_pitch_deg."""
    m, p, t = 0.04, 0.40, 0.12

    def _upper(u):
        yt = 5.0 * t * (0.2969 * math.sqrt(max(u, 1e-12)) - 0.1260 * u - 0.3516 * u**2 + 0.2843 * u**3 - 0.1015 * u**4)
        if u < p:
            yc = (m / p**2) * (2.0 * p * u - u**2)
            dyc = (2.0 * m / p**2) * (p - u)
        else:
            yc = (m / (1.0 - p) ** 2) * ((1.0 - 2.0 * p) + 2.0 * p * u - u**2)
            dyc = (2.0 * m / (1.0 - p) ** 2) * (p - u)
        th = math.atan(dyc)
        return (u - yt * math.sin(th)) * chord, (yc + yt * math.cos(th)) * chord

    eps = 1e-4
    s0, z0 = _upper(xc)
    sm, zm = _upper(max(1e-5, xc - eps))
    sp, zp = _upper(min(0.9999, xc + eps))
    ds, dz = sp - sm, zp - zm
    mag = math.hypot(ds, dz)
    # Outward normal on upper surface: rotate tangent (ds, dz) by +90 deg -> (-dz, ds)/mag
    ns, nz = -dz / mag, ds / mag
    if abs(cad_pitch_deg) > 1e-6:
        th = math.radians(-cad_pitch_deg)
        cth, sth = math.cos(th), math.sin(th)
        c_piv, v_piv = 0.030, 0.004125
        dy, dv = s0 - c_piv, z0 - v_piv
        s0 = c_piv + dy * cth - dv * sth
        z0 = v_piv + dy * sth + dv * cth
        ns, nz = ns * cth - nz * sth, ns * sth + nz * cth
    return (s0, z0), (ns, nz)


def _classify_cp_csv(span_csv_path):
    """Extract upper/lower points per channel (cfu, cfd, span_avg) from *_span_channels.csv."""
    import csv
    channels = {"cfu": ([], []), "cfd": ([], []), "span_avg": ([], [])}
    with open(span_csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            xs = float(row["x_span_m"])
            pos = float(row["y_chord_m"])
            vert = float(row["z_vert_m"])
            cp = float(row["cp"])
            u = max(0.0, min(1.0, pos / 0.120))
            yc = ((0.04 / 0.16) * (0.8 * u - u**2) if u < 0.4 else (0.04 / 0.36) * (0.2 + 0.8 * u - u**2)) * 0.120
            side_idx = 0 if vert >= yc else 1
            channels["span_avg"][side_idx].append((pos, cp))
            if abs(xs) <= 0.0010:
                channels["cfu"][side_idx].append((pos, cp))
            elif abs(xs) >= 0.0042:
                channels["cfd"][side_idx].append((pos, cp))
    return channels


def _taps_from_pools(up_pts, lo_pts):
    out = []
    for tap_id, surf, xc, _, y_m, _ in TAP_SPECS:
        pool = up_pts if surf == "upper" else lo_pts
        if pool:
            nearest = min(pool, key=lambda r: abs(r[0] - y_m))
            out.append({"tap": tap_id, "surface": surf, "x/c": xc, "cp": round(nearest[1], 4)})
    return out


def extract_metrics(
    case_path,
    u_inf,
    dim=3,
    stations=(0.15, 0.20, 0.30, 0.50, 0.80),
    x_spans=(0.000, 0.0055),
    cp_xy_path=None,
    span_csv_path=None,
    cad_pitch_deg=0.0,
    out_json=None,
):
    ensure_pyfluent_path()
    import ansys.fluent.core as pyfluent
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    abs_case = win_long_path(case_path)
    out_dir = os.path.dirname(abs_case)
    orig_cwd = win_long_path(os.getcwd())
    os.chdir(out_dir)

    import subprocess, time
    for _ in range(15):
        chk = subprocess.run(["tasklist", "/FI", "IMAGENAME eq fl2610.exe"], capture_output=True, text=True)
        if "fl2610.exe" not in (chk.stdout or ""):
            break
        time.sleep(1.0)

    solver = launch_fluent_safe(
        pyfluent,
        dimension=dim,
        precision="double",
        processor_count=1 if dim == 3 else 4,
        mode="solver",
    )
    results = {
        "case": abs_case,
        "u_inf": u_inf,
        "dim": dim,
        "bl_profiles": {},
        "bl_by_span": {},
        "taps_cp": [],
        "taps_cp_channels": {},
    }
    try:
        solver.settings.file.read_case_data(file_name=abs_case)
        rakes = solver.settings.results.surfaces.rake_surface
        span_list = [0.0] if dim == 2 else list(x_spans)
        rake_names = []
        rake_meta = {}
        for xs in span_list:
            for xc in stations:
                (s0, z0), (ns, nz) = naca4412_upper_point_and_normal(xc, cad_pitch_deg=cad_pitch_deg)
                d_end = 0.012  # 12 mm normal survey height to capture outer inviscid edge
                if dim == 2:
                    p0 = [s0 + 1e-6 * ns, z0 + 1e-6 * nz]
                    p1 = [s0 + d_end * ns, z0 + d_end * nz]
                else:
                    p0 = [float(xs), s0 + 1e-6 * ns, z0 + 1e-6 * nz]
                    p1 = [float(xs), s0 + d_end * ns, z0 + d_end * nz]
                s_tag = f"x{int(round(xs * 10000))}".replace("-", "m")
                rname = f"bl_{s_tag}_xc{int(round(xc * 1000))}"
                rakes[rname] = {"p0": p0, "p1": p1, "number_of_points": 140}
                rake_names.append(rname)
                rake_meta[rname] = (xs, xc, s0, z0, ns, nz)

        sdata = solver.fields.field_data.get_field_data(
            SurfaceFieldDataRequest(data_types=[SurfaceDataType.Vertices], surfaces=rake_names)
        )
        vmag_data = solver.fields.field_data.get_field_data(
            ScalarFieldDataRequest(field_name="velocity-magnitude", surfaces=rake_names, node_value=True)
        )

        for rname in rake_names:
            xs, xc, s0, z0, ns, nz = rake_meta[rname]
            verts = sdata[rname].vertices
            vmags = vmag_data[rname]
            if verts is None or len(verts) == 0 or len(vmags) == 0:
                continue
            pts = []
            for v, vm in zip(verts, vmags):
                if dim == 2:
                    dist = math.hypot(float(v[0]) - s0, float(v[1]) - z0)
                else:
                    dist = math.hypot(float(v[1]) - s0, float(v[2]) - z0)
                pts.append((dist * 1000.0, float(vm)))  # distance in mm
            pts.sort(key=lambda t: t[0])

            # Compute displacement/momentum integrand + boundary layer thickness delta_99
            u_edge = max(p[1] for p in pts)
            target = 0.99 * u_edge
            delta_99_mm = None
            for idx in range(len(pts) - 1):
                y0, u0 = pts[idx]
                y1, u1 = pts[idx + 1]
                if u0 < target <= u1:
                    frac = (target - u0) / max(u1 - u0, 1e-12)
                    delta_99_mm = y0 + frac * (y1 - y0)
                    break
            if delta_99_mm is None and pts[-1][1] >= target:
                delta_99_mm = pts[-1][0]

            # Near-wall fullness index U(0.5 mm) / U_edge and momentum thickness theta (mm)
            u_05 = next((u for y, u in pts if y >= 0.5), pts[-1][1])
            theta_mm = 0.0
            delta_star_mm = 0.0
            max_y = delta_99_mm if delta_99_mm else pts[-1][0]
            for idx in range(len(pts) - 1):
                y0, u0 = pts[idx]
                y1, u1 = pts[idx + 1]
                if y0 > max_y:
                    break
                dy = y1 - y0
                f0 = u0 / max(u_edge, 1e-9)
                f1 = u1 / max(u_edge, 1e-9)
                delta_star_mm += 0.5 * ((1.0 - f0) + (1.0 - f1)) * dy
                theta_mm += 0.5 * (f0 * (1.0 - f0) + f1 * (1.0 - f1)) * dy
            shape_h = (delta_star_mm / theta_mm) if theta_mm > 1e-9 else None

            span_key = f"x={xs*1000.0:.2f}mm"
            entry = {
                "wall_mm": [round(s0 * 1000.0, 3), round(z0 * 1000.0, 3)],
                "u_edge_ms": round(u_edge, 4),
                "u_at_0p5mm_over_uedge": round(u_05 / max(u_edge, 1e-9), 4),
                "delta_99_mm": round(delta_99_mm, 4) if delta_99_mm is not None else None,
                "theta_mm": round(theta_mm, 4),
                "shape_factor_H": round(shape_h, 3) if shape_h is not None else None,
                "h_vg_over_delta": round(2.4 / delta_99_mm, 3) if delta_99_mm and delta_99_mm > 0 else None,
            }
            results["bl_by_span"].setdefault(span_key, {})[f"x/c={xc:.2f}"] = entry
            if xs == span_list[0]:
                results["bl_profiles"][f"x/c={xc:.2f}"] = entry
    finally:
        os.chdir(orig_cwd)
        solver.exit()

    # Sample Cp at 14 experimental tap coordinates from *_span_channels.csv or *_cp.xy
    if span_csv_path and os.path.isfile(span_csv_path):
        ch = _classify_cp_csv(span_csv_path)
        for cname, (up_p, lo_p) in ch.items():
            results["taps_cp_channels"][cname] = _taps_from_pools(up_p, lo_p)
        results["taps_cp"] = results["taps_cp_channels"].get("span_avg", [])
    elif cp_xy_path and os.path.isfile(cp_xy_path):
        up_pts, lo_pts = [], []
        with open(cp_xy_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                pos, vert, cp = map(float, line.split()[:3])
                u = max(0.0, min(1.0, pos / 0.120))
                yc = ((0.04 / 0.16) * (0.8 * u - u**2) if u < 0.4 else (0.04 / 0.36) * (0.2 + 0.8 * u - u**2)) * 0.120
                if vert >= yc:
                    up_pts.append((pos, cp))
                else:
                    lo_pts.append((pos, cp))
        results["taps_cp"] = _taps_from_pools(up_pts, lo_pts)

    if out_json:
        os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Extract BL delta_99, shape factor H, and 14-tap Cp from converged Fluent case")
    p.add_argument("--case", required=True, help="Path to converged .cas.h5")
    p.add_argument("--uinf", type=float, default=25.0)
    p.add_argument("--dim", type=int, default=3, choices=[2, 3])
    p.add_argument("--xspan", type=float, default=None, help="Single spanwise slice (m) override")
    p.add_argument("--xspans", default="0.000,0.0055", help="Comma-separated spanwise slices (m), e.g. CFU=0.000, CFD=0.0055")
    p.add_argument("--stations", default="0.15,0.20,0.30,0.50,0.80", help="Comma-separated x/c stations")
    p.add_argument("--cp-xy", default=None, help="Optional companion *_cp.xy for 14-tap Cp extraction")
    p.add_argument("--span-csv", default=None, help="Optional companion *_span_channels.csv for CFU/CFD/Avg Cp extraction")
    p.add_argument("--cad-pitch", type=float, default=0.0, help="Geometric wing pitch in Option B CAD (deg)")
    p.add_argument("--out", default=None, help="Output JSON summary path")
    args = p.parse_args()
    stations = tuple(float(s.strip()) for s in args.stations.split(",") if s.strip())
    if args.xspan is not None:
        x_spans = (args.xspan,)
    else:
        x_spans = tuple(float(s.strip()) for s in args.xspans.split(",") if s.strip())
    extract_metrics(
        args.case,
        args.uinf,
        dim=args.dim,
        stations=stations,
        x_spans=x_spans,
        cp_xy_path=args.cp_xy,
        span_csv_path=args.span_csv,
        cad_pitch_deg=args.cad_pitch,
        out_json=args.out,
    )
