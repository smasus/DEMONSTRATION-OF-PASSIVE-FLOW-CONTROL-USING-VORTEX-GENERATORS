# CFD & CAD Preparation Specification (NACA 4412 — 120 mm Chord)

This document contains all pre-calculated parameters to export your SolidWorks geometry and run external CFD simulations (ANSYS Fluent / CFX / OpenFOAM) for **Phase 2 (Baseline)** and **Phase 4 (Comparative VG Cases)**.

---

## 1. SolidWorks Export Settings (For External CFD)
1. **Suppress non-fluid/mounting holes** (e.g., internal pressure-tap holes and the 8 mm side-wall mounting bore) in a dedicated **`CFD_Clean`** configuration before exporting—this prevents unnecessary tiny mesh cells inside dead holes.
2. **File Format:** Export as **Parasolid (`.x_t`)** (preferred for ANSYS SpaceClaim/DesignModeler) or **STEP AP214 (`.step`)** (universal for OpenFOAM/Star-CCM+).
3. **Units:** Export in **Millimeters (`MMGS`)** or **Meters (`MKS`)** consistently (verify scale upon import: chord must read `0.12 m` / `120 mm`).

---

## 2. Computational Domain & Boundary Conditions

### Exported CAD Coordinate Frame (`.x_t` / `.step`)
* **Chordwise Axis (`LE -> TE`):** **`+Y`** (`0.000 m` to `0.120 m`)
* **Vertical / Lift Axis (`Upper Suction Side`):** **`+Z`** (`-0.0035 m` to `+0.0134 m`)
* **Spanwise Axis:** **`X`** (`-0.100 m` to `+0.100 m`)
* **Inlet Velocity Components for Angle of Attack $\alpha$:** $U_x = 0$, $U_y = U_\infty \cos(\alpha)$, $U_z = U_\infty \sin(\alpha)$ (or rotate the wing by $-\alpha$ around the X-axis in SpaceClaim/mesher).

### Option A: Free-Air Validation Domain (Recommended for Journal Comparison)
* **Domain Type:** 2D/3D C-H Grid or Rectangular Domain
* **Upstream Inlet:** $10c = 1.20\text{ m}$ ahead of Leading Edge
* **Downstream Outlet:** $20c = 2.40\text{ m}$ behind Trailing Edge
* **Top / Bottom Far-Field:** $\pm 10c = \pm 1.20\text{ m}$
* **Spanwise Width (for 3D VG runs):** Model **1 or 2 counter-rotating VG pairs** with **Periodic / Symmetry** side boundaries (cuts mesh count by ~80% while resolving 3D vortices cleanly).

### Option B: Wind Tunnel Blockage-Matched Domain (`300 × 300 mm` Test Section)
* **Included Baseline File:** `CFD_Prep/Fluid_Domains/OptionB_3D_CaseA_Baseline_Tunnel.x_t` (half-span `X ∈ [0, 0.150] m` symmetry domain with `100 mm` half-wing + `2 mm` endplate subtracted, plus `boi_wake` body) for baseline tunnel-blockage verification under Student `v261`'s `1,048,576`-cell cap.
* **Full 26-Vane Tunnel VG Cases (Cases B–D):** Deferred to an Academic Research license or OpenFOAM due to Student `v261`'s `1,048,576`-cell cap.

### Boundary Conditions
* **Air Properties (Standard Sea-Level, update with lab temp/pressure on test day):**
  * $\rho = 1.225\text{ kg/m}^3$, $\mu = 1.7894 \times 10^{-5}\text{ Pa}\cdot\text{s}$
* **Inlet Velocity Components (for Angle of Attack $\alpha$, matching CAD `+Y` chord / `+Z` lift frame):**
  * $U_x = 0$, $U_y = U_\infty \cos(\alpha)$, $U_z = U_\infty \sin(\alpha)$
  * **3-Throttle Sweep:** $U_\infty = 15, 20, 25\text{ m/s}$ ($Re_c \approx 1.23 \times 10^5, 1.64 \times 10^5, 2.05 \times 10^5$)
  * **Turbulence Intensity ($TI$):** Set to `0.5%` (or exact lab tunnel $TI\%$ once measured), Turbulent Viscosity Ratio = `10` (or Hydraulic Diameter = `0.30 m` for tunnel domain).
* **Outlet:** Pressure Outlet (`0 Pa` gauge).
* **Airfoil & VG Surfaces:** No-Slip Stationary Wall.

---

## 3. Pre-Calculated Mesh & Boundary Layer Specs ($y^+ \approx 1$)

