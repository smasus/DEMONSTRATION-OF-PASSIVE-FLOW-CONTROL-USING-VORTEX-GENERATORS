"""
Automated ANSYS Fluent 2026 R1 (v261) Meshing Pipeline (PyFluent)
Generates ready-to-solve `.msh.h5` meshes from the CAD Parasolid (`.x_t`) fluid domains:
- `optiona-2d`: 2D Meshing workflow with global sizing + 20-layer inflation (`FirstLayerHeight=0.0117 mm`).
- `optiona-3d`: 3D Watertight Geometry with BOI wake refinement (`boi_wake` / `origin-wall`), VG/slot
  face refinement, airfoil + VG/slot boundary layers, poly-hexcore volume mesh.
- `optionb-3d`: 3D Wind Tunnel half-span Watertight Geometry with BOI wake refinement, airfoil +
  endplate refinement and boundary layers, poly-hexcore volume mesh.

Stages CAD copies in a temporary working folder so no `.fmd` or `FM_*` artifacts are left
inside the source `CAD_Files` / `CFD_Prep` directories, and handles output paths with spaces cleanly.
"""
import argparse
import os
import shutil
import sys
import tempfile


from fluent_post_utils import ensure_pyfluent_path as _ensure_pyfluent_path
from fluent_post_utils import launch_fluent_safe as _launch_meshing_safe_base
from fluent_post_utils import win_long_path as _win_long_path


def _launch_meshing_safe(pyfluent, procs=4):
    return _launch_meshing_safe_base(
        pyfluent,
        mode="meshing",
        precision="double",
        processor_count=procs,
    )


def _match_prefix(names, prefixes):
    return [n for n in names if n.startswith(prefixes)]


def _mesh_optiona_2d(
    meshing,
    cad_path,
    out_msh_path,
    min_size=0.10,
    max_size=40.0,
    curvature_angle=3.0,
    bl_layers=20,
    first_height=0.0117,
):
    print("[Mesh 2D] InitializeWorkflow & Load CAD...", flush=True)
    meshing.workflow.InitializeWorkflow(WorkflowType=r"2D Meshing")
    tload = meshing.workflow.TaskObject["Load CAD Geometry"]
    tload.Arguments.set_state({"LengthUnit": "mm", "FileName": cad_path.replace("\\", "/")})
    tload.Execute()

    meshing.workflow.TaskObject["Update Regions"].Execute()
    meshing.workflow.TaskObject["Update Boundaries"].Execute()

    print(
        f"[Mesh 2D] Global Sizing (Min={min_size}, Max={max_size}, CurvAng={curvature_angle}) & {bl_layers} only-walls BL layers...",
        flush=True,
    )
    tdgs = meshing.workflow.TaskObject["Define Global Sizing"]
    tdgs.Arguments.set_state(
        {
            "MinSize": float(min_size),
            "MaxSize": float(max_size),
            "GrowthRate": 1.15,
            "SizeFunctions": "Curvature & Proximity",
            "CurvatureNormalAngle": float(curvature_angle),
            "CellsPerGap": 2.0,
        }
    )
    tdgs.Execute()

    meshing.workflow.TaskObject["Add Local Sizing"].Execute()

    tbl = meshing.workflow.TaskObject["Add 2D Boundary Layers"]
    tbl.Arguments.set_state(
        {
            "AddChild": "yes",
            "BLControlName": "bl_2d",
            "OffsetMethodType": "uniform",
            "NumberOfLayers": int(bl_layers),
            "Rate": 1.18,
            "FirstLayerHeight": float(first_height),
            "GrowOn": "only-walls",
        }
    )
    tbl.AddChildAndUpdate()

    print("[Mesh 2D] Generate Surface Mesh & Export .msh.h5...", flush=True)
    meshing.workflow.TaskObject["Generate the Surface Mesh"].Execute()
    meshing.tui.report.mesh_size()

    texp = meshing.workflow.TaskObject["Export Fluent 2D Mesh"]
    texp.Arguments.set_state({"FileName": out_msh_path.replace("\\", "/")})
    texp.Execute()


