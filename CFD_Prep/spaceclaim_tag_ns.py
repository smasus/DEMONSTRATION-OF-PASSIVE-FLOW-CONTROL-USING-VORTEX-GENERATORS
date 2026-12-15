# ANSYS SpaceClaim 2026 R1 (v261) Script — Auto-Tag Named Selections on .x_t Imports
# Usage inside SpaceClaim: File -> Run Script, or:
#   SpaceClaim.exe /RunScript="path\to\spaceclaim_tag_ns.py" /Headless=True
# Opens each OptionA_3D_*.x_t / OptionB_*.x_t in Fluid_Domains, tags exact Named Selections,
# and saves a native .scdoc ready for Fluent Meshing Watertight Geometry.

import os
import math

def create_ns(name, entities):
    if not entities:
        return
    sel = Selection.Create(entities)
    sel.CreateAGroup(name)

def tag_option_a_3d(xt_path):
    ClearAll()
    DocumentOpen.Execute(xt_path)
    part = GetRootPart()

    fluid_body = None
    boi_body = None
    for b in part.Bodies:
        bb = b.Shape.GetBoundingBox(Matrix.Identity)
        dy = bb.MaxCorner[1] - bb.MinCorner[1]
        if dy < 0.5:
            b.SetName("boi_wake")
            boi_body = b
        else:
            b.SetName("fluid_domain")
            fluid_body = b

    if boi_body is not None:
        create_ns("boi_wake", [boi_body])

    if fluid_body is None:
        return

    groups = {
        "inlet": [], "outlet": [], "bottom": [], "top": [],
        "sym_left": [], "sym_right": [],
        "wall_airfoil": [], "wall_vg": [], "wall_slot": []
    }
    is_case_d = "CaseD" in os.path.basename(xt_path)

    for f in fluid_body.Faces:
        bb = f.Shape.GetBoundingBox(Matrix.Identity)
        x0, y0, z0 = bb.MinCorner[0], bb.MinCorner[1], bb.MinCorner[2]
        x1, y1, z1 = bb.MaxCorner[0], bb.MaxCorner[1], bb.MaxCorner[2]
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0

        if abs(y0 + 1.200) < 1e-4 and abs(y1 + 1.200) < 1e-4:
            groups["inlet"].append(f)
        elif abs(y0 - 2.520) < 1e-4 and abs(y1 - 2.520) < 1e-4:
            groups["outlet"].append(f)
        elif abs(z0 + 1.200) < 1e-4 and abs(z1 + 1.200) < 1e-4:
            groups["bottom"].append(f)
        elif abs(z0 - 1.200) < 1e-4 and abs(z1 - 1.200) < 1e-4:
            groups["top"].append(f)
        elif abs(x0 + 0.006) < 1e-4 and abs(x1 + 0.006) < 1e-4:
            groups["sym_left"].append(f)
        elif abs(x0 - 0.006) < 1e-4 and abs(x1 - 0.006) < 1e-4:
            groups["sym_right"].append(f)
        elif dx > 0.011:
            groups["wall_airfoil"].append(f)
        elif is_case_d and y0 >= 0.0245 and y1 <= 0.0268 and z0 >= 0.0109 and z1 <= 0.0119 and dy <= 0.0018 and dz <= 0.00055:
            groups["wall_slot"].append(f)
        else:
            groups["wall_vg"].append(f)

    for gname, flist in groups.items():
        create_ns(gname, flist)

    scdoc_path = os.path.splitext(xt_path)[0] + ".scdoc"
    DocumentSave.Execute(scdoc_path)

def tag_option_b_3d(xt_path):
    ClearAll()
    DocumentOpen.Execute(xt_path)
    part = GetRootPart()

    fluid_body = None
    boi_body = None
    for b in part.Bodies:
        bb = b.Shape.GetBoundingBox(Matrix.Identity)
        dy = bb.MaxCorner[1] - bb.MinCorner[1]
        if dy < 0.5:
            b.SetName("boi_wake")
            boi_body = b
        else:
            b.SetName("fluid_domain")
            fluid_body = b

    if boi_body is not None:
        create_ns("boi_wake", [boi_body])

    if fluid_body is None:
        return

    groups = {
        "inlet": [], "outlet": [], "sym_midspan": [],
        "wall_tunnel": [], "wall_endplate": [], "wall_airfoil": []
    }
    for f in fluid_body.Faces:
        bb = f.Shape.GetBoundingBox(Matrix.Identity)
        x0, y0, z0 = bb.MinCorner[0], bb.MinCorner[1], bb.MinCorner[2]
        x1, y1, z1 = bb.MaxCorner[0], bb.MaxCorner[1], bb.MaxCorner[2]
        if abs(y0 + 0.600) < 1e-4 and abs(y1 + 0.600) < 1e-4:
            groups["inlet"].append(f)
        elif abs(y0 - 1.200) < 1e-4 and abs(y1 - 1.200) < 1e-4:
            groups["outlet"].append(f)
        elif abs(x0) < 1e-4 and abs(x1) < 1e-4:
            groups["sym_midspan"].append(f)
        elif (abs(x0 - 0.150) < 1e-4 and abs(x1 - 0.150) < 1e-4) or \
             (abs(z0 + 0.150) < 1e-4 and abs(z1 + 0.150) < 1e-4) or \
             (abs(z0 - 0.150) < 1e-4 and abs(z1 - 0.150) < 1e-4):
            groups["wall_tunnel"].append(f)
        elif x0 >= 0.0999 and x1 <= 0.1021:
            groups["wall_endplate"].append(f)
        else:
            groups["wall_airfoil"].append(f)

    for gname, flist in groups.items():
        create_ns(gname, flist)

    scdoc_path = os.path.splitext(xt_path)[0] + ".scdoc"
    DocumentSave.Execute(scdoc_path)

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    fluid_dir = os.path.join(script_dir, "Fluid_Domains")
    for fname in sorted(os.listdir(fluid_dir)):
        if fname.startswith("OptionA_3D_") and fname.endswith(".x_t"):
            tag_option_a_3d(os.path.join(fluid_dir, fname))
        elif fname.startswith("OptionB_3D_") and fname.endswith(".x_t"):
            tag_option_b_3d(os.path.join(fluid_dir, fname))
