# Wind Tunnel Experimental Protocol & Pressure Tap Layout

**Model:** NACA 4412 ($c = 120\text{ mm}$, $b = 200\text{ mm}$, Circular Endplates $D = 160\text{ mm}$)  
**Test Section:** $300\text{ mm} \times 300\text{ mm}$ Subsonic Wind Tunnel  
**VG Array Location:** $x/c = 0.20$ (`Y = 20.8–27.1 mm` in CAD chord frame), 13 Counter-Rotating Diverging Pairs ($\lambda = 12\text{ mm}$ along span `X`, $\beta = \pm 18^\circ$)

---

## 1. Test Matrix (All 4 Configurations)

| Configuration | Description | Angle of Attack ($\alpha$) Sweep | Throttle / Speeds ($U_\infty$) | Measurements |
| :--- | :--- | :--- | :--- | :--- |
| **Case A (Baseline)** | Clean NACA 4412 | $0^\circ \to 20^\circ$ ($2^\circ$ step; $1^\circ$ near $12^\circ\text{–}18^\circ$) | **15, 20, 25 m/s** | Force Balance ($C_L, C_D$), $C_p$ Taps, Tuft Video |
| **Case B (Benchmark)** | Conventional Cropped-Delta VG | $0^\circ \to 20^\circ$ | **25 m/s** (plus **15, 20 m/s** check) | Force Balance, $C_p$ Taps, Tuft Video |
| **Case C (Bio-Serrated)** | Owl/Whale-Inspired Serrated VG | $0^\circ \to 20^\circ$ | **25 m/s** (plus **15, 20 m/s** check) | Force Balance, $C_p$ Taps, Tuft Video |
| **Case D (Hybrid)** | Serrated + Micro-Slotted VG | $0^\circ \to 20^\circ$ | **15, 20, 25 m/s** (full 3-throttle check) | Force Balance, $C_p$ Taps, Tuft Video, Hot-Wire Wake |

---

## 2. Surface Pressure Tap Coordinates (14 Taps, 1.0 mm Dia)

All 4 `Print_Ready_STL_WithTaps/NACA4412_Case*_WithTaps.STL` models feature these exact staggered surface taps (`Ø1.0 mm`) connected internally to `Ø1.2 mm` spanwise ducts (`U1–U10` exiting at `X = +100 mm`, `L1–L4` exiting at `X = -100 mm`), paired with `NACA4412_Endplate_160mm_WithTapPorts.STL` (`14 × Ø1.5 mm` pass-through ports). Diverging VG pairs centered at `X_span = 0, ±12, ±24... mm` produce **common-flow-up** at `X_span = 0 mm` and **common-flow-down** between adjacent pairs at **`X_span = ±6.0 mm`**; Tap `U5` sits at **`X_span = +6.0 mm`** to capture the energized common-flow-down channel.

*(Coordinates match the exported 3D CAD frame: `X_span` = spanwise, `Y_chord` = chordwise `+Y`, `Z_thick` = vertical `+Z`.)*

| Tap ID | Surface | $x/c$ | $X_{\text{span}}$ (mm) | $Y_{\text{chord}}$ (mm) | $Z_{\text{thick}}$ (mm) | Internal Duct $Z$ (mm) | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **U1** | Upper | 0.025 | -3.0 | 2.42 | +3.67 | +2.07 | Leading-edge suction peak |
| **U2** | Upper | 0.060 | +3.0 | 6.43 | +5.87 | +4.27 | Suction peak / LSB onset |
| **U3** | Upper | 0.100 | -4.5 | 11.17 | +7.66 | +6.06 | Pre-VG acceleration |
| **U4** | Upper | 0.150 | +4.5 | 17.20 | +9.29 | +7.69 | Just upstream of VG array |
| **U5** | Upper | 0.250 | **+6.0** | 29.47 | +11.23 | +9.65 | Immediately downstream (common-flow-down) |
| **U6** | Upper | 0.350 | -6.0 | 41.82 | +11.86 | +10.26 | Mid-chord recovery (common-flow-down) |
| **U7** | Upper | 0.500 | +6.0 | 60.14 | +11.02 | +9.42 | Separation onset monitoring |
| **U8** | Upper | 0.650 | -6.0 | 78.28 | +8.92 | +7.32 | Separation plateau zone |
| **U9** | Upper | 0.800 | +6.0 | 96.28 | +5.80 | +4.20 | Aft separation / reattachment |
| **U10** | Upper | 0.920 | -6.0 | 110.56 | +2.62 | +1.02 | Trailing-edge pressure recovery |
| **L1** | Lower | 0.050 | 0.0 | 6.74 | -3.08 | -1.48 | Stagnation / lower LE |
| **L2** | Lower | 0.200 | -3.0 | 24.69 | -3.25 | -1.65 | Lower forward pressure |
| **L3** | Lower | 0.450 | +3.0 | 53.93 | -1.93 | -0.33 | Lower mid-chord |
| **L4** | Lower | 0.750 | 0.0 | 89.71 | -0.61 | +0.99 | Lower trailing-edge |

---

## 3. Measuring $\ge 25\%$ Flow Separation Reduction Experimentally
1. **Tuft Grid Visualization:** Place 4 spanwise rows $\times$ 6 chordwise columns of 15 mm lightweight silk/cotton tufts on the upper surface ($x/c = 0.30$ to $0.95$). Record 5-second video clips at $\alpha = 12^\circ, 14^\circ, 16^\circ, 18^\circ$. Measure the chordwise fraction of tufts exhibiting steady/intermittent reversal.
2. **$C_p$ Plateau Method:** Identify the chordwise location where $C_p(x/c)$ flattens into a constant pressure plateau; compare plateau length between **Case A** and **Cases B, C, D**.
3. **Post-Processing:** Run `python Experiment_Prep/analyze_cfd_and_tunnel.py --cfd-dir <results_folder> --tunnel-csv <forces.csv>` (from inside your project folder) using standard Python 3.10+ or ANSYS bundled CPython 3.10.