def _get_imported_labels(meshing):
    """Retrieve CAD Named Selection labels exposed by Watertight AddLocalSizingWTM."""
    try:
        als_inst = meshing.meshing.AddLocalSizingWTM.create_instance()
        return list(als_inst.BOIFaceLabelList.allowed_values() or [])
    except Exception:
        return []


def _add_boi_sizing(tals, avail_labels, boi_size):
    boi_labels = [l for l in avail_labels if l.startswith("boi_wake")]
    if not boi_labels:
        tals.Arguments.set_state(
            {
                "AddChild": "yes",
                "BOIControlName": "boi_wake_ctrl",
                "BOIExecution": "Body Of Influence",
                "BOISize": float(boi_size),
                "BOIZoneorLabel": "zone",
                "BOIFaceZoneList": ["origin-wall"],
            }
        )
        tals.AddChildAndUpdate()
        print("  Added BOI on fallback zone origin-wall", flush=True)
        return
    tals.Arguments.set_state(
        {
            "AddChild": "yes",
            "BOIControlName": "boi_wake_ctrl",
            "BOIExecution": "Body Of Influence",
            "BOISize": float(boi_size),
            "BOIZoneorLabel": "label",
            "BOIFaceLabelList": boi_labels,
        }
    )
    tals.AddChildAndUpdate()
    print(f"  Added BOI ({boi_size} mm) on {len(boi_labels)} boi_wake* labels", flush=True)


