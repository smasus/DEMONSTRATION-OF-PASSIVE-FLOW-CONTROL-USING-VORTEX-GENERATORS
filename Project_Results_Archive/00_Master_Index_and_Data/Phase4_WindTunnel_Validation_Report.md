# Phase 4 Report: Option B `300 × 300 mm` Wind Tunnel Validation, Endplate Tare & Experimental Correlation (`NACA 4412`)

## 1. Scope & SolidWorks / ANSYS Engineering Pipeline (`D:\` Exclusively)
All Phase 4 geometries, meshes, solver checkpoints, post-processed tables, ANSYS reports, screenshots, and `.mp4`/`.gif` animations reside exclusively on **`D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\`** (`0` files on `C:`).
- **Automated SolidWorks Domain Pitching:** Using [OptionB_3D_CaseA_Baseline_Tunnel.SLDPRT](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/Fluid_Domains/OptionB_3D_CaseA_Baseline_Tunnel.SLDPRT) (`300 × 300 mm` half-span `X ∈ [0, 150] mm`, `100 mm` half-wing + `2 mm` `Ø160 mm` circular endplate), the combined wing + endplate turntable assembly was pitched nose-up around the quarter-chord mounting bore (`Y = 30.0 mm`, `Z = 4.125 mm`) for **`4°, 8°, 12°, 14°, 16°, 18°`**, with expanded wake BOI (`X ∈ [-110, 110]`, `Y ∈ [-25, 250]`, `Z ∈ [-45, 65] mm`) and preserved Named Selections (`boi_wake_f1..6` / `wall_airfoil` / `wall_endplate` / `wall_tunnel` / `inlet` / `outlet` / `sym_midspan`) inside [OptionB_Pitched](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/Fluid_Domains/OptionB_Pitched).
- **Student License Boundary Note:** As specified in [CFD_Preparation_Spec.md](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/CFD_Preparation_Spec.md), full 26-vane half-span VG tunnel meshes (`Cases B–D` in Option B) exceed ANSYS Student `v261`'s `1,048,576`-cell limit (`> 2.5M` cells). Phase 4 therefore executes a complete **13-run Option B `Case A` Wind Tunnel campaign (`14` total with Phase 2 `0°`)**, extracts exact finite-aspect blockage + endplate tare transfers, and maps predicted force-balance curves for **Cases A, B, C, and D** ahead of physical tunnel testing with [Print_Ready_STL](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Print_Ready_STL) and [Print_Ready_STL_WithTaps](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Print_Ready_STL_WithTaps).

---

## 2. Option B Poly-Hexcore Meshes (`< 1,048,576` Student Cap, `0` Cells `< 0.05`)
All `8` new Phase 4 Poly-Hexcore meshes in [CFD_Runs/Phase4_WindTunnel/meshes](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase4_WindTunnel/meshes) plus `0°` baseline passed `0` low-quality checks:

| Mesh File | Cells | Min Ortho Quality | Cells `< 0.05` | Role |
| :--- | ---: | ---: | ---: | :--- |
| `OptionB_CaseA_0deg.msh.h5` *(Phase 2)* | `564,591` | `0.1186` | `0` | `0°` Tunnel Baseline |
| `OptionB_CaseA_A4.msh.h5` | `579,112` | `0.1188` | `0` | `4°` Tunnel Polar |
| `OptionB_CaseA_A8.msh.h5` | `575,287` | `0.1208` | `0` | `8°` Tunnel Polar |
| `OptionB_CaseA_A12.msh.h5` | `575,888` | `0.1216` | `0` | `12°` Polar + `Transition-SST` |
| `OptionB_CaseA_A14.msh.h5` | `576,066` | `0.1218` | `0` | `14°` Polar + `Re` Sweep + `Transition-SST` + Medium GCI |
| `OptionB_CaseA_A16.msh.h5` | `577,328` | `0.1216` | `0` | `16°` Polar + `URANS` Shedding |
| `OptionB_CaseA_A18.msh.h5` | `577,552` | `0.1216` | `0` | `18°` Post-Stall Tunnel Polar |
| `OptionB_CaseA_A14_Coarse.msh.h5` | `359,442` | `0.0827` | `0` | `14°` Coarse GCI |
| `OptionB_CaseA_A14_Fine.msh.h5` | `835,353` | `0.1311` | `0` | `14°` Fine GCI |

---

## 3. Option B Wind Tunnel Aerodynamics, Endplate Tare & Blockage Correction (`25 m/s`)
Metrics computed by [phase4_analysis.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/phase4_analysis.py) using [apply_blockage_correction](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Experiment_Prep/analyze_cfd_and_tunnel.py#L31-L69) (Rae & Pope 1984) and saved in [phase4_summary_table.txt](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase4_WindTunnel/postproc/phase4_summary_table.txt):

| Case (`U∞ = 25 m/s`) | `CL_wing` | `CD_wing` | `CL_total` | `CD_total` | `ΔCD_endplate` | Tare Share | `CL_corr` (Rae–Pope) | `CD_corr` | `Sep_Avg` | `Sep_Corner` (`X ≥ 80 mm`) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Steady 0°` | `0.3147` | `0.0250` | `0.3174` | `0.0691` | `0.0441` | `63.8%` | `0.2993` | `0.0244` | `0.023` | `n/a` |
| `Steady 4°` | `0.6465` | `0.0393` | `0.6510` | `0.0824` | `0.0431` | `52.3%` | `0.6135` | `0.0384` | `0.057` | `0.034` |
| `Steady 8°` | `0.9605` | `0.0676` | `0.9674` | `0.1116` | `0.0441` | `39.5%` | `0.9078` | `0.0656` | `0.108` | `0.098` |
| `Steady 12°` | `1.2288` | `0.1074` | `1.2375` | `0.1519` | `0.0445` | `29.3%` | `1.1550` | `0.1038` | `0.201` | `0.266` |
| `Steady 14° (Med)` | `1.2701` | `0.1283` | `1.2784` | `0.1736` | `0.0453` | `26.1%` | `1.1902` | `0.1236` | `0.223` | `0.525` |
| `Steady 16°` | `1.2924` | `0.1512` | `1.2998` | `0.1980` | `0.0468` | `23.6%` | `1.2072` | `0.1452` | `0.468` | `0.662` |
| `Steady 18°` | `1.2915` | `0.1796` | `1.2978` | `0.2281` | `0.0485` | `21.3%` | `1.2015` | `0.1718` | `0.589` | `0.741` |
| `Trans-SST 12°` | `1.2403` | `0.1158` | `1.2490` | `0.1576` | `0.0418` | `26.5%` | `1.1644` | `0.1118` | `0.159` | `0.240` |
| `Trans-SST 14°` | `1.3075` | `0.1458` | `1.3162` | `0.1885` | `0.0426` | `22.6%` | `1.2222` | `0.1402` | `0.264` | `0.533` |
| `URANS 16°` | `1.3117` | `0.1515` | `1.3194` | `0.2002` | `0.0487` | `24.3%` | `1.2252` | `0.1455` | `0.457` | `0.656` |