To resolve the laminar separation bubble and VG-induced streamwise vortices accurately with **$k\text{-}\omega$ SST**:

| Freestream $U_\infty$ | Reynolds Number ($Re_c$) | Target First-Cell Height $\Delta y_1$ ($y^+ = 1$) | Inflation Layers | Growth Rate |
| :--- | :--- | :--- | :--- | :--- |
| **15 m/s** | $1.23 \times 10^5$ | **0.0185 mm** ($1.85 \times 10^{-5}\text{ m}$) | 20–25 | 1.15–1.20 |
| **20 m/s** | $1.64 \times 10^5$ | **0.0143 mm** ($1.43 \times 10^{-5}\text{ m}$) | 20–25 | 1.15–1.20 |
| **25 m/s** | $2.05 \times 10^5$ | **0.0117 mm** ($1.17 \times 10^{-5}\text{ m}$) | 20–25 | 1.15–1.20 |

> **Note on Mesh Independence (Phase 4):**
> * **ANSYS Student `v261` Budget (`< 1,048,576` cell cap, Option A 1-pair periodic slice):** Use **Coarse ~350k / Medium ~650k / Fine ~950k** cells and verify $C_L$ and $C_D$ vary by $< 1\text{–}2\%$.
> * **Full Research License / OpenFOAM (Full 3D / Option B tunnel):** Use **Coarse ~0.8M / Medium ~1.8M / Fine ~3.5M+** cells.
> * **Hardware Solver Split on ANSYS Student `v261`:** Run steady/URANS **$k\text{-}\omega$ SST** sweeps on GPU (`-gpu`, up to 40 SMs), and run **4-equation Transition SST** checks on CPU (`-t4`, since Fluent GPU solver disables Transition SST).

---

## 4. Analytical Boundary Layer Thickness ($\delta$) Estimates (Pre-CFD Reference)

Flat-plate estimates on $c = 120\text{ mm}$ at $U_\infty = 25\text{ m/s}$ ($Re_c \approx 2.05 \times 10^5$):
* At $x/c = 0.15$ ($18\text{ mm}$): $\delta_{\text{lam}} \approx 0.51\text{ mm}$, $\delta_{\text{turb}} \approx 0.84\text{ mm}$
* At $x/c = 0.20$ ($24\text{ mm}$): $\delta_{\text{lam}} \approx 0.59\text{ mm}$, $\delta_{\text{turb}} \approx 1.06\text{ mm}$

*(On the curved NACA 4412 suction surface under adverse pressure gradient at $\alpha = 12^\circ\text{–}16^\circ$, $\delta$ will be thicker—typically **1.2–2.2 mm**. Phase 2's Baseline CFD will give us the exact $\delta(x/c)$ so we size our VGs at $h \approx 0.6\delta\text{–}1.0\delta$ without over-sizing them.)*

---

## 5. Solver Settings & Post-Processing Metrics
* **Solver:** Pressure-Based, Steady (switch to Transient URANS near/post-stall $\alpha \ge 14^\circ$ if oscillations appear).
* **Turbulence Model:** **$k\text{-}\omega$ SST** (enable **Transition SST / Intermittency** if available, as $Re \approx 2 \times 10^5$ is transitional).
* **Discretization:** Coupled pressure-velocity coupling; Second-Order Upwind for Momentum, $k$, and $\omega$.
* **Monitors:** Track $C_L$, $C_D$, and $C_m$ until residuals $< 10^{-5}$ and force coefficients stabilize ($< 0.1\%$ variation over 200 iterations).
* **Quantifying Flow Separation Reduction:**
  * Extract streamwise **Wall Shear Stress** ($\tau_{w,y}$ for 3D `+Y` chord; $\tau_{w,x}$ for 2D `+X` chord) along the upper surface on the common-flow-down channel (`X = ±6.0 mm`), common-flow-up centerline (`X = 0.0 mm`), and span-averaged planes.
  * Separation point $y_{\text{sep}}$ (or $x_{\text{sep}}$) = where $\tau_{w,\text{streamwise}}$ crosses from $+$ to $\le 0$ (distinguishing any reattaching leading-edge LSB from main trailing-edge stall).
  * Reattachment point $y_{\text{reat}}$ = where $\tau_{w,\text{streamwise}}$ returns to $> 0$ (or Trailing Edge $x/c = 1.0$ if unattached).
  * **Separation Reduction (%):**
    $$\text{Reduction (\%)} = \frac{L_{\text{sep, baseline}} - L_{\text{sep, VG}}}{L_{\text{sep, baseline}}} \times 100\%$$