def _mesh_optiona_3d(
    meshing,
    cad_path,
    tmp_msh_name,
    boi_size=1.8,
    airfoil_size=0.8,
    vg_size=0.12,
    min_size=0.09,
    max_size=60.0,
    cells_per_gap=4,
    bl_layers=20,
    first_height=0.0117,
):
    print("[Mesh OptA-3D] Import Geometry...", flush=True)
    meshing.workflow.InitializeWorkflow(WorkflowType=r"Watertight Geometry")
    t1 = meshing.workflow.TaskObject["Import Geometry"]
    t1.Arguments.set_state(
        {"FileFormat": "CAD", "ImportType": "Single File", "LengthUnit": "mm", "FileName": cad_path.replace("\\", "/")}
    )
    t1.Execute()

    print("[Mesh OptA-3D] Add Local Sizing (BOI + VG/slot + airfoil)...", flush=True)
    avail_labels = _get_imported_labels(meshing)
    tals = meshing.workflow.TaskObject["Add Local Sizing"]
    _add_boi_sizing(tals, avail_labels, boi_size)

    vg_labels = [l for l in avail_labels if l.startswith(("wall_vg", "wall_slot"))]
    if vg_labels:
        tals.Arguments.set_state(
            {
                "AddChild": "yes",
                "BOIControlName": "vg_slot_sz",
                "BOIExecution": "Face Size",
                "BOISize": float(vg_size),
                "BOIZoneorLabel": "label",
                "BOIFaceLabelList": vg_labels,
            }
        )
        tals.AddChildAndUpdate()
        print(f"  Added vg_slot_sz ({vg_size} mm) on {len(vg_labels)} labels", flush=True)

    af_labels = [l for l in avail_labels if l.startswith("wall_airfoil")]
    if af_labels:
        tals.Arguments.set_state(
            {
                "AddChild": "yes",
                "BOIControlName": "airfoil_sz",
                "BOIExecution": "Face Size",
                "BOISize": float(airfoil_size),
                "BOIZoneorLabel": "label",
                "BOIFaceLabelList": af_labels,
            }
        )
        tals.AddChildAndUpdate()
        print(f"  Added airfoil_sz ({airfoil_size} mm) on {len(af_labels)} labels", flush=True)

    print("[Mesh OptA-3D] Generate Surface Mesh...", flush=True)
    tsurf = meshing.workflow.TaskObject["Generate the Surface Mesh"]
    tsurf.Arguments.set_state(
        {
            "CFDSurfaceMeshControls": {
                "MinSize": float(min_size),
                "MaxSize": float(max_size),
                "SizeFunctions": "Curvature & Proximity",
                "CellsPerGap": int(cells_per_gap),
            }
        }
    )
    tsurf.Execute()

    print("[Mesh OptA-3D] Describe Geometry & Update Boundaries...", flush=True)
    tdesc = meshing.workflow.TaskObject["Describe Geometry"]
    tdesc.Arguments.set_state(
        {"SetupType": "The geometry consists of only fluid regions with no voids", "CappingRequired": "No"}
    )
    tdesc.Execute()

    meshing.workflow.TaskObject["Update Boundaries"].Execute()
    # Enforce intended Option A boundary types across split CAD faces
    meshing.tui.boundary.manage.type(["inlet*", "bottom*"], "velocity-inlet")
    meshing.tui.boundary.manage.type(["outlet*", "top*"], "pressure-outlet")
    meshing.tui.boundary.manage.type(["sym_left*", "sym_right*"], "symmetry")

    print("[Mesh OptA-3D] Add Boundary Layers...", flush=True)
    tbl = meshing.workflow.TaskObject["Add Boundary Layers"]
    if af_labels:
        tbl.Arguments.set_state(
            {
                "AddChild": "yes",
                "BLControlName": "bl_airfoil",
                "OffsetMethodType": "uniform",
                "NumberOfLayers": int(bl_layers),
                "Rate": 1.18,
                "FirstHeight": float(first_height),
                "FaceScope": {"GrowOn": "selected-labels", "RegionsType": "fluid-regions"},
                "BlLabelList": af_labels,
            }
        )
        tbl.AddChildAndUpdate()
        print(f"  Added bl_airfoil ({bl_layers} layers, {first_height} mm)", flush=True)

    if vg_labels:
        tbl.Arguments.set_state(
            {
                "AddChild": "yes",
                "BLControlName": "bl_vg_slot",
                "OffsetMethodType": "uniform",
                "NumberOfLayers": 6,
                "Rate": 1.15,
                "FirstHeight": float(first_height),
                "FaceScope": {"GrowOn": "selected-labels", "RegionsType": "fluid-regions"},
                "BlLabelList": vg_labels,
            }
        )
        tbl.AddChildAndUpdate()
        print(f"  Added bl_vg_slot (6 layers, {first_height} mm)", flush=True)

    print("[Mesh OptA-3D] Generate Volume Mesh (poly-hexcore)...", flush=True)
    tvol = meshing.workflow.TaskObject["Generate the Volume Mesh"]
    tvol.Arguments.set_state({"VolumeFill": "poly-hexcore"})
    tvol.Execute()
    meshing.tui.report.cell_quality_limits()
    meshing.tui.report.mesh_size()
    meshing.tui.file.write_mesh(tmp_msh_name)