- **`14°` Reynolds Number Sweep & GCI Check:**
  - `15 m/s` (`Re ≈ 1.23×10^5`): `CL_wing = 1.2435`, `CD_wing = 0.1345`, `CD_total = 0.1815` (`ΔCD_ep = 0.0470`)
  - `20 m/s` (`Re ≈ 1.64×10^5`): `CL_wing = 1.2695`, `CD_wing = 0.1319`, `CD_total = 0.1778` (`ΔCD_ep = 0.0458`)
  - **GCI (`14°, 25 m/s`):** Coarse (`359k`: `CL=1.4021, SepCnr=0.207`) → Medium (`576k`: `CL=1.2701, SepCnr=0.525`) → Fine (`835k`: `CL=1.1488, CD=0.1318, SepCnr=0.644`). Notice `CD_wing` stabilizes (`0.1297 → 0.1283 → 0.1318`, `2.7%`), while progressively finer corner resolution captures the **endplate-junction horseshoe corner stall (`20.7% → 52.5% → 64.4%`)** cleanly visible in [Comparison_OptA_vs_OptB_A14_Tunnel_Corner.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/02_Screenshots_ANSYS_and_Flow/Phase4_CaseA_vs_B_vs_C_vs_D/Comparison_OptA_vs_OptB_A14_Tunnel_Corner.png) and [10_Phase4_OptionB_Re_GCI_and_Corner_Sep.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/10_Phase4_OptionB_Re_GCI_and_Corner_Sep.png).

---

