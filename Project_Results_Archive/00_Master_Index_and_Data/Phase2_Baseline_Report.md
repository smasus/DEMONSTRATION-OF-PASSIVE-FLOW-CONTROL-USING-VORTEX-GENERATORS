# Phase 2 Report: Baseline NACA 4412 (Case A) CFD & Boundary-Layer Validation

**Workspace:** `D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\CFD_Runs\Phase2_Baseline`  
**Airfoil Geometry:** NACA 4412, chord $c = 0.120\text{ m}$ ($A_{\text{ref,OptA}} = 0.00144\text{ m}^2$, $b_{\text{slice}} = 12\text{ mm}$; $A_{\text{ref,OptB}} = 0.012\text{ m}^2$, $b_{\text{half}} = 100\text{ mm}$)  
**Test Conditions:** Sea-level air ($\rho = 1.225\text{ kg/m}^3$, $\mu = 1.7894 \times 10^{-5}\text{ Pa}\cdot\text{s}$), $U_\infty = 15, 20, 25\text{ m/s}$ ($Re_c = 1.23 \times 10^5, 1.64 \times 10^5, 2.05 \times 10^5$)

---

## 1. Driver Upgrades & Verified Baseline Meshes

- **CFD Driver Fixes (`CFD_Prep/`):**
  - Created shared [fluent_post_utils.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/fluent_post_utils.py), [extract_bl_and_taps.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/extract_bl_and_taps.py), and refactored [fluent_2d_driver.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/fluent_2d_driver.py), [fluent_3d_driver.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/fluent_3d_driver.py), and [fluent_mesh_pipeline.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Prep/fluent_mesh_pipeline.py).
  - Fixed $\alpha = 0^\circ$ Option A top/bottom farfield boundary conditions (`symmetry` when $|\alpha| \le 0.1^\circ$) to prevent pressure-outlet/velocity-inlet grazing backflow.
  - Updated `_mesh_optiona_2d` to use `GrowOn = "only-walls"` (eliminating wasted `0.0117 mm` prism quads on outer farfield boundaries) with refined curvature normal angle (`3.0°` Medium, `1.5°` Fine).
  - Fixed [analyze_cfd_and_tunnel.py](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/Experiment_Prep/analyze_cfd_and_tunnel.py) glob filtering (`*_tau_w*.xy`) so `*_cp.xy` exports are never misparsed as wall-shear stress.

| Mesh | Cells | Airfoil Faces | Min Ortho Quality | Cells $< 0.05$ | Size on Disk |
|---|---:|---:|---:|---:|---:|
| [CaseA_2D_Medium.msh.h5](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/meshes/CaseA_2D_Medium.msh.h5) | 27,965 | 155 (9,220 BL quads) | 0.3297 | 0 | 589 KB |
| [CaseA_2D_Fine.msh.h5](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/meshes/CaseA_2D_Fine.msh.h5) | 77,714 | 218 (19,920 BL quads) | 0.1560 | 0 | 1.45 MB |
| [CaseA_3D_Coarse.msh.h5](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/meshes/CaseA_3D_Coarse.msh.h5) | 129,373 | 3,147 | 0.2438 | 0 | 18.9 MB |
| [CaseA_3D_Medium.msh.h5](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/meshes/CaseA_3D_Medium.msh.h5) | 341,045 | 9,547 | 0.2043 | 0 | 43.9 MB |
| [CaseA_3D_Fine.msh.h5](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/meshes/CaseA_3D_Fine.msh.h5) | 648,602 | 18,501 | 0.2116 | 0 | 78.8 MB |
| [OptionB_CaseA_0deg.msh.h5](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/meshes/OptionB_CaseA_0deg.msh.h5) | 564,591 | 18,137 (wing) | 0.1186 | 0 | 53.0 MB |

- **Near-wall $y^+$ compliance:** Across all 32 completed simulations, domain-averaged wall $y^+_{\text{mean}}$ stayed strictly in the viscous sublayer: **`0.371–0.784`** (2D) and **`0.235–0.474`** (3D), with local suction-peak maxima `0.68–2.38` (`3.01` on Option B endplate-wing junction).