def _mesh_optionb_3d(meshing, cad_path, tmp_msh_name, boi_size=3.2, airfoil_size=1.5, endplate_size=3.2, cells_per_gap=1):
    print("[Mesh OptB-3D] Import Geometry...", flush=True)
    meshing.workflow.InitializeWorkflow(WorkflowType=r"Watertight Geometry")
    t1 = meshing.workflow.TaskObject["Import Geometry"]
    t1.Arguments.set_state(
        {"FileFormat": "CAD", "ImportType": "Single File", "LengthUnit": "mm", "FileName": cad_path.replace("\\", "/")}
    )
    t1.Execute()

    print("[Mesh OptB-3D] Add Local Sizing (BOI + airfoil + endplate)...", flush=True)
    avail_labels = _get_imported_labels(meshing)
    tals = meshing.workflow.TaskObject["Add Local Sizing"]
    _add_boi_sizing(tals, avail_labels, boi_size)

    af_labels = [l for l in avail_labels if l.startswith("wall_airfoil")]
    if af_labels:
        tals.Arguments.set_state(
            {
                "AddChild": "yes",
                "BOIControlName": "airfoil_sz",
                "BOIExecution": "Face Size",
                "BOISize": float(airfoil_size),
                "BOIZoneorLabel": "label",
                "BOIFaceLabelList": af_labels,
            }
        )
        tals.AddChildAndUpdate()
        print(f"  Added airfoil_sz ({airfoil_size} mm) on {len(af_labels)} labels", flush=True)

    ep_labels = [l for l in avail_labels if l.startswith("wall_endplate")]
    if ep_labels:
        tals.Arguments.set_state(
            {
                "AddChild": "yes",
                "BOIControlName": "endplate_sz",
                "BOIExecution": "Face Size",
                "BOISize": float(endplate_size),
                "BOIZoneorLabel": "label",
                "BOIFaceLabelList": ep_labels,
            }
        )
        tals.AddChildAndUpdate()
        print(f"  Added endplate_sz ({endplate_size} mm) on {len(ep_labels)} labels", flush=True)

    tsurf = meshing.workflow.TaskObject["Generate the Surface Mesh"]
    tsurf.Arguments.set_state(
        {
            "CFDSurfaceMeshControls": {
                "MinSize": 0.3,
                "MaxSize": 40.0,
                "SizeFunctions": "Curvature & Proximity",
                "CellsPerGap": int(cells_per_gap),
            }
        }
    )
    tsurf.Execute()

    tdesc = meshing.workflow.TaskObject["Describe Geometry"]
    tdesc.Arguments.set_state(
        {"SetupType": "The geometry consists of only fluid regions with no voids", "CappingRequired": "No"}
    )
    tdesc.Execute()

    meshing.workflow.TaskObject["Update Boundaries"].Execute()
    meshing.tui.boundary.manage.type(["inlet*"], "velocity-inlet")
    meshing.tui.boundary.manage.type(["outlet*"], "pressure-outlet")
    meshing.tui.boundary.manage.type(["sym_midspan*"], "symmetry")

    print("[Mesh OptB-3D] Add Boundary Layers...", flush=True)
    tbl = meshing.workflow.TaskObject["Add Boundary Layers"]
    if af_labels:
        tbl.Arguments.set_state(
            {
                "AddChild": "yes",
                "BLControlName": "bl_airfoil",
                "OffsetMethodType": "uniform",
                "NumberOfLayers": 16,
                "Rate": 1.20,
                "FirstHeight": 0.0117,
                "FaceScope": {"GrowOn": "selected-labels", "RegionsType": "fluid-regions"},
                "BlLabelList": af_labels,
            }
        )
        tbl.AddChildAndUpdate()
        print("  Added bl_airfoil (16 layers, 0.0117 mm)", flush=True)

    if ep_labels:
        tbl.Arguments.set_state(
            {
                "AddChild": "yes",
                "BLControlName": "bl_endplate",
                "OffsetMethodType": "uniform",
                "NumberOfLayers": 5,
                "Rate": 1.25,
                "FirstHeight": 0.08,
                "FaceScope": {"GrowOn": "selected-labels", "RegionsType": "fluid-regions"},
                "BlLabelList": ep_labels,
            }
        )
        tbl.AddChildAndUpdate()
        print("  Added bl_endplate (5 layers, 0.08 mm)", flush=True)

    print("[Mesh OptB-3D] Generate Volume Mesh (poly-hexcore)...", flush=True)
    tvol = meshing.workflow.TaskObject["Generate the Volume Mesh"]
    tvol.Arguments.set_state({"VolumeFill": "poly-hexcore"})
    tvol.Execute()
    meshing.tui.report.cell_quality_limits()
    meshing.tui.report.mesh_size()
    meshing.tui.file.write_mesh(tmp_msh_name)