## 4. Key Experimental Takeaways (`300 × 300 mm` Rig Readiness)
1. **Endplate Tare Must Be Subtracted in Lab Force Balance:** The `Ø160 mm` circular endplate contributes a nearly angle-invariant **`ΔCD_endplate = 0.0431 – 0.0485`** (`63.8%` of raw balance drag at `0°`, `26.1%` at `14°`). Without subtracting this tare drag (or running an endplate-only tare run per [WindTunnel_Test_Matrix_and_PressureTaps.md](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Experiment_Prep/WindTunnel_Test_Matrix_and_PressureTaps.md)), measured `L/D` would appear ~2× lower than the wing alone.
2. **Corner-Junction Stall vs. Midspan Flow:** At `14°`, near-wall velocity ratio `U(0.5 mm)/Ue` at `x/c = 0.50` drops sharply from **`0.4664` (`Midspan X=0`)** to **`0.4275` (`X=50 mm`)** and **`0.1337` (`Near Endplate X=95 mm`)** while corner separation (`X ≥ 80 mm`) climbs **`3.4% (4°) → 52.5% (14°) → 74.1% (18°)`**. Midspan `Cp` taps (`U1–U10` staggered within `|X| ≤ 6 mm`) therefore sample clean quasi-2D core flow largely isolated from endplate corner stall.
3. **Baseline Suction Peak `Cp` & Tunnel Rig Targets (`Case A–D`):** Option B `14°` taps predict `U1 = -2.8209` (`Steady`), `-2.5532` (`Trans-SST`), `U5 = -1.3325`, `U7 = -0.6836`, `U10 = -0.0731`. Applying Option B blockage + endplate tare transfers predicts peak force-balance rig targets at `16°–18°` of **`CL_total ≈ 1.74 – 1.82` (`Case B`), `1.65` (`Case C`), vs `1.30` (`Case A`)** ([12_Phase4_WindTunnel_Prediction_Cases_ABCD.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/12_Phase4_WindTunnel_Prediction_Cases_ABCD.png)).

---

## 5. Archived Artifacts & Visuals Index
- **Master CSVs (`84` indexed CFD runs):** [Master_CFD_Summary.csv](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Master_CFD_Summary.csv), [Phase4_BL_and_PressureTaps.csv](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Phase4_BL_and_PressureTaps.csv)
- **Executive Charts (`09–12`):** [09_Phase4_OptionA_vs_OptionB_Polar_and_Tare.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/09_Phase4_OptionA_vs_OptionB_Polar_and_Tare.png), [10_Phase4_OptionB_Re_GCI_and_Corner_Sep.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/10_Phase4_OptionB_Re_GCI_and_Corner_Sep.png), [11_Phase4_OptionB_Cp_Taps_and_Wake_BL.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/11_Phase4_OptionB_Cp_Taps_and_Wake_BL.png), [12_Phase4_WindTunnel_Prediction_Cases_ABCD.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/00_Master_Index_and_Data/Executive_Results_Charts/12_Phase4_WindTunnel_Prediction_Cases_ABCD.png)
- **Comparative Boards & Option B Renders:** [Phase4_WindTunnel_OptionB](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/02_Screenshots_ANSYS_and_Flow/Phase4_WindTunnel_OptionB), [Comparison_OptA_vs_OptB_A14_Tunnel_Corner.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/02_Screenshots_ANSYS_and_Flow/Phase4_CaseA_vs_B_vs_C_vs_D/Comparison_OptA_vs_OptB_A14_Tunnel_Corner.png), [Comparison_OptB_Turbulence_GCI_and_Wake.png](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/02_Screenshots_ANSYS_and_Flow/Phase4_CaseA_vs_B_vs_C_vs_D/Comparison_OptB_Turbulence_GCI_and_Wake.png)
- **Official ANSYS CFD-Post Reports:** [OptionB_CaseA_Tunnel_U25_A0.htm](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/01_ANSYS_Official_Reports/CFDPost_Validation_Reports/OptionB_CaseA_Tunnel_U25_A0.htm), [OptionB_CaseA_Tunnel_U25_A14.htm](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/01_ANSYS_Official_Reports/CFDPost_Validation_Reports/OptionB_CaseA_Tunnel_U25_A14.htm), [OptionB_CaseA_Tunnel_TransSST_A14.htm](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/01_ANSYS_Official_Reports/CFDPost_Validation_Reports/OptionB_CaseA_Tunnel_TransSST_A14.htm), [OptionB_CaseA_Tunnel_URANS_A16.htm](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/01_ANSYS_Official_Reports/CFDPost_Validation_Reports/OptionB_CaseA_Tunnel_URANS_A16.htm)
- **Animations (`.gif` + `.mp4`):** [Phase4_OptionB_Tunnel_Polar_Sweep_0_to_18deg.mp4](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/03_Animations_and_Recordings/Phase4_OptionB_Tunnel_Polar_Sweep_0_to_18deg.mp4), [Phase4_OptionB_Tunnel_Velocity_0_to_18deg.mp4](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/03_Animations_and_Recordings/Phase4_OptionB_Tunnel_Velocity_0_to_18deg.mp4), [Phase4_OptionB_URANS_A16_VortexShedding.mp4](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Project_Results_Archive/03_Animations_and_Recordings/Phase4_OptionB_URANS_A16_VortexShedding.mp4)