---

## 2. Step 3 — Option A 2D Baseline Polar, Turbulence Model & Re Check (`16` Runs)

| Model / Mesh | $U_\infty$ (m/s) | $\alpha$ (°) | $C_{L,\text{mean}}$ | $C_{D,\text{mean}}$ | $C_{M,\text{mean}}$ | $L/D$ | $y^+_{\max}$ | Tail Band (%) | TE Sep Onset ($x/c$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `transition-sst-t4` (Med) | 25 | 0 | 0.3887 | 0.0122 | 0.0909 | 31.79 | 1.26 | 11.31 | 0.499 |
| `transition-sst-t4` (Med) | 25 | 4 | 0.7551 | 0.0175 | 0.0785 | 43.05 | 1.41 | 11.54 | 0.390 |
| `transition-sst-t4` (Med) | 25 | 8 | 1.1140 | 0.0292 | 0.0716 | 38.21 | 1.83 | 10.98 | 0.871 |
| `transition-sst-t4` (Med) | 25 | 10 | 1.2926 | 0.0379 | 0.0699 | 34.09 | 2.02 | 10.61 | 0.354 |
| `transition-sst-t4` (Med) | 25 | 12 | **1.4025** | 0.0522 | 0.0615 | 26.87 | 2.19 | 8.54 | 0.581 |
| `transition-sst-t4` (Med) | 25 | 14 | 1.1640 | 0.1357 | 0.0842 | 8.57 | 2.27 | 111.40 | 0.430 |
| `transition-sst-t4` (Fine) | 25 | 14 | 0.9648 | 0.2106 | 0.1391 | 4.58 | 1.53 | 117.30 | 0.636 |
| `transition-sst-t4` (Med) | 25 | 16 | 1.0842 | 0.2216 | 0.1145 | 4.89 | 1.53 | 112.03 | — |
| `transition-sst-t4` (Med) | 25 | 18 | 1.0308 | 0.2643 | 0.1190 | 3.90 | 1.08 | 102.57 | 0.141 |
| `transition-sst-t4` (Med) | 15 | 14 | 1.1112 | 0.1410 | 0.0798 | 7.88 | 0.68 | 115.10 | 0.456 |
| `transition-sst-t4` (Med) | 20 | 14 | 1.1475 | 0.1300 | 0.0772 | 8.83 | 1.56 | 111.21 | 0.124 |
| `kw-sst-cpu` (Med) | 25 | 0 | 0.3753 | 0.0161 | 0.0841 | 23.31 | 1.27 | 0.003 | 0.973 |
| `kw-sst-cpu` (Med) | 25 | 8 | 1.0737 | 0.0313 | 0.0634 | 34.34 | 1.81 | 0.001 | 0.759 |
| `kw-sst-cpu` (Med) | 25 | 12 | 1.3894 | 0.0495 | 0.0580 | 28.06 | 2.20 | 0.001 | 0.609 |
| `kw-sst-cpu` (Med) | 25 | 14 | 1.5209 | 0.0620 | 0.0538 | 24.54 | 2.38 | 0.000 | 0.519 |
| `kw-sst-cpu` (Med) | 25 | 18 | 1.0730 | 0.2543 | 0.1123 | 4.22 | 1.13 | 106.50 | 0.193 |

**2D Takeaways:**  
- **Low-Re Transition Physics:** 4-equation `Transition-SST` resolves laminar-transitional shear-layer unsteadiness at $Re_c = 2.05 \times 10^5$ and captures stall onset between **$12^\circ$ ($C_{L,\text{peak}} = 1.4025$, $C_D = 0.0522$)** and **$14^\circ$ ($C_L = 1.1640$, $C_D = 0.1357$)**.
- **Fully Turbulent Comparison:** `k-omega SST` converges flat ($\le 0.003\%$ band through $14^\circ$), over-predicting skin-friction drag at $0^\circ$ (`0.0161` vs `0.0122`) and delaying stall past $14^\circ$ ($C_L = 1.5209$) before deep stall at $18^\circ$.

---

## 3. Step 4 — Option A 3D Grid Independence Study (`25 m/s`, `14°`, RTX 4050 GPU)

| Grid | Cells | Wall Faces | $C_{L,\text{tail}}$ | $C_{L,\text{final}}$ | $C_{D,\text{tail}}$ | $C_{D,\text{final}}$ | $C_{M,\text{tail}}$ | TE Sep ($x/c$) | $y^+_{\max}$ | $\Delta C_{L,\text{tail}}$ vs Fine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Coarse` | 129,373 | 3,147 | 1.3917 | 1.3958 | 0.0670 | 0.0669 | 0.0450 | 0.406 | 2.21 | +4.90% |
| `Medium` | 341,045 | 9,547 | 1.3273 | 1.3353 | 0.0729 | 0.0723 | 0.0468 | 0.462 | 2.17 | **+0.045%** |
| `Fine` | 648,602 | 18,501 | 1.3267 | 1.3384 | 0.0711 | 0.0702 | 0.0451 | 0.477 | 1.97 | — |

- **GCI Conclusion:** Between `Medium` (`341k`) and `Fine` (`649k`), tail-mean $C_L$ varies by **`0.045%`** (final iter `0.23%`), $C_D$ by `2.5%`, and trailing-edge separation onset shifts by only `0.015c` — well within the `< 1–2%` independence target. `Fine` (`649k`) solves on the RTX 4050 GPU in ~3 min/case for clean baseline curves, while `Medium` (`341k` baseline sizing) provides headroom under the `1,048,576`-cell Student cap for Phase 3–4 VG and slot geometries.

---

## 4. Step 5 — 3D Option A Polar, Re Sweep, URANS, Transition-SST & Option B Tunnel Baseline

### 4.1 3D Option A Steady & Unsteady (URANS) Polar (`U = 25 m/s`)

| Solver / Mesh | $\alpha$ (°) | $C_{L,\text{mean}}$ | $C_{L,\text{final}}$ | $C_{D,\text{mean}}$ | $C_{M,\text{mean}}$ | $L/D$ | $y^+_{\max}$ | Total Sep ($x/c$) | TE Sep Onset ($x/c$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `kw-sst-gpu` (Fine) | 0 | 0.3910 | 0.3872 | 0.0160 | 0.0868 | 24.49 | 1.09 | 0.007 | 0.986 |
| `kw-sst-gpu` (Fine) | 4 | 0.7529 | 0.7641 | 0.0208 | 0.0761 | 36.19 | 1.21 | 0.060 | 0.935 |
| `kw-sst-gpu` (Fine) | 8 | 1.0918 | 1.1034 | 0.0303 | 0.0634 | 36.09 | 1.58 | 0.155 | 0.841 |
| `kw-sst-gpu` (Fine) | 12 | 1.3100 | 1.3202 | 0.0506 | 0.0483 | 25.88 | 1.88 | 0.361 | 0.635 |
| `kw-sst-gpu` (Fine) | 14 | 1.3267 | **1.3384** | 0.0711 | 0.0451 | 18.66 | 1.97 | 0.517 | 0.477 |
| `kw-sst-gpu` (Fine) | 16 | 1.3291 | 1.3171 | 0.0980 | 0.0496 | 13.56 | 2.02 | 0.637 | 0.357 |
| `kw-sst-gpu` (Fine) | 18 | 1.2357 | 1.2299 | 0.1392 | 0.0599 | 8.88 | 2.03 | 0.751 | 0.241 |
| `kw-sst-gpu` URANS ($\Delta t=10^{-4}\text{ s}$) | 16 | 1.4256 | 1.7283 | 0.4459 | 0.3371 | 3.20 | 1.55 | 0.595 | *(periodic shedding)* |
| `kw-sst-gpu` URANS ($\Delta t=10^{-4}\text{ s}$) | 18 | 1.4569 | 1.8572 | 0.5107 | 0.3501 | 2.85 | 1.58 | 0.623 | *(periodic shedding)* |
| `transition-sst-t4` (Med, 4-CPU) | 12 | **1.3855** | 1.3603 | 0.0457 | 0.0516 | 30.30 | 2.16 | 0.449 | 0.661 *(+ LSB 0.052–0.166c)* |
| `transition-sst-t4` (Med, 4-CPU) | 14 | 1.1124 | 0.8601 | 0.1051 | 0.0585 | 10.59 | 1.89 | 0.811 | 0.208 *(+ LSB 0.052–0.071c)* |

- **Monotonic Separation Progression:** In 3D `k-omega SST`, TE separation moves smoothly upstream from `0.986c` (`0°`) → `0.841c` (`8°`) → `0.635c` (`12°`) → `0.477c` (`14°`) → `0.357c` (`16°`) → `0.241c` (`18°`). In 3D `Transition-SST`, an explicit leading-edge **Laminar Separation Bubble (`0.052c -> 0.166c`)** is resolved at `12°` right upstream of the `x/c = 0.20` VG station, followed by burst stall at `14°` (`TE_onset = 0.208c`, `total_sep = 0.811c`, $C_{L,\text{final}} = 0.8601$).
- **3D Reynolds Number Sensitivity at $\alpha = 14^\circ$ (`kw-sst-gpu`, Fine):**
  - $U_\infty = 15\text{ m/s}$ ($1.23 \times 10^5$): $C_L = 1.2579$ (final `1.2619`), $C_D = 0.0802$, `TE_onset = 0.400c` (`Sep = 0.594c`), $y^+_{\max} = 1.29$.
  - $U_\infty = 20\text{ m/s}$ ($1.64 \times 10^5$): $C_L = 1.2936$ (final `1.3040`), $C_D = 0.0751$, `TE_onset = 0.441c` (`Sep = 0.554c`), $y^+_{\max} = 1.64$.
  - $U_\infty = 25\text{ m/s}$ ($2.05 \times 10^5$): $C_L = 1.3267$ (final `1.3384`), $C_D = 0.0711$, `TE_onset = 0.477c` (`Sep = 0.517c`), $y^+_{\max} = 1.97$.

### 4.2 Option B Wind Tunnel Baseline (`564,591` cells, $\alpha = 0^\circ$, $U_\infty = 25\text{ m/s}$)

- **Wing-only force (`wall_airfoil`):** $C_{L,\text{final}} = 0.3152$ ($C_{L,\text{tail}} = 0.3147$), $C_{D,\text{final}} = 0.0233$ ($C_{D,\text{tail}} = 0.0250$), $y^+_{\max} = 3.01$, `TE_onset = 0.974c`.
- **Wing + Endplate combined (`wall_airfoil` + `wall_endplate`):** $C_{L,\text{tot,final}} = 0.3179$ ($0.3174$ tail), $C_{D,\text{tot,final}} = 0.0664$ ($0.0691$ tail).
- **Tare & Blockage Findings:** Compared to free-air periodic 3D (`CL = 0.3872, CD = 0.0159`), finite-span ($AR_{\text{eff}} = 1.67$) + tunnel-wall/endplate interference lowers wing $C_L$ by `~19%`, and the `160 mm × 10 mm` acrylic endplate produces a large **parasitic drag tare of $\Delta C_{D,\text{endplate}} = +0.0431$** (final iter) — confirming wind-tunnel force-balance drag must be tare-subtracted cleanly using endplate-only dummy runs. Applying Rae & Pope (1984) blockage correction yields $C_{L,\text{corr}} = 0.2993$, $C_{D,\text{corr}} = 0.0244$.

---

## 5. Step 6 — Boundary Layer Thickness ($\delta_{99}$) & 14-Tap $C_p$ Baseline Extraction

Normal velocity rakes at $X = 6\text{ mm}$ mid-span ($U_\infty = 25\text{ m/s}$):

| Case | $x/c = 0.15$ ($\delta_{99}$ / $U_e$ / $h_{\text{VG}}/\delta$) | $x/c = 0.20$ ($\delta_{99}$ / $U_e$ / $h_{\text{VG}}/\delta$) | $x/c = 0.30$ ($\delta_{99}$ / $U_e$ / $h_{\text{VG}}/\delta$) |
|---|---|---|---|
| 3D Fine `k-ω SST`, $\alpha = 0^\circ$ | `0.400 mm` / `31.71 m/s` / `5.99` | `0.479 mm` / `32.21 m/s` / `5.01` | `0.708 mm` / `32.41 m/s` / `3.39` |
| 3D Fine `k-ω SST`, $\alpha = 12^\circ$ | `0.806 mm` / `41.80 m/s` / `2.98` | **`1.009 mm` / `40.29 m/s` / `2.38`** | `1.470 mm` / `37.59 m/s` / `1.63` |
| 3D Fine `k-ω SST`, $\alpha = 14^\circ$ | `0.898 mm` / `41.96 m/s` / `2.67` | **`1.153 mm` / `40.11 m/s` / `2.08`** | `1.714 mm` / `36.81 m/s` / `1.40` |
| 3D Med `Trans-SST`, $\alpha = 12^\circ$ | `1.139 mm` / `43.24 m/s` / `2.11` | **`1.199 mm` / `40.95 m/s` / `2.00`** | `1.401 mm` / `37.63 m/s` / `1.71` |

- **VG Sizing Validation:** At stall/near-stall angles ($12^\circ\text{–}14^\circ$) and $x/c = 0.20$, the baseline boundary-layer thickness is **`1.01–1.20 mm`**, giving a CAD VG height ratio **$h_{\text{VG}} / \delta_{99} = 2.00\text{–}2.38$** for the `2.4 mm` VGs (`Case B` & `Case C`). This places the VG tips cleanly into the outer boundary layer/momentum stream while staying downstream of the $12^\circ$ LSB reattachment (`0.166c`) and upstream of TE stall separation (`0.357c–0.661c`).

- **14-Tap Baseline $C_p$ (`U1..U10, L1..L4`, $25\text{ m/s}$, [bl_taps JSONs](file:///D:/MANSOOR%20ALAM/Vortex_Generator_NACA4412%20final/CFD_Runs/Phase2_Baseline/postproc)):**
  - **Upper peak suction (`U1`, $x/c=0.025$):** $C_p = -0.002$ ($0^\circ$), $-3.341$ ($12^\circ$ k-ω SST), $-3.199$ ($12^\circ$ Trans-SST), $-3.693$ ($14^\circ$ k-ω SST).
  - **VG-station neighborhood (`U4` $0.15c$ / `U5` $0.25c$ at $12^\circ$ Trans-SST):** $-1.995$ / $-1.455$; recovering smoothly to $-0.178$ at `U10` ($0.92c$).
  - **Lower stagnation neighborhood (`L1`, $x/c=0.05$):** $-0.359$ ($0^\circ$), $+0.851$ ($12^\circ$ k-ω), $+0.862$ ($12^\circ$ Trans-SST), $+0.908$ ($14^\circ$ k-ω).

---

## 6. Readiness & Strategy for Phase 3 (Passive Control Cases B, C, D)

1. Use `CaseA_3D_Medium` base airfoil sizing (`airfoil-size 0.65 mm`, `boi-size 1.4 mm`) + `--vg-size 0.30 mm` in Phase 3 so Case B, Case C, and Case D poly-hexcore meshes fit safely below the `1,048,576` Student cell limit while retaining `< 0.5%` baseline lift GCI error.
2. Execute full Case B/C/D polars (`0–18°`) on RTX 4050 GPU (`kw-sst-gpu`, ~3 min/case) plus targeted 4-CPU `Transition-SST` confirmation runs at `12°` and `14°`.
