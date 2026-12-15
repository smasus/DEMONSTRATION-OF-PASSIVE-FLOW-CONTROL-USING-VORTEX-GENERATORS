# ANSYS Student 2026 R1 (`v261`) Runbook — NACA 4412 Option A & Option B

Tailored specifically for your ANSYS workstation (`ANSYS Student 2026 R1 v261`, **RTX 4050 6 GB GPU**, **i5-13420H**). Run commands from `D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final` using the ANSYS bundled Python (`D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe`), as the default `python` on Windows PATH may point to the Microsoft Store stub. All PyFluent drivers automatically inject `PyFluentCore` into `sys.path`.

---

## 1. Ready-to-Mesh Geometry Files (`CFD_Prep/Fluid_Domains/`)

* **2D Baseline (`Z = 0` Planar Sheet, `Chord = +X`, `Lift = +Y`):**
  * `OptionA_2D_CaseA_Baseline_Surface.step` / `.x_t` (edge zones split automatically in `fluent_2d_driver.py` into `inlet`, `outlet`, `bottom`, `top`, `wall_airfoil`)
* **3D 1-VG-Pair Periodic Slices (`12 mm` span `X ∈ [-0.006, +0.006]` m, `Chord = +Y`, `Lift = +Z`, with `fluid_domain` + separate `boi_wake` solid spanning `X ∈ [-8, +8]`, `Y ∈ [-20, +250]`, `Z ∈ [-30, +60] mm`):**
  * `OptionA_3D_CaseA_Baseline_Domain.step` / `.x_t`
  * `OptionA_3D_CaseB_DeltaVG_Domain.step` / `.x_t`
  * `OptionA_3D_CaseC_SerratedVG_Domain.step` / `.x_t`
  * `OptionA_3D_CaseD_HybridVG_Domain.step` / `.x_t` (includes `wall_slot` split from `wall_vg`)
* **Option B Half-Span Tunnel Baseline (`300 × 300 mm` tunnel, `X ∈ [0, 0.150]` m, wing at `0°` geometric pitch with `2 mm` Ø160 endplate):**
  * `OptionB_3D_CaseA_Baseline_Tunnel.step` / `.x_t` *(provided for baseline tunnel blockage & endplate verification under `< 1M` Student cells; Option B full 26-vane Cases B–D exceed Student limits and require Academic Research / OpenFOAM).*

> **Named Selections Note:** All `OptionA_3D_CaseA..D` and `OptionB_3D_CaseA` `.x_t` / `.step` files carry SolidWorks Named Selections directly (with `6/6` `boi_wake` faces tagged). During `Import Geometry` in Fluent Meshing, un-named SolidWorks bodies may appear as `origin-wall` alongside `origin-boi_wake*`, which `fluent_mesh_pipeline.py` scopes automatically.

---

## 2. Automated & Manual Meshing Procedures (Staying Under `1,048,576` Student Cells)

