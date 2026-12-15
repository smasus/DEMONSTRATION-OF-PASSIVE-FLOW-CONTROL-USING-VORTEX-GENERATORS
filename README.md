# Passive Flow Control Using Bio-Inspired Vortex Generators (`NACA 4412`)

Parametric SolidWorks 2026 wing assemblies, SLA wind-tunnel pressure-tap STLs, PyFluent / SpaceClaim automation pipelines, and **84 converged ANSYS Fluent `v261` CFD simulations** evaluating passive flow-separation control on a **NACA 4412** airfoil (`c = 120 mm`, `b = 200 mm`, `Re = 1.23×10⁵ – 2.05×10⁵`).

> **Canonical Summary & Data:** **[Master CFD Summary CSV](Project_Results_Archive/00_Master_Index_and_Data/Master_CFD_Summary.csv)** · **[Phase 3 Passive Control Report](Project_Results_Archive/00_Master_Index_and_Data/Phase3_PassiveControl_Report.md)** · **[Phase 4 Wind-Tunnel Validation Report](Project_Results_Archive/00_Master_Index_and_Data/Phase4_WindTunnel_Validation_Report.md)**

---

## Key Verified Aerodynamic Findings (`84 / 84` Fluent Runs)

| Configuration (`x/c = 0.20`, `h = 2.40 mm`) | `C_L` @ `16°` | Stall Drag Drop (`URANS 16°`) | `14°` Separation Cut vs Smooth | Overall Verdict |
| :--- | :---: | :---: | :---: | :--- |
| **Case A — Smooth Baseline** | `1.3291` | Baseline (`L/D = 3.20`) | Baseline | Laminar bubble + severe trailing-edge stall |
| **Case B — Cropped-Delta VG (13 Pairs)** | **`1.7867`** (**`+34.4%`**) | **`-80.8%`** (`L/D = 20.66`) | **`-83.6%`** (`83.7%` in Transition-SST) | **Top Performer across every solver** |
| **Case C — Owl-Serrated VG (4 Teeth)** | Bio-inspired serrated ramp | Strong stall suppression | Delays mid-chord separation | Second overall; trades peak lift for reduced vane drag |
| **Case D — Hybrid Serrated + Bleed Slot** | `0.0003` lower zero-lift drag | Bleed leakage weakens tip vortex | Earlier stall at `18°` | Quantified cross-blade pressure-relief trade-off |

![Phase 3 Case A vs B vs C vs D Polar](Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/05_Phase3_Case_A_vs_B_vs_C_vs_D_Polar.png)

---

## Hardware & Experimental Readiness
- **Wind-Tunnel Test Model:** `120 × 200 mm` NACA 4412 wing (`8 mm` & `3 mm` full-span stainless through-spars) mounted between twin `Ø160 mm` optical acrylic endplates inside a `300 × 300 mm` subsonic tunnel test section.
- **Internal Pressure-Tap Manifold:** `14` staggered `Ø1.0 mm` static pressure orifices routed internally via `Ø1.2 mm` spanwise ducts (`Print_Ready_STL_WithTaps/`) plus matching force-balance (`Print_Ready_STL/`) SLA models.
- **Endplate & Tunnel Tare Quantified:** Phase 4 modeled the exact `300 × 300 mm` tunnel domain (`0°–18°`) with endplate tare (`Wall Shear + Pressure`) and finite-span corner separation before fabrication.

![Phase 4 Wind Tunnel Predictions](Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/12_Phase4_WindTunnel_Prediction_Cases_ABCD.png)

---

## Repository Contents

| Path | Contents |
| :--- | :--- |
| **`CAD_Files/`** | Native SolidWorks 2026 `.SLDPRT` / `.SLDASM` wings (`CFD_Clean` & `WindTunnel_Print` configs) & vane specs |
| **`Print_Ready_STL/`** | SLA `.STL` wing models (`Cases A–D`) + `160 mm` endplate for force-balance tunnel runs |
| **`Print_Ready_STL_WithTaps/`** | SLA `.STL` wings with `14` surface pressure taps & internal `Ø1.2 mm` spanwise ducts |
| **`CFD_Prep/`** | Parasolid/STEP exports, fluid domains (`OptionB_Pitched/`), SpaceClaim tagger, PyFluent solvers & analysis scripts |
| **`CFD_Runs/`** | Solver logs, convergence JSONs, CSVs, surface `Cp`/`tau_w` `.xy` profiles & flow contours *(binary `.cas.h5`/`.dat.h5` excluded)* |
| **`Project_Results_Archive/`** | `Master_CFD_Summary.csv`, `84` Fluent `.txt` + `25` CFD-Post `.htm` reports, `12` charts, flow contours & `20` URANS `.mp4`/`.gif` clips |
| **`Experiment_Prep/`** | `300 × 300 mm` wind-tunnel test matrix & calibration post-processor |
| **`Demonstration of Passive Flow Control with Vortex Generators.*` & `Vortex Gen.mp4`** | Initial concept slides, report PDF & overview animation |