def build_mesh(case_type, cad_path, out_msh_path, procs=4, **mesh_opts):
    _ensure_pyfluent_path()
    import ansys.fluent.core as pyfluent

    abs_cad = _win_long_path(cad_path)
    abs_out = _win_long_path(out_msh_path)
    out_dir = os.path.dirname(abs_out)
    os.makedirs(out_dir, exist_ok=True)
    orig_cwd = _win_long_path(os.getcwd())

    # Stage inside output mesh parent directory (avoids filling C:\Temp when outputting to D:\)
    tmpdir = _win_long_path(tempfile.mkdtemp(prefix="_fltmp_", dir=out_dir))
    try:
        staged_cad = os.path.join(tmpdir, os.path.basename(abs_cad))
        shutil.copy2(abs_cad, staged_cad)
        tmp_msh_name = "output_mesh.msh.h5"
        tmp_msh_path = os.path.join(tmpdir, tmp_msh_name)

        os.chdir(tmpdir)
        meshing = _launch_meshing_safe(pyfluent, procs=procs)
        try:
            if case_type == "optiona-2d":
                opts_2d = {
                    k: mesh_opts[k]
                    for k in ("min_size", "max_size", "curvature_angle", "bl_layers", "first_height")
                    if mesh_opts.get(k) is not None
                }
                _mesh_optiona_2d(meshing, staged_cad, tmp_msh_path, **opts_2d)
            elif case_type == "optiona-3d":
                opts_3d = {
                    k: mesh_opts[k]
                    for k in (
                        "boi_size",
                        "airfoil_size",
                        "vg_size",
                        "min_size",
                        "max_size",
                        "cells_per_gap",
                        "bl_layers",
                        "first_height",
                    )
                    if mesh_opts.get(k) is not None
                }
                _mesh_optiona_3d(meshing, staged_cad, tmp_msh_name, **opts_3d)
            elif case_type == "optionb-3d":
                opts_b = {
                    k: mesh_opts[k]
                    for k in ("boi_size", "airfoil_size", "endplate_size", "cells_per_gap")
                    if mesh_opts.get(k) is not None
                }
                _mesh_optionb_3d(meshing, staged_cad, tmp_msh_name, **opts_b)
            else:
                raise ValueError(f"Unsupported case type: {case_type}")
        finally:
            os.chdir(orig_cwd)
            meshing.exit()

        if not os.path.isfile(tmp_msh_path):
            raise RuntimeError(f"Expected mesh was not generated: {tmp_msh_path}")
        shutil.copy2(tmp_msh_path, abs_out)
        print(f"[Mesh Ready] {case_type} -> {abs_out} ({os.path.getsize(abs_out)} bytes)")
    finally:
        os.chdir(orig_cwd)
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Automated Fluent 2026 R1 Meshing Pipeline (2D / 3D / Option B)")
    p.add_argument("--case", required=True, choices=["optiona-2d", "optiona-3d", "optionb-3d"])
    p.add_argument("--cad", required=True, help="Path to source .x_t CAD domain")
    p.add_argument("--out", required=True, help="Output .msh.h5 mesh path")
    p.add_argument("--procs", type=int, default=4, help="Meshing CPU count (max 4 for Student)")
    p.add_argument("--boi-size", type=float, default=None, help="BOI wake target size (mm)")
    p.add_argument("--airfoil-size", type=float, default=None, help="Airfoil face target size (mm)")
    p.add_argument("--endplate-size", type=float, default=None, help="Endplate face target size for optionb-3d (mm)")
    p.add_argument("--vg-size", type=float, default=None, help="VG/slot face target size (mm)")
    p.add_argument("--min-size", type=float, default=None, help="Global min size (mm)")
    p.add_argument("--max-size", type=float, default=None, help="Global max size (mm)")
    p.add_argument("--curvature-angle", type=float, default=None, help="Curvature normal angle for 2D/3D global sizing (deg)")
    p.add_argument("--cells-per-gap", type=int, default=None, help="Proximity cells per gap")
    p.add_argument("--bl-layers", type=int, default=None, help="Airfoil boundary layer count")
    p.add_argument("--first-height", type=float, default=None, help="First BL cell height (mm)")
    args = p.parse_args()
    build_mesh(
        args.case,
        args.cad,
        args.out,
        procs=args.procs,
        boi_size=args.boi_size,
        airfoil_size=args.airfoil_size,
        endplate_size=args.endplate_size,
        vg_size=args.vg_size,
        min_size=args.min_size,
        max_size=args.max_size,
        curvature_angle=args.curvature_angle,
        cells_per_gap=args.cells_per_gap,
        bl_layers=args.bl_layers,
        first_height=args.first_height,
    )