You can generate any mesh reproducibly with `CFD_Prep\fluent_mesh_pipeline.py` (uses temporary staging so no `.fmd` or `FM_*` clutter is written into `CFD_Prep\`):

```powershell
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"

# 1. 2D Baseline (.msh.h5)
& $py CFD_Prep\fluent_mesh_pipeline.py --case optiona-2d --cad CFD_Prep\Fluid_Domains\OptionA_2D_CaseA_Baseline_Surface.x_t --out meshes\CaseA_2D.msh.h5

# 2. 3D Option A Case D Hybrid VG
& $py CFD_Prep\fluent_mesh_pipeline.py --case optiona-3d --cad CFD_Prep\Fluid_Domains\OptionA_3D_CaseD_HybridVG_Domain.x_t --out meshes\CaseD_3D.msh.h5

# 3. 3D Option B Tunnel Baseline
& $py CFD_Prep\fluent_mesh_pipeline.py --case optionb-3d --cad CFD_Prep\Fluid_Domains\OptionB_3D_CaseA_Baseline_Tunnel.x_t --out meshes\OptionB_CaseA.msh.h5
```

### A. 2D Baseline Meshing Details (`OptionA_2D_CaseA_Baseline_Surface`)
* **Important:** Do **not** launch `fluent 2d -meshing` and do **not** run **Watertight Geometry** on the 2D sheet (`Dis-connected surface models are not supported`).
* **Correct Fluent 26.1.0 Workflow:**
  1. Launch **`fluent 3d -meshing`** and switch **Workflow Type** $\rightarrow$ **`2D Meshing`**.
  2. Load `OptionA_2D_CaseA_Baseline_Surface.x_t`, run `Update Regions` + `Update Boundaries`, set **Define Global Sizing** (`MinSize = 0.15 mm`, `MaxSize = 40 mm`, `CurvatureNormalAngle = 8°`), and **Add 2D Boundary Layers** (`20` uniform layers, `Rate = 1.18`, `FirstLayerHeight = 0.0117 mm` at `25 m/s`).
  3. **Export Fluent 2D Mesh (`.msh.h5`)** (Fluent `v261` requires `.msh.h5`, not legacy `.msh`) and open it in **`fluent 2ddp`**. `fluent_2d_driver.py` automatically splits the single `part-boundary` edge zone by 40° angle into `inlet`, `outlet`, `bottom`, `top`, and `wall_airfoil`.

### B. 3D Periodic Slices (`OptionA_3D_CaseA..D`) in Watertight Geometry (`fluent 3d -meshing`)
1. **Import Geometry:** Load `OptionA_3D_CaseX_Domain.x_t` (units `mm`). Confirm 2 bodies exist (`fluid_domain` and `boi_wake` spanning `X ∈ [-8, +8]`, `Y ∈ [-20, +250]`, `Z ∈ [-30, +60] mm`).
2. **Add Local Sizing:**
   * **`boi_wake` Body Of Influence (`BOI`):** Target **`1.5–1.8 mm`** (`origin-wall` + `origin-boi_wake*`, keeping total cells safely under `1,048,576`).
   * **`wall_airfoil*` Face Sizing:** `0.8 mm` (curvature refines LE/TE).
   * **`wall_vg*` / `wall_slot*` Face Sizing (Cases B–D):** Target **`0.10 mm`** near the `0.45 mm` slot & `0.40 mm` serrations (`CellsPerGap = 4`).
3. **Update Boundaries:**
   * `inlet*` & `bottom*` $\rightarrow$ **`velocity-inlet`** ($U_x = 0$, $U_y = U_\infty\cos\alpha$, $U_z = U_\infty\sin\alpha$, `TI = 0.5%`, `TVR = 10`).
   * `outlet*` & `top*` $\rightarrow$ **`pressure-outlet`** (`0 Pa` gauge).
   * `sym_left*` & `sym_right*` $\rightarrow$ **`symmetry`**.
   * `wall_airfoil*`, `wall_vg*`, `wall_slot*` $\rightarrow$ **`wall`**.
4. **Add Boundary Layers (Split Scope to Prevent Slot Stair-Stepping):**
   * **Control 1 — `wall_airfoil*`:** `uniform`, `NumberOfLayers = 20`, `Rate = 1.18`, `FirstHeight = 0.0117 mm` (`25 m/s`; scale to `0.0143` @ `20 m/s`, `0.0185` @ `15 m/s`).
   * **Control 2 — `wall_vg*`, `wall_slot*`:** `uniform`, `NumberOfLayers = 6`, `Rate = 1.15`, `FirstHeight = 0.0117 mm` (`<= 0.10 mm` total height inside `0.45 mm` slot).
5. **Generate Volume Mesh:** `poly-hexcore`, check `Min Orthogonal Quality >= 0.15`, write `.msh.h5`.

---

## 3. Parameterized Solver Execution (`fluent_2d_driver.py` & `fluent_3d_driver.py`)

```powershell
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"

# Option A 2D Baseline (CPU 4-core Transition SST or k-omega SST; 2D Fluent does not support -gpu)
& $py CFD_Prep\fluent_2d_driver.py --mesh meshes\CaseA_2D.msh.h5 --uinf 25 --alpha 14 --mode transition-sst-t4 --out-dir results_2d

# Option A 3D Fast k-omega SST Sweep on RTX 4050 (-gpu)
& $py CFD_Prep\fluent_3d_driver.py --mesh meshes\CaseD_3D.msh.h5 --config option-a --uinf 25 --alpha 14 --mode kw-sst-gpu --out-dir results_3d

# Option A 3D 4-Equation Transition SST Validation on CPU (4 cores; GPU disables Transition SST)
& $py CFD_Prep\fluent_3d_driver.py --mesh meshes\CaseD_3D.msh.h5 --config option-a --uinf 25 --alpha 14 --mode transition-sst-t4 --out-dir results_3d

# Option A 3D Post-Stall URANS Sweep (alpha = 18 deg, dt = 1e-4 s)
& $py CFD_Prep\fluent_3d_driver.py --mesh meshes\CaseD_3D.msh.h5 --config option-a --uinf 25 --alpha 18 --mode kw-sst-gpu --unsteady --tsteps 2000 --out-dir results_3d_urans

# Option B 3D Wind Tunnel Baseline (0 deg CAD wing; Intensity + 0.30 m Hydraulic Diameter; monitors airfoil + total with endplate)
& $py CFD_Prep\fluent_3d_driver.py --mesh meshes\OptionB_CaseA.msh.h5 --config option-b --uinf 25 --alpha 0 --mode kw-sst-gpu --out-dir results_optb

# Post-Processing (auto-filters 3-col upper-surface tau_w and summarizes *_forces.out)
& $py Experiment_Prep\analyze_cfd_and_tunnel.py --cfd-dir results_3d
```
