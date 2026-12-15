# Parametric Geometry Specification — NACA 4412 & Bio-Inspired Vortex Generators

This document lists the exact engineering dimensions used across all 3D SolidWorks models (`.SLDPRT` / `.SLDASM`), CFD exports (`.x_t` / `.step`), and 3D-printing `.STL` files.

---

## 1. Baseline Wing (`NACA 4412`)
* **CAD Coordinate System:** **`Span = X`** (`-100 mm` to `+100 mm`), **`Chord = +Y`** (`0.0 mm` LE to `120.0 mm` TE), **`Thickness / Lift = +Z`**
* **Airfoil Series:** NACA 4412 ($m = 4\%$, $p = 40\%$, $t = 12\%$)
* **Chord Length ($c$):** `120.0 mm` (`Y = 0` to `120.0 mm`)
* **Wing Span ($b$):** `200.0 mm` (`X = -100.0 mm` to `+100.0 mm`, symmetric about mid-span `X = 0`)
* **Trailing-Edge Thickness:** `0.30 mm` (finite printable & meshable edge)
* **Quarter-Chord Mounting Bore (`WindTunnel_Print` config):** $\varnothing 8.0\text{ mm}$ full through-bore (`X = -100` to `+100 mm`) centered at $y/c = 0.25$ ($Y_{\text{chord}} = 30.0\text{ mm}$, local mid-thickness $Z_{\text{thick}} = 4.125\text{ mm}$)
* **Secondary Endplate Alignment Pin Bore (`WindTunnel_Print` config):** $\varnothing 3.0\text{ mm}$ full through-bore (`X = -100` to `+100 mm`) at $y/c = 0.70$ ($Y_{\text{chord}} = 84.0\text{ mm}$, $Z_{\text{thick}} = 4.125\text{ mm}$)
* **Circular Endplates:** $\varnothing 160.0\text{ mm}$ outer diameter, `2.0 mm` thickness, concentric $\varnothing 8.0\text{ mm}$ and $\varnothing 3.0\text{ mm}$ mounting holes (plus matching `14 × Ø1.5 mm` tap-port pass-through holes in `NACA4412_Endplate_160mm_WithTapPorts.STL`).

---

## 2. Vortex Generator Array Parameters (Cases B, C, D)
* **Streamwise Center Position:** $y/c = 0.20$ ($Y_{\text{center}} = 24.0\text{ mm}$ from leading edge)
* **Array Type:** Counter-rotating diverging vane pairs (`/ \`), producing **common-flow-up** at pair centers (`X = 0, ±12... mm`) and **common-flow-down** momentum transfer between adjacent pairs (`X = ±6, ±18... mm`)
* **Spanwise Coverage:** **13 Pairs (26 Individual Vanes)** centered symmetrically about mid-span ($X = -72.0\text{ mm}$ to $+72.0\text{ mm}$, leaving `28 mm` clear on each wingtip from tunnel wall/endplate boundary layers)
* **Inter-Pair Pitch ($\lambda$):** `12.0 mm` ($\lambda / h_{\max} = 5.0$)
* **Intra-Pair Center-to-Center Spacing ($d$):** `5.0 mm` ($d / h_{\max} = 2.08$; LE gap $\approx 2.96\text{ mm}$, TE gap $\approx 7.04\text{ mm}$)
* **Yaw / Angle of Incidence ($\beta$):** $\pm 18.0^\circ$ relative to freestream (Godard & Stanislas, 2006 optimum)
* **Vane Length ($l$):** `6.6 mm`
* **Vane Thickness ($t_{\text{vg}}$):** `0.65 mm` (SLA-printable & rigid under $25\text{ m/s}$ load)

---

## 3. Configuration-Specific Vane Profiles

| Configuration | Vane Profile Shape | Leading-Edge Height ($h_{\text{LE}}$) | Trailing-Edge Height ($h_{\text{TE}}$) | Bio-Inspired / Passive Feature |
| :--- | :--- | :--- | :--- | :--- |
| **Case A** | Clean NACA 4412 (No VGs) | — | — | Baseline control surface |
| **Case B** | Cropped-Delta Vane | `0.50 mm` | `2.40 mm` | Straight sloped top edge (industry benchmark) |
| **Case C** | Bio-Inspired Serrated Vane | `0.50 mm` | `2.40 mm` | **4 owl-wing / tubercle sawtooth serrations** (`0.40 mm` depth) along the sloped top/leading edge |
| **Case D** | Hybrid Serrated + Slotted Vane | `0.50 mm` | `2.40 mm` | **4 top-edge serrations (`0.40 mm` depth)** + **chordwise oval micro-bleed slot** (`1.70 mm` long $\times$ `0.45 mm` high) near the rear-lower core |
