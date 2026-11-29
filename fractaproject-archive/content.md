# FRACTA Assessment

Public interface text in layout order. The interface.json file includes defaults, choices, and visibility settings.

---

- Global Authorization Key (textbox)

- Unlock (button)

---

## Home & Pricing

FRACTA Project

                                    Discover a streamlined, cloud-based approach to managing asset integrity. By integrating comprehensive engineering solutions and fitness-for-service (FFS) calculations with advanced analytical tools, FRACTA supports operational efficiency, regulatory compliance, and safety standards.

                                    Choose any analysis by the above tabs to begin.

There Isn’t a Flaw We Can’t Assess

                                    Empower inspection and integrity teams with rapid, reliable computational tools for piping, pipelines, and pressure vessels—from initial Level 1 screening to rigorous Level 3 finite element verification.

Standardized API 579 Level 1, 2 & 3 Compliance

Advanced Numerical & Finite Element Integration

Instant, Cloud-Accessible Verification Workflows

- BUY NOW (button)

- REQUEST A CONSULT (button)

### Select a Licensing Plan

PLAN 1

Individual Analyzer

Crypto Discount Available

                                    $100 /mo
                                    or 90 USDT /mo (Crypto)

✓ Any 1 Single Module

✓ API 579 Level 1 & 2

✕ FEA Integration Tools

- Select Plan 1 (button)

PLAN 2

Full Package

Crypto Discount Available

                                    $1500 /mo
                                    or 1400 USDT /mo (Crypto)

✓ All Live Modules

✓ API 579 Level 1 & 2

✕ FEA Integration Tools

- Select Full Package (button)

PLAN 3

Level 3 Expert

Custom Invoicing

                                    Custom Quote
                                    Fiat & Crypto Accepted

✓ All Live Modules

✓ API 579 Level 3

✓ FEA Integration Tools

- Select Custom Quote (button)

### Complete Your Request

You have selected a high-precision analytical processing framework. Provide your engineering credentials to securely initialize your workspace and generate validation reports.

                            Compliance Assured • API 579 Compliant Workflows

- Business Email Address * (textbox)

- Organization / Company Name (textbox)

- ← Cancel Request (button)

- Authorize Request (button)

### Request Expert Consultation

Speak directly with our Fitness-For-Service and finite element analysis specialists regarding Level 3 fitness evaluations, advanced flaw modeling, or bespoke implementations.

                            All information submitted is confidential and bound to non-disclosure engineering standards.

- Full Name * (textbox)

- Phone Number * (textbox)

- Business Email Address * (textbox)

- Company / Organization * (textbox)

- ← Cancel (button)

- Submit Consultation Request (button)

- ← Return to Overview (button)

General Inquiries & Support

                        For technical support or general questions, reach out to info@fractaproject.com or message us directly on WhatsApp:

                            💬 WhatsApp: +98-918-385-3445

© 2026 FRACTA Project. All rights reserved. | Developed byDr. Shahabaldin Zangeneh

## Brittle Fracture Assessment

#### Brittle Fracture, <small>Verification via Example Problem 3.12 of PTB-14 (2023)</small>

---

## Brittle Fracture Assessment / Level 1 / Level 2 Assessment

- 1. Assessment Methodology (accordion)

- Unit System (dropdown)

- Component Geometry (dropdown)

- R_ts Calculation Method (dropdown)

- P_rating [psig or MPa] (Only for Pressure-Temperature Basis) (number)

- 2. Material Configuration (accordion)

- Nominal uncorroded thickness (t_n) [in or mm] (number)

- Material Curve (dropdown)

- Uncorroded governing thickness [in or mm] (number)

- Post-Weld Heat Treated (PWHT) (checkbox)

- P1 Group 1 or P1 Group 2 Material (checkbox)

- 3. Vessel Metrics (General) (accordion)

- Inner Nominal Diameter (D) [in or mm] (number)

- Allowable Material Stress (S) [psi or MPa] (number)

- Joint Efficiency (E) (number)

- Joint Efficiency for R_ts (E*) (number)

- Future Corrosion Allowance [in or mm] (number)

- General Metal Loss [in or mm] (number)

- 4. Component-Specific Metrics (accordion)

- Outside Diameter (D_o) [in or mm] (For Pipe) (number)

- Material Coefficient (Y_B31) (For Pipe) (number)

- Mechanical Allowances (MA) [in or mm] (For Pipe) (number)

- Shape Factor (K) (For Elliptical Head) (number)

- 5. Pressure Boundaries (accordion)

- Starting Pressure [psig or MPa] (number)

- Ending Pressure [psig or MPa] (number)

- Pressure Step Increment [psig or MPa] (number)

- 6. CET Reference (accordion)

- Critical Exposure Temperature [°F or °C] (checkbox)

- Target CET Temperature [°F or °C] (number)

- Target Operating Pressure [psig or MPa] (number)

- RUN Assessment (button)

### Assessment Results

*Awaiting verification pass token confirmation via the global authentication layer...*

- MAT Operating Envelope Display (plot)

- Tabular Stress Verification Tracking Output Matrix (dataframe)

## Brittle Fracture Assessment / Level 3 Advanced Assessment

- 1. General & Geometry (accordion)

- Unit System (dropdown)

- Internal Radius (R_i) [in or mm] (number)

- Wall Thickness (t) [in or mm] (number)

- Flaw Depth Ratio (a) (dropdown)

- Yield Strength (SMYS) [ksi or MPa] (number)

- Tensile Strength (SMTS) [ksi or MPa] (number)

- Assessment Temperature (CET) [°F or °C] (number)

- 2. Material & Toughness (accordion)

- Reference Temperature (T_0) [°F or °C] (number)

- 3. Stresses & Execution (accordion)

**Primary Stress Polynomial Coefficients [ksi or MPa]**

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

**Residual Stress Polynomial Coefficients [ksi or MPa]**

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

### Assessment Results

- Analysis Terminal Output (textbox)

## Brittle Fracture Assessment / Welding Residual Stress (WRS)

- 1. Weld Type & Unit System (accordion)

- Unit System (dropdown)

- Weld Type & Stress Direction (dropdown)

- 2. Welding Parameters (Circ-Perp/R-Pad) (accordion)

- Current (Amps) (number)

- Voltage (Volts) (number)

- Travel Speed [in/sec or mm/sec] (number)

- Weld Width 'w' [in or mm] (number)

- 3. Equipment & Material (accordion)

- Initial Thickness 't0' [in or mm] (number)

- Inside Radius 'r' [in or mm] (number)

- Material Type (For Piping Branch Only) (dropdown)

- Yield Strength Base Value [ksi or MPa] (number)

- Yield Strength Type (Eq 9D.1) (radio)

- 4. Assessment Target (accordion)

- Distance from weld line 'y' [in or mm] (number)

- Component Side (For Corner Joint Attenuation Only) (radio)

- Surface of Origin (radio)

- Apply Post Weld Heat Treatment (PWHT)? (radio)

- Run Assessment (button)

### Assessment Results

- Calculation Context (textbox)

- Stress Profile (plot)

## Brittle Fracture Assessment / Fracture Toughness (Master Curve / Charpy)

- 1. Assessment Method & Basic Setup (accordion)

- Assessment Method (dropdown)

- Unit System (dropdown)

- Yield Strength (SMYS + Margin) [ksi or MPa] (number)

- Sulfur Content (dropdown)

- 2. Option A Inputs (accordion)

*Note: Only used if Option A is selected.*

- ASME Exemption Curve (dropdown)

- 3. Option B & C Inputs (Charpy Results) (accordion)

- Test Temperature (TC_V) [°F or °C] (number)

**Specimen 1**

- Energy [ft-lb or J] (number)

- Shear Area (%) (number)

**Specimen 2**

- Energy [ft-lb or J] (number)

- Shear Area (%) (number)

**Specimen 3**

- Energy [ft-lb or J] (number)

- Shear Area (%) (number)

- Material Type (dropdown)

- ΔT₀ Temperature Shift (dropdown)

- Percent Shear Data Included Above? (checkbox)

- Only Upper-Shelf Data Available? (checkbox)

- 4. Final Assessment Conditions (accordion)

- Assessment Temperature [°F or °C] (number)

- Flaw Length (2c) [in or mm] (number)

- Apply Dynamic Loading Shift (Arrest Toughness) (checkbox)

- Nickel Content (%) - Only used if Dynamic is checked (number)

- Run Assessment (button)

### Assessment Results

- Assessment Results (textbox)

## Corrosion Assessment

## Corrosion Assessment / Corrosion Assessment (API 579 Part 5)

#### Corrosion Assessment, <small>Verification via Example Problem 5.1 of PTB-14 (2023)</small>

- Global Unit System (dropdown)

- Upload CSV Thickness Data (Optional for Level 1) (file)

- 1. General & Thickness Data (accordion)

- Manual Min Measured Thickness (t_mm) [in] (Used if no CSV uploaded) (number)

- Nominal thickness (t_nom) [in] (number)

- Uniform metal loss (LOSS) [in] (number)

- Future Corrosion Allowance (FCA) [in] (number)

- Future Corrosion Allowance for local loss (FCA_ml) [in] (number)

- Diameter of component (D) [in] (number)

- Total longitudinal flaw extent (s) [in] (number)

- Distance to structural discontinuity (Lmsd) [in] (number)

- Grid spacing for Level 2 profile [in] (number)

- 2. Corrosion Rates & Tolerances (accordion)

- Anticipated future corrosion rate in the local metal loss area [in/yr] (number)

- Anticipated future corrosion rate away from the local metal loss [in/yr] (number)

- Estimated rate of change of the length of the region of local metal loss [in/yr] (number)

- Allowable RSF (RSFa) (number)

- 3. Component Geometry & MAWP (accordion)

- Component Type (radio)

- Allowable Stress (S) [psi] (number)

- Weld Joint Efficiency (E) (number)

- Supplemental thickness (t_sl) [in] (number)

- Inside Radius (R) [in] (For Cylinder) (number)

- Outside Diameter (D_o) [in] (For Pipe) (number)

- Mechanical Allowances (MA) [in] (For Pipe) (number)

- ASME B31 Coefficient (Y_B31) (For Pipe) (number)

- Run Assessment (button)

### Results will appear here...

- Screening Curve (plot)

- Critical Thickness Profiles (plot)

## Corrosion Assessment / Corrosion Assessment (ASME B31G)

#### ASME B31G Pipeline Corrosion Assessment

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / Level 0 (Tabular Lookup - Free Access)

- 1. Pipe & Flaw Parameters (accordion)

- Pipe Size Range (D) (dropdown)

- Nominal Wall Thickness (t) (number)

- Maximum Measured Depth (d) (number)

- Measured Longitudinal Extent (L) (number)

- 2. User-Defined ILI Uncertainty (Optional) (accordion)

- Depth ILI Uncertainty (Fraction of t) (number)

- Length ILI Uncertainty (Absolute) (number)

- Evaluate Level 0 (No Key Required) (button)

### Level 0 Results will appear here...

- Level 0 Fitness-For-Purpose Acceptance Curve (plot)

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / Level 1 (Analytical Method)

- Global Unit System (dropdown)

- Evaluation Method (radio)

- 1. Geometry & Flaw Dimensions (accordion)

- Outside Diameter (D) [in] (number)

- Nominal Wall Thickness (t) [in] (number)

- Max Corrosion Depth (d) [in] (number)

- Longitudinal Extent (L) [in] (number)

- 2. User-Defined Flow Stress & Operating Conditions (accordion)

- User-Defined Flow Stress (S_flow) [psi] (number)

- Operating Pressure (P_o) [psi] (number)

- Safety Factor (SF) (number)

- 3. User-Defined ILI Uncertainty (Optional) (accordion)

- Depth ILI Uncertainty (Fraction of t) (number)

- Length ILI Uncertainty [in] (number)

- Evaluate Level 1 (button)

### Level 1 Results will appear here...

- Level 1 Fitness-For-Purpose Acceptance Curve (plot)

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / ILI Batch Processor & Visualizer (3t Interaction)

- Global Unit System (dropdown)

- ILI Evaluation Level (Authorization Key Required) (radio)

- Pipe Size Range for Level 0 Lookup (D) (dropdown)

- Level 1 Evaluation Method (radio)

- 1. ILI Data Input (File Upload or Direct Entry) (accordion)

- Data Input Method (radio)

- Upload ILI Data (CSV or Excel) (file)

*Required Columns: `Defect_ID`, `Axial_Start`, `Axial_End`, `Circ_Start`, `Circ_End`, `Depth`*

- Paste Tab-Separated Data Here (textbox)

- Load to Table (button)

- 2. Pipe, Flow Stress & Interaction Parameters (accordion)

- Outside Diameter (D) [in] (number)

- Nominal Wall Thickness (t) [in] (number)

- User-Defined Flow Stress (S_flow) [psi] (number)

- Operating Pressure (P_o) [psi] (number)

- Safety Factor (SF) (number)

- Defect Interaction Multiplier (X * t) (number)

- 3. User-Defined ILI Uncertainty (Optional) (accordion)

- Depth ILI Uncertainty (Fraction of t) (number)

- Length ILI Uncertainty [in] (number)

- Process & Visualize Batch ILI (button)

- Processing Status (textbox)

- Download B31G Assessment Results (Excel) (file)

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / ILI Batch Processor & Visualizer (3t Interaction) / Orthographic Layout Plots

- Orthographic Structural Views (plot)

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / ILI Batch Processor & Visualizer (3t Interaction) / Fitness-For-Purpose Analysis (Level 0)

- Level 0 Defect Distribution vs. Acceptability Limits (plot)

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / ILI Batch Processor & Visualizer (3t Interaction) / Fitness-For-Purpose Analysis (Level 1)

- Level 1 Defect Distribution vs. Acceptability Limits (plot)

## Corrosion Assessment / Corrosion Assessment (ASME B31G) / ILI Batch Processor & Visualizer (3t Interaction) / Tabular Grouping & Assessment Results

- Streamlined Analytical Breakdown (dataframe)

## Corrosion Assessment / Corrosion Assessment (API 579 Level 3 FEA)

- Global Unit System (dropdown)

- Select Component Type to Model (radio)

- 1. Main Geometry (accordion)

- Nominal Thickness (mm) (number)

- Inside Diameter (mm) (number)

- Pipe Segment Length (mm) (number)

- Inlet Straight Pipe Length (mm) (number)

- Outlet Straight Pipe Length (mm) (number)

- Elbow Bend Type (radio)

- Bend Angle (degrees) (number)

- Custom Centerline Radius Rc (mm) [Optional] (number)

- 2. Defect Datum & Grid Spacing (accordion)

- Grid Start Distance (mm from inlet tip) (number)

- Grid Circ. Datum (dropdown)

- Longitudinal/Axial Spacing (mm) (number)

- Circumferential Spacing (mm) (number)

- 3. Mesh & Defect Topology (accordion)

- Corrosion Location (radio)

- Abaqus Element Type (radio)

- Global Element Size (mm) [Blank = Nominal] (number)

- 4. Inspection Data & Generation (accordion)

- Upload Excel Matrix (.xlsx) (file)

- Generate .INP File & View Model (button)

- 5. Export (accordion)

- Download Abaqus Input File (.inp) (file)

### Data Verification Viewer

- 3D Model (plot)

- 2D Heatmap (plot)

## Corrosion Assessment / Corrosion Assessment (Dual-Surface FEA)

- Global Unit System (dropdown)

- Nominal Wall Thickness (mm) (number)

- Inside Diameter (mm) (number)

## Corrosion Assessment / Corrosion Assessment (Dual-Surface FEA) / Exterior (OD) Corrosion

- Enable Exterior Metal Loss (checkbox)

- External Defect Scan / Mask (imageeditor)

- Photo Width (mm) (number)

- Photo Height (mm) (number)

- Extract External Boundaries (button)

- Annotated External Surface (Click inside defect to probe) (image)

**Selected External Point:** None

- Remaining Thickness at Point (mm) (number)

- Add Depth Point (button)

- Clear Points for Defect (button)

- Defect Start Axial Distance s (mm) (number)

- Defect Circumferential Datum (dropdown)

## Corrosion Assessment / Corrosion Assessment (Dual-Surface FEA) / Interior (ID) Corrosion

- Enable Interior Metal Loss (checkbox)

- Internal Inspection Scan / Mask (imageeditor)

- Photo Width (mm) (number)

- Photo Height (mm) (number)

- Extract Internal Boundaries (button)

- Annotated Internal Surface (Click inside defect to probe) (image)

**Selected Internal Point:** None

- Remaining Thickness at Point (mm) (number)

- Add Depth Point (button)

- Clear Points for Defect (button)

- Defect Start Axial Distance s (mm) (number)

- Defect Circumferential Datum (dropdown)

### Component Parameters & Mesh Controls

- Component Type (radio)

- Modeled Pipe Length (mm) (number)

- Inlet Straight Length (mm) (number)

- Outlet Straight Length (mm) (number)

- Elbow Bend Type (radio)

- Bend Angle (degrees) (number)

- Custom Radius Rc (mm) (number)

- Element Type (radio)

- Coarse Far-Field Mesh (mm) (number)

- Refined Defect Mesh (mm) (number)

- Internal Pressure (MPa) (number)

- Generate Dual-Surface .INP Model (button)

---

- Dual-Surface 3D Thickness Profile (plot)

- Download Generated Abaqus .INP (file)

## Pitting Assessment

## Pitting Assessment / Pitting Assessment (API 579 Part 6)

#### Pitting Assessment, <small>Verification via Example Problem 6.1 of PTB-14 (2023)</small>

## Pitting Assessment / Pitting Assessment (API 579 Part 6) / Level 1 Assessment

- Unit System (dropdown)

- 1. Image & Detection Setup (accordion)

- Upload Image (For Automatic Density) (image)

- Physical Width of Image [in] (number)

- Darkness Threshold (slider)

- Pit Density (%) [Auto/Manual] (number)

- Max Pit Diameter [in] [Auto/Manual] (number)

- 2. Component Geometry & Parameters (accordion)

- Component Shape (dropdown)

- Uncorroded Thickness (t_c) [in] (number)

- Max Region Pit Depth (w_max) [in] (number)

- Max Pit Depth for LTA (w_pit) [in] (number)

- Component Diameter (D) [in] (number)

- Allowable RSF (number)

- Run Assessment (button)

### Assessment Results Viewer

- Pit Detection Preview (image)

- Assessment Report (textbox)

## Pitting Assessment / Pitting Assessment (API 579 Part 6) / Level 2 (Manual Couple)

- Unit System (dropdown)

- 1. Stress Parameters (accordion)

- Max Principal Stress (sigma_1) [psi] (number)

- Min Principal Stress (sigma_2) [psi] (number)

- 2. Pit Geometry (accordion)

- Diameter Pit 1 (d_1) [in] (number)

- Diameter Pit 2 (d_2) [in] (number)

- R_wt 1 (number)

- R_wt 2 (number)

- Center-to-Center Pitch [in] (number)

- Angle relative to sigma_1 (deg) (number)

- Calculate RSF_k (button)

### Assessment Results Viewer

- Assessment Report (textbox)

## Pitting Assessment / Pitting Assessment (API 579 Part 6) / Level 2 (Automatic Image Analysis)

- Unit System (dropdown)

- 1. Component Geometry & RSF (accordion)

- Inside Diameter D [in] (number)

- Thickness away from pits (t_rd) [in] (number)

- Future Corrosion Allowance (FCA) [in] (number)

- Max Pit Depth (w_max) [in] (number)

- Allowable RSF (number)

- 2. Loading & Settings (accordion)

- Internal Pressure P [psi] (number)

- Joint Efficiency E (number)

- Supplemental Thickness (t_sl) [in] (number)

- Number of worst couples to show (number)

- Pitting Side (S=Same, O=Opposite) (dropdown)

- Component Type (V=Vessel, P=Piping) (dropdown)

- 3. Image & Detection Setup (accordion)

- Upload Component Image (image)

- Image Physical Width [in] (number)

- Darkness Threshold (slider)

- Merge Distance (Fuse Nearby Pits) (slider)

- Run Assessment (button)

### Assessment Results Viewer

## Pitting Assessment / Pitting Assessment (API 579 Part 6) / Level 2 (Automatic Image Analysis) / Pit Detection Preview

- Live Preview (Updates Automatically) (image)

## Pitting Assessment / Pitting Assessment (API 579 Part 6) / Level 2 (Automatic Image Analysis) / Final Evaluated Network

- Evaluated Network (Worst Couple in Red) (image)

- Level 2 Assessment Report (textbox)

## Pitting Assessment / Pitting Morphing FEA (Image-Driven)

- Unit System (dropdown)

- Nominal Wall Thickness (mm) (number)

- Inside Diameter (mm) (number)

- Pitting Surface Mode (radio)

- Exterior (OD) Corrosion Scan (accordion)

- External Scan / Mask (imageeditor)

- Photo Width (mm) (number)

- Photo Height (mm) (number)

- Extract External Boundaries (button)

- Annotated Surface (Click to probe) (image)

- Pit Depth Sizing Method (radio)

- Global Maximum Pit Depth (mm) (number)

**Selected External Point:** None

- Remaining Thickness at Point (mm) (number)

- Add Depth Point (button)

- Clear Points for Defect (button)

- Defect Start Distance s (mm) (number)

- Defect Circ. Datum (dropdown)

- Interior (ID) Corrosion Scan (accordion)

- Internal Scan / Mask (imageeditor)

- Photo Width (mm) (number)

- Photo Height (mm) (number)

- Extract Internal Boundaries (button)

- Annotated Surface (Click to probe) (image)

- Pit Depth Sizing Method (radio)

- Global Maximum Pit Depth (mm) (number)

**Selected Internal Point:** None

- Remaining Thickness at Point (mm) (number)

- Add Depth Point (button)

- Clear Points for Defect (button)

- Defect Start Distance s (mm) (number)

- Defect Circ. Datum (dropdown)

### Component Parameters & Mesh Controls

- Component Type (radio)

- Modeled Pipe Length (mm) (number)

- Inlet Straight Length (mm) (number)

- Outlet Straight Length (mm) (number)

- Elbow Bend Type (radio)

- Bend Angle (degrees) (number)

- Custom Radius Rc (mm) (number)

- Element Type (radio)

- Coarse Far-Field Mesh (mm) (number)

- Refined Defect Mesh (mm) (number)

- Internal Pressure (MPa) (number)

- Generate .INP Pitting Model (button)

---

- Pitting Profile (3D Thickness Mapping) (plot)

- Download Generated Abaqus .INP (file)

## HIC Assessment

## HIC Assessment / HIC Assessment & FAD Curve

#### HIC Assessment, <small>Verification via Example Problem 7.1 of PTB-14 (2023)</small>

- Global Unit System (radio)

---

- 1. General Parameters (accordion)

- Assessment Type (radio)

- HIC Identification (textbox)

- HIC Dimension [s] (in) (number)

- HIC Dimension [c] (in) (number)

- Internal Diameter [ID] (in) (number)

- Depth of HIC damage [wH] (in) (number)

- 2. Thickness & Geometry (accordion)

- Nominal Thickness [t-nom] (in) (number)

- Material Loss [LOSS] (in) (number)

- Future Corrosion Allowance [FCA] (in) (number)

- Spacing to weld joint [Lw] (in) (number)

- Spacing to major structural discontinuity [Lmsd] (in) (number)

- Min thickness to internal surface [tmm-ID] (in) (number)

- Min thickness to external surface [tmm-OD] (in) (number)

- Edge-to-edge spacing [L-HS] (in) [Subsurface only] (number)

- 3. Operating Conditions & Pipe Info (accordion)

- Allowable Stress [S] (psi) (number)

- Weld Joint Efficiency [E] (number)

- Is equipment still in hydrogen charging service? (checkbox)

- Outside Diameter [Do] (in) [Pipe Only] (number)

- Mechanical Allowance [MA] (in) [Pipe Only] (number)

- Material [Pipe Only] (dropdown)

- Design Temperature (°F) [Pipe Only] (number)

- 4. Fracture Material Properties (FAD) (accordion)

- Design Pressure (psi) (number)

- Membrane Stress (σm) [Subsurface Only] (psi) (number)

- Bending Stress (σb) [Subsurface Only] (psi) (number)

- Yield Strength (psi) (number)

- Tensile Strength (psi) (number)

- Fracture Toughness (ksi*sqrt(in)) (number)

- Total width 'W' [Subsurface Only] (in) (number)

- Run Assessment (button)

- Engineering Assessment Report (textbox)

- Failure Assessment Diagram (FAD) (plot)

## HIC Assessment / API 579 Flaw Visualizer & Combination Tool

#### Flaw Grouping & Clustered Defect Aggregation Module

- Assessment Methodology (radio)

- Outside Diameter (OD) [mm] (number)

- Cylinder Length (Axial) [mm] (number)

- Initial Thickness (t0) [mm] (number)

- Corroded Thickness (tc) [mm] (number)

- Volumetric Spacing Multiplier (X * tc) (number)

## HIC Assessment / API 579 Flaw Visualizer & Combination Tool / Data Table

## HIC Assessment / API 579 Flaw Visualizer & Combination Tool / Paste Excel Data

- Paste Tab-Separated Data Here (textbox)

- Load Data to Table (button)

- If 'Ds' & 'De' are blank, assume: (radio)

- Evaluate API 579 Combination (button)

## HIC Assessment / API 579 Flaw Visualizer & Combination Tool / Orthographic Layout Plots

- Orthographic Structural Views (plot)

## HIC Assessment / API 579 Flaw Visualizer & Combination Tool / Tabular Geometry Matrix

- Compliance Table Representation (plot)

- Engineering Combination Summary (textbox)

## HIC Assessment / ILI & Large Dataset Batch Tool

- Batch Unit System (Auto-Converts Values) (radio)

- Combination Mode (radio)

- 1. Equipment Geometry & Thickness (accordion)

- Assessment Type (radio)

- Internal Diameter [ID] (in) (number)

- Outside Diameter [Do] (in) [Pipe Only] (number)

- Equipment / Pipeline Axial Length [H] (in) (number)

- Nominal Thickness [t-nom] (in) (number)

- Material Loss [LOSS] (in) (number)

- Future Corrosion Allowance [FCA] (in) (number)

- 2. Operating Conditions & Pipe Info (accordion)

- Allowable Stress [S] (psi) (number)

- Weld Joint Efficiency [E] (number)

- Is equipment still in hydrogen charging service? (checkbox)

- Mechanical Allowance [MA] (in) [Pipe Only] (number)

- Material [Pipe Only] (dropdown)

- Design Temperature (°F) [Pipe Only] (number)

- 3. Fracture Material Properties (accordion)

- Design Pressure (psi) (number)

- Membrane Stress (σm) [Subsurface Only] (psi) (number)

- Bending Stress (σb) [Subsurface Only] (psi) (number)

- Yield Strength (psi) (number)

- Tensile Strength (psi) (number)

- Fracture Toughness (ksi*sqrt(in)) (number)

- Total Width 'W' [Subsurface Only] (in) (number)

---

- Active Data Source (radio)

## HIC Assessment / ILI & Large Dataset Batch Tool / 1. Upload ILI File

- Upload Excel (.xlsx, .xls) or CSV (.csv) [Columns: X Start, X End, Y Start, Y End, Ds, De, Lw, Lmsd] (file)

## HIC Assessment / ILI & Large Dataset Batch Tool / 2. Manual Data Table

## HIC Assessment / ILI & Large Dataset Batch Tool / 3. Paste Excel Data

- Paste Tab-Separated Data Here (Loads into Manual Table) (textbox)

- Load Pasted Data to Manual Table (button)

- If 'Ds' & 'De' are blank, assume: (radio)

- Run Assessment (button)

## HIC Assessment / ILI & Large Dataset Batch Tool / Multi-Flaw FAD Diagram

- Batch Failure Assessment Diagram (Valid Level 2 HIC Flaws) (plot)

## HIC Assessment / ILI & Large Dataset Batch Tool / WebGL Orthographic Shell Layout

- High-Speed WebGL Structural Views (8tc Grouping) (plot)

## HIC Assessment / ILI & Large Dataset Batch Tool / Part 7 & Part 9 Assessment Table + Export

- Download Full Part 7 & Part 9 Results (.xlsx) (file)

- Complete Batch Engineering Results Table (dataframe)

- Assessment Summary Report (textbox)

## Out-Of-Roundness Assessment

#### Out-Of-Roundness Assessment, <small>Verification via Example Problem 8.5 of PTB-14 (2023)</small>

---

## Out-Of-Roundness Assessment / Level 2 General (Arbitrary Shape) Out-Of-Roundness

- Global Unit System (radio)

- Paste 24 Measurements (Ri) [in] (textbox)

- Young's Modulus (E) [psi] (number)

- Poisson's Ratio (ν) (number)

- Corroded wall thickness (tc) [in] (number)

- Nominal Radius (R) [in] (number)

- Design pressure (P) [psi] (number)

- Corrected Factor (Hf) (number)

- Allowable Stress (Sa) [psi] (number)

- Primary Membrane (σm) [psi] (number)

- Secondary Membrane (σms) [psi] (number)

- Secondary Bending (Rbs) (number)

- Calculate RSF & Generate Plots (button)

- Max Bending Stress Ratio (Rb) (textbox)

- Remaining Strength Factor (RSF) (textbox)

- Fourier Coefficients (dataframe)

- Cross Section Profile (plot)

- Bending Stress Profile (plot)

## Out-Of-Roundness Assessment / Out-Of-Roundness Abaqus Generator

- Unit System (radio)

CSV must have columns: **Chainage, Arm1, Arm2... ArmN**

- Upload raw_data.csv (file)

- Number of Column Data (number)

- Abaqus Mesh Parameters (accordion)

- Nominal Inner Radius [in] (number)

- Wall Thickness [in] (number)

- Pipe Length [in] (number)

- Mesh Size [in] (number)

- Start Chainage [in] (number)

- Process & Generate .INP (button)

- Status (textbox)

- Axial Spline Interpolations (plot)

- Download Abaqus .INP File (file)

## Dent and Gouge Assessment

## Dent and Gouge Assessment / Dent Assessment & ILI

- Upload raw_caliper_data.csv (file)

- Select Abaqus Target Setup (radio)

- Select Element Type (radio)

- Nominal Inner Radius (m) [0 = Auto from CSV] (number)

- Pipe Segment Length (m) [0 = Auto from CSV] (number)

- Wall Thickness (mm) (number)

- Elements Through Thickness (number)

- Generate .INP File & Plot (button)

## Dent and Gouge Assessment / Dent Assessment & ILI / 2D Spline Verification

- 2D Caliper Arm Interpolations (plot)

## Dent and Gouge Assessment / Dent Assessment & ILI / 3D Pipe Geometry

- 3D Interpolated Pipe Form (plot)

- Download Abaqus Input File (.inp) (file)

## Dent and Gouge Assessment / Gouge Assessment

### 1. Upload & Draw (Optional)

- Capture Defect & Draw Mask (imageeditor)

- Photo Width (mm) (number)

- Photo Height (mm) (number)

- Nominal Wall Thickness (mm) (number)

- Extract Boundaries (button)

### 2. Multi-Point Depth Mapping

- Detected Defects (Click ANY location inside to add points) (image)

**Selected Point:** None

- Assign Min Thickness (mm) (number)

- Add Depth Point (button)

- Clear Points for Selected Defect (button)

### 3. Component Settings & Dual-Scale Mesh

- Component Type (radio)

- Inside Diameter (mm) (number)

- Modeled Segment Length (mm) (number)

- Inlet Straight Length (mm) (number)

- Outlet Straight Length (mm) (number)

- Elbow Bend Type (radio)

- Bend Angle (degrees) (number)

- Custom Radius Rc (mm) (number)

- Advanced: Defect Location on Assembly (accordion)

- Grid Start Distance (mm from inlet tip) (number)

- Grid Circ. Datum (dropdown)

- Corrosion/Gouge Location (radio)

- Element Type (radio)

- Far-Field Coarse Mesh (mm) (number)

- Defect Refined Mesh (mm) (number)

- Internal Pressure (MPa) (number)

- Generate .INP Model (button)

---

- Mapped 3D Topography (plot)

- Download Ready-to-Run .inp File (file)

## Dent and Gouge Assessment / Dent & Gouge Assessment

### 1. Caliper Dent & Gouge Image Upload

- Upload Dent Caliper CSV (file)

- Gouge Photo / Mask (imageeditor)

- Photo Width (mm) (number)

- Photo Height (mm) (number)

- Nominal Thickness (mm) (number)

- Extract Boundaries (button)

### 2. Gouge Depth Multi-Point Probing

- Defects (Click inside boundary to set depth) (image)

**Selected Gouge:** None

- Assign Remaining Thickness (mm) (number)

- Add Depth Point (button)

- Clear Defect Points (button)

### 3. Spatial Superimposition Alignment

- Nominal Inner Radius (m) [0 = Auto from CSV] (number)

- Gouge Center Z along Pipe (m) (number)

- Gouge Center Orientation (deg, 0-360) (number)

- Gouge Location (radio)

- Element Type (radio)

- Modeled Pipe Length (m) (number)

- Target Mesh Size (m) (number)

- Internal Pressure (MPa) (number)

- Generate Superimposed Model (button)

---

- Superimposed 3D Dent & Gouge Profile (plot)

- Download Combined Abaqus File (.inp) (file)

## Dent and Gouge Assessment / Dent Assessment API 1183

- Unit System (API 1183 / API 579 Part 12) (radio)

---

## Dent and Gouge Assessment / Dent Assessment API 1183 / 1. Fatigue Screening

- Assessment Mode (radio)

- Pipe outer diameter (OD) [in] (number)

- Pipe wall thickness (t) [in] (number)

- SMYS [ksi] (number)

- SSI [cycles/yr] (number)

- Target Life Y_targ [years] (number)

- Time Span [years] (number)

- Total dent deformation depth normalized by pipe diameter (%)  (number)

- Single Dent: Restraint Type (dropdown)

- Unrestrained Service History (Level 0) (dropdown)

- Unrestrained K_M^Max Method (Level 0.5) (dropdown)

- Pressure Cycles (Paste 3 cols: Pmin %SMYS, Pmax %SMYS, n) (textbox)

- Batch ILI Dents (Used in Batch Mode — Paste 3 cols: Dent_ID, d_tot_%OD, Restraint_Type) (textbox)

- Run Fatigue Screening (button)

*Click **Run Fatigue Screening** to evaluate Level 0 and Level 0.5.*

- Screening Results (Table A.5 / Batch ILI Summary) (dataframe)

## Dent and Gouge Assessment / Dent Assessment API 1183 / 2. Level 2 Shape Parameter Assessment

- Pipe outer diameter (OD) [in] (number)

- Pipe wall thickness (t) [in] (number)

- SMYS [ksi] (number)

- Axial Baseline [in] (number)

- λ_L (Unrestrained) (number)

- λ_H (Unrestrained) (number)

- Axial Profile (Paste 2 cols: x_in, y_in) (textbox)

- Transverse Profile (Paste 2 cols: x_in, y_in) (textbox)

- Pressure Cycles (Paste 3 cols: Pmin, Pmax, n) (textbox)

- Run Assessment (button)

*Click **Run Assessment** to generate results.*

## Dent and Gouge Assessment / Dent Assessment API 1183 / 2. Level 2 Shape Parameter Assessment / 1. Restraint Parameter (ρ) & Summary

- Equation (A.1) Four-Quadrant Restraint Results (dataframe)

- Pipe & Dent Depth Summary (dataframe)

- Table A.1 — Calculated Axial Lengths & Areas (dataframe)

- Table A.1 — Calculated Transverse Lengths & Areas (dataframe)

## Dent and Gouge Assessment / Dent Assessment API 1183 / 2. Level 2 Shape Parameter Assessment / 2. Level 2 Fatigue Life (All 4 Quadrants)

- Four-Quadrant Fatigue Summary (Lowest Life Governs) (dataframe)

- Governing Quadrant — Table A.9 Shape Parameter Details (dataframe)

- Governing Quadrant — Table A.10 Damage Calculation (dataframe)

- Governing Quadrant Annual Damage Contribution (plot)

## Dent and Gouge Assessment / Dent Assessment API 1183 / 2. Level 2 Shape Parameter Assessment / 3. Axial & Transverse Profile Plots

- Dent Axial Profile (plot)

- Dent Transverse Profile (plot)

## Dent and Gouge Assessment / Dent Assessment API 1183 / 3. API 579-1 Part 12 (Level 1 & Level 2)

- Assessment Mode (radio)

- Outside Diameter, D_o [in] (number)

- Measured Wall Thickness, t_rd [in] (number)

- Future Corrosion Allowance, FCA [in] (number)

- SMYS [ksi] (number)

- Ultimate Tensile Strength, σ_UTS [psi] (number)

- Allowable Stress, S [psi] (number)

- Max Operating Pressure, P_max [psi] (number)

- Min Operating Pressure, P_min [psi] (number)

- Weld Joint Efficiency, E (number)

- Y_B31 Factor (number)

- α_c (6.42 for 95% conf.) (number)

- Unpressurized Dent Depth, d_d0 [in] (number)

- Dent Radius, r_d [in] (number)

- Distance to Discontinuity, L_msd [in] (number)

- Distance to Nearest Weld, L_w [in] (number)

- Batch ILI Dents (Paste 5 cols: Dent_ID, d_d0 in, r_d in, L_msd in, L_w in) (textbox)

- Run API 579-1 Part 12 Assessment (button)

*Click **Run API 579-1 Part 12 Assessment** to evaluate Applicability, Level 1, and Level 2.*

- API 579-1 Part 12 Results (Single Step-by-Step / Batch ILI Table) (dataframe)

## Dent and Gouge Assessment / Material Properties for Stress Analysis

- Unit System (dropdown)

- Material Class (API 579 Table 2E.8) (dropdown)

- Yield Strength (S_y) (number)

- Tensile Strength (S_u) (number)

- Modulus of Elasticity (E_y) (number)

---

**Select Evaluation Mode:**

## Dent and Gouge Assessment / Material Properties for Stress Analysis / Room Temp (MPC)

*Uses Shared Material Inputs and Selected Unit System directly.*

- Generate Curves (button)

## Dent and Gouge Assessment / Material Properties for Stress Analysis / High Temp (MPC)

- Mat. Pointer S_y (1-9) (dropdown)

- Mat. Pointer S_u (1-9) (dropdown)

- Design Temperature (number)

- Young's Modulus @ Temperature (number)

- Generate Curves (button)

## Dent and Gouge Assessment / Material Properties for Stress Analysis / Isochronous (API 579 Omega)

- Design Temperature (°C / °F) (number)

- Max Total Strain Cutoff (e.g. 0.05 = 5%) (number)

- Isochronous Times (hours) (textbox)

**MPC Omega Coefficients (A0 - A4 & DELTA_sr)**

- A0 (number)

- A1 (number)

- A2 (number)

- A3 (number)

- A4 (number)

- DELTA_sr (number)

**MPC Omega Coefficients (B0 - B4 & DELTA_cd)**

- B0 (number)

- B1 (number)

- B2 (number)

- B3 (number)

- B4 (number)

- DELTA_cd (number)

- Generate Isochronous Curves (button)

**Material Properties & Output**

- Constants & Evaluation Summary (textbox)

- Abaqus / Material Cards (textbox)

- Pure Instantaneous Stress-Strain (No Creep) (plot)

- Isochronous Stress-Strain Curves (With Creep) (plot)

## Bulge Assessment

#### Bulge Assessment & Nozzle Modeler

---

- Global Unit System (radio)

- 1. Global Cylinder Parameters (accordion)

- Nominal Radius [in] (number)

- Cylinder Height [in] (number)

- Shell Thickness [in] (number)

- Mesh Element Size [in] (number)

- 2. Localized Bulges Definition (accordion)

- 3. Multiple Nozzles Definition (accordion)

- Preview Visualizations & Generate .INP Model (button)

- Download Abaqus Input File (.inp) (file)

### Assessment Results Viewer

- 3D Geometry (plot)

- 2D Unrolled Heatmap (plot)

## Fracture Assessment

## Fracture Assessment / Level 3 Method A Assessment

## Fracture Assessment / Level 3 Method A Assessment / KPECE2

#### Plate – Embedded Crack, Elliptical Shape, Through-Wall Fourth Order Polynomial Stress Distribution

- Global Unit System (radio)

### Geometry

- Crack half-depth (a) (number)

- Crack half-length (c) (number)

- Wall Thickness (t) (number)

- Distance from plate surface to crack center (d1) (number)

- Plate half-width (W) (number)

- Is this component a cylinder/sphere with Ri/t >= 5? (checkbox)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Primary Stresses

- Internal pressure on crack face (p_c) (number)

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

### Residual / Secondary Stresses

- Consider residual/secondary stresses? (checkbox)

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

- Validation Report & Output Console (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method A Assessment / KCSCLE2

#### Cylinder – Surface Crack, Longitudinal Direction – Semi-Elliptical Shape, Through-Wall Fourth Order Polynomial Stress Distribution, <small>Verification via Example Problem 9.5 of PTB-14 (2023)</small>

- Global Unit System (radio)

### Geometry

- Inside Radius (Ri) (number)

- Wall Thickness (t) (number)

- Crack Depth (a) (number)

- Crack half-length (c) (number)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Primary Stresses

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

### Residual / Secondary Stresses

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

- Validation Report & Output Console (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method A Assessment / KCSCCE2

#### Cylinder – Surface Crack, Circumferential Direction – Semi-Elliptical Shape, Through-Wall Fourth Order Polynomial Stress Distribution with a Net Section Bending Stress, <small>Verification via Example Problem 9.7 of PTB-14 (2023)</small>

- Unit System (radio)

### Geometry

- Inside Radius (Ri) (number)

- Wall Thickness (t) (number)

- Crack Depth (a) (number)

- Crack half-length (c) (number)

- Is Internal Crack? (checkbox)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Applied Loads

- Internal Pressure (p) (number)

- Net Bending Moment (M) (number)

- External Axial Force (F) (number)

- Other Primary Membrane (Pm) (number)

- Primary Bending (Pb) (number)

### Primary Stresses

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

- Primary sigma_5 (number)

- Primary sigma_6 (number)

### Residual / Secondary Stresses

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

- Validation Report & Output Console (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method A Assessment / KTWCLC

#### Cylinder – Through-Wall Crack, Longitudinal Direction, Fourth Order Polynomial Stress Distribution

- Unit System (radio)

### Geometry

- Inside Radius (Ri) (number)

- Wall Thickness (t) (number)

- Crack half-length (c) (number)

- Crack Location (dropdown)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Primary Stresses

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

### Residual / Secondary Stresses

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

- Validation Report (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method A Assessment / KTWCCC

#### Cylinder – Through-Wall Crack, Circumferential Direction, Fourth Order Polynomial Stress Distribution

- Unit System (radio)

### Geometry

- Inside Radius (Ri) (number)

- Wall Thickness (t) (number)

- Crack half-length (c) (number)

- Crack Location (dropdown)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Primary Stresses

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

### Residual / Secondary Stresses

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

- Validation Report (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method A Assessment / KCSCCL2

#### Cylinder – Surface Crack, Circumferential Direction – 360 Degrees, Through-Wall Fourth Order Polynomial Stress Distribution, <small>Verification via Example Problem 9.6 of PTB-14 (2023)</small>

- Unit System (radio)

### Geometry
*(Note: Flaw length spans full 360° circumference)*

- Inside Radius (Ri) (number)

- Wall Thickness (t) (number)

- Crack Depth (a) (number)

- Is Internal Crack? (checkbox)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Applied Structural Boundary Loads

- Internal Pressure (p) (number)

- Net Section Bending Moment (M) (number)

### Primary Stress Polynomial Mappings

- Primary Sigma 0 (number)

- Primary Sigma 1 (number)

- Primary Sigma 2 (number)

- Primary Sigma 3 (number)

- Primary Sigma 4 (number)

### Residual Stress Polynomial Mappings

- Residual Sigma 0 (number)

- Residual Sigma 1 (number)

- Residual Sigma 2 (number)

- Residual Sigma 3 (number)

- Residual Sigma 4 (number)

- Run Assessment (button)

- Validation Report & Output Console (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method A Assessment / KPECL

#### Plate – Embedded Crack, Infinite Length, Through-Wall Fourth Order Polynomial Stress Distribution

- Global Unit System (radio)

### Geometry

- Crack half-depth (a) (number)

- Plate thickness (t) (number)

- Distance to crack surface (d1) (number)

### Material Properties

- Yield Strength (YS) (number)

- Ultimate Tensile Strength (UTS) (number)

- Fracture Toughness (K_mat) (number)

### Primary Stresses

- Internal pressure on crack face (p_c) (number)

- Primary sigma_0 (number)

- Primary sigma_1 (number)

- Primary sigma_2 (number)

- Primary sigma_3 (number)

- Primary sigma_4 (number)

### Residual / Secondary Stresses

- Consider residual/secondary stresses? (checkbox)

- Residual sigma_0 (number)

- Residual sigma_1 (number)

- Residual sigma_2 (number)

- Residual sigma_3 (number)

- Residual sigma_4 (number)

- Run Assessment (button)

- Validation Report & Output Console (textbox)

- 📄 Download HTML Report (downloadbutton)

- Failure Assessment Diagram (plot)

## Fracture Assessment / Level 3 Method C Assessment

#### Level 3 Method C Assessment – FEA Elastic-Plastic J-Integral FAD Generator, <small>Verification via Example Problem 9.11 of PTB-14 (2023)</small>

- Global Unit System (radio)

### Material & Load Parameters

- Design / Total Load Pressure (MPa) (number)

- Young's Modulus, Ey (GPa) (number)

- Poisson's Ratio, ν (number)

- Yield Strength, σ_ys (MPa) (number)

### Operating Point

- Plot Operating Assessment Point (checkbox)

- Operating Pressure P_op (MPa) (number)

- Material Toughness K_mat (MPa√m) (number)

### Secondary / Residual Stress (Optional)

- Include Welding Residual Stress (K_sr) (checkbox)

- Secondary SIF K_sr (MPa√m) (number)

- Flaw size, a (mm) (number)

- Plane Condition (Flaw Location) (radio)

- Calculate Table & FAD (button)

### FEA Input: Load & J-Integral

- Paste Data Here (Load vs J-Integral [Pa.m]) (textbox)

- Or Upload Excel / CSV file (Optional) (file)

- (FAD Curve) (plot)

- (K vs P) (plot)

### Generated Table

## Fracture Assessment / Abaqus 3D Crack Generator

#### Automated 3D Curved Cylinder Sector & Flaw Meshing Script Generator for Abaqus/CAE

- Global Unit System (radio)

### Flaw Type

- Flaw Orientation (dropdown)

- Flaw Location (dropdown)

### Curved Cylinder Sector Geometry

- Outer Radius (Ro) [in] (number)

- Inner Radius (Ri) [in] [Used in Longitudinal] (number)

- Wall Thickness (t_wall) [in] [Used in Circumferential] (number)

- Extrusion Depth (depth_Z) [in] (number)

- Sector Angle (degrees) (number)

### Crack Parameters

- Crack Depth / Half-Depth (crack_a) [in] (number)

- Circumferential Half-Angle (deg) OR Longitudinal Half-Length (crack_c) [in] (number)

- Inner Ligament (d_inner) [in] [Only for EMBEDDED] (number)

- Expert Meshing & Partitioning Controls (Tube Radii & Seeding) (accordion)

*Inner Wedge Core (`r_in`) is permanently locked to **1 radial element**. Customize `r_in`, `r_out`, `ring`, `arc`, and `crackfront` divisions below.*

- Inner Core Tube Radius (r_in - Always 1 Radial Element) [in] (number)

- Outer Ring Tube Radius (r_out) [in] (number)

- Ring Radial Divisions (ring: r_in to r_out) (number)

- Arc Divisions (arc: Semicircle Divisions) (number)

- Enable Crackfront Seeding (By Number) (checkbox)

- Crackfront Divisions (crackfront: Number of Elements) (number)

- Global Background Seed Size [in] (number)

### Live 3D Geometry & Crack Preview

✅ **Geometry Valid (in):** Ready to generate Abaqus script.

- 3D Sector & Flaw Preview (plot)

### Export Abaqus Python Script

- Generate Abaqus Script (button)

- Download Encrypted Abaqus Script (.py) (file)

## Creep Assessment

#### Creep Assessment, <small>Verification via Example Problem 10.3 of PTB-14 (2023)</small>

---

- 1. System Configuration (Shared Across Levels) (accordion)

- Global Unit System (radio)

- Select Material (dropdown)

- Delta SR (DELTA1 / d_sr) (number)

- Delta CD (DELTA2 / d_cd) (number)

## Creep Assessment / Level 1 / 2 Creep Assessment

- 2. Component Geometry (accordion)

- Outer Radius (Ro) [in] (number)

- Nominal Thickness (t_nom) [in] (number)

- Calculation Radius (r_calc) [in] (Default value is Ro) (number)

- 3. Operating Parameters (accordion)

- Beta factor (number)

- Alpha factor (number)

- Yield Stress (Operating Temp) [psi] (number)

- Yield Stress (Excursion Temp) [psi] (number)

- 4. Sub-increments Data Entry (accordion)

*You can add as many sub-increments (`n=1`, `n=2`, etc.) as you need by pressing the + row button.*

- Run Assessment (button)

### Assessment Results Viewer

- Assessment Summary (textbox)

- Step-by-Step Breakdown (dataframe)

## Creep Assessment / Level 3 Abaqus Subroutine (.for)

### Level 3 Multi-Step Temperature Configuration

*Add rows to define temperatures for each Abaqus step (`KSTEP = 1`, `2`, `3`, etc.).*

- Assessment Regime (IANALYS) (radio)

- Component Geometry / Stress State (IGEOM) (dropdown)

- QTILD Stress Divisor in S1=LOG10(QTILD/Divisor) (dropdown)

- Generate Abaqus Fortran (.for) (button)

### Generated Abaqus CREEP Subroutine

- Fortran Source Code (.for) (code)

- Download .for Subroutine File (file)

## Fire Damage Assessment

#### Fire Damage Assessment, <small>Verification via ASME Section VIII / API 579</small>

---

- Global Unit System (dropdown)

---

## Fire Damage Assessment / Fire Damage Assessment

- 1. Material Configuration (accordion)

- Brinell Hardness (HBW) (number)

- In-service Margin (Cism) (number)

- Allowable Stress at Temp SaT [psi] (number)

- Allowable Stress at Ambient SaA [psi] (number)

- Joint Efficiency (E) (number)

- 2. Geometry Configuration (accordion)

- Geometry Type (dropdown)

- Inside Diameter D_i [in] (number)

- Wall Thickness t [in] (number)

- Supplemental (t_sl / Cone Half-Angle α deg / Elliptical Ratio K) [in] (number)

- RUN Assessment (button)

### Assessment Results

- UTS (textbox)

- Fire Damaged Allowable Stress (Safd) (textbox)

- Governing MAWP (textbox)

### Component Stresses

- Circumferential MAWP (textbox)

- Longitudinal MAWP (textbox)

## Fire Damage Assessment / UTS & Hardness Converter

- 1. Conversion Setup (accordion)

- Conversion Direction (radio)

- Input Value (number)

- Convert (button)

### Conversion Output

- Converted Result (textbox)

## Fire Damage Assessment / Fire-Damaged Nozzle Assessment (ASME Section VIII)

- 1. Design Conditions & Stresses (accordion)

- Shell Type (dropdown)

- Design Pressure (p) [psi] (number)

- Shell Allowable Stress (Sv) [psi] (number)

- Nozzle Allowable Stress (Sn) [psi] (number)

- Pad Allowable Stress (Sp) [psi] (number)

- Nozzle Type (dropdown)

- 2. Joint & Correction Factors (accordion)

- Shell Joint Efficiency (E1) (number)

- Nozzle Joint Efficiency (En) (number)

- Correction Factor (F) (number)

- Reinforcement Joint Eff. (Jr) (number)

- 3. Analyzed Geometry & FCA (accordion)

- Future Corrosion Allowance (FCA) [in] (number)

- Measured Shell Inner Diameter (Di) [in] (number)

- Measured Nozzle Outer Diameter (Do) [in] (number)

- Measured Shell Thickness (t) [in] (number)

- Measured Nozzle Thickness (tn) [in] (number)

- 4. Additional Reinforcement (Pad & Inward) (accordion)

- Pad Outer Diameter (Dp) [in] (number)

- Pad Thickness (te) [in] (number)

- Measured Internal Proj. Thk (ti) [in] (number)

- Internal Proj. Length (h) [in] (number)

- 5. Fillet Weld Leg Sizes (accordion)

- Nozzle Weld Leg (wn) [in] (number)

- Pad Outer Weld Leg (wp) [in] (number)

- Internal Weld Leg (wh) [in] (number)

- RUN Assessment (button)

### Area Calculations

- Required Thicknesses (tr, trn) (textbox)

- Required Area (Jr * Ar) (textbox)

- Available Area Breakdown (textbox)

### Assessment Verdict

- Result (textbox)

- Detailed Assessment Summary (textbox)

## Fatigue Assessment

## Fatigue Assessment / Single Flaw Assessment

- Unit System (radio)

- Select Crack Orientation (dropdown)

- Configuration (accordion)

- Internal Radius (Ri) [in] (number)

- Wall Thickness (t) [in] (number)

- Initial Crack Depth 'a' (Half-depth for Embedded) [in] (number)

- Initial Half-Crack Length (c) [in] (number)

- Smallest Ligament (p) [Embedded Only] [in] (number)

- Total Width (W) [Embedded Only] [in] (number)

- Design Pressure [psi] (number)

- Membrane Stress (σm) [Embedded Only] [psi] (number)

- Bending Stress (σb) [Embedded Only] [psi] (number)

- Welding Residual Stress [psi] (number)

- Materials (accordion)

- Yield Strength [psi] (number)

- Tensile Strength [psi] (number)

- Fracture Toughness [ksi*sqrt(in)] (number)

- Parameters (accordion)

- Paris C [in/cycle / (ksi*sqrt(in))^m] (number)

- Paris m (number)

- dN Step (number)

- Enable Growth Loop (checkbox)

- Generate FFP Diagram (a/t vs. 2c) [Surface Cracks] (checkbox)

- EXECUTE PROFESSIONAL ASSESSMENT (button)

## Fatigue Assessment / Single Flaw Assessment / FAD & Crack Growth

- Diagnostic Component FAD (plot)

## Fatigue Assessment / Single Flaw Assessment / FFP Diagram (a/t vs. 2c)

- Fitness-For-Purpose (FFP) Diagram (a/t vs. 2c) (plot)

- System Terminal (textbox)

- 📄 Export Formal Engineering Report (file)

## Fatigue Assessment / Batch ILI Assessment

- Pipeline & Material Unit System (radio)

- Pipeline & Operating Data (accordion)

- Outside Diameter (OD) [in] (number)

- Corroded Wall Thickness (tc) [in] (number)

- Total Width (W) [Embedded Only] [in] (number)

- Operating Pressure [psi] (number)

- Membrane Stress (σm) [Embedded Only] [psi] (number)

- Bending Stress (σb) [Embedded Only] [psi] (number)

- Welding Residual Stress [psi] (number)

- Material Properties (accordion)

- Yield Strength [psi] (number)

- Tensile Strength [psi] (number)

- Fracture Toughness [ksi*sqrt(in)] (number)

- 📝 ILI Data Format Guide (accordion)

**Required 8 Columns:** `Feature_ID`, `Odometer_ft`, `Orientation_deg`, `Length_in`, `Depth_in`, `Ligament_p_in`, `Surface_Location`, `Crack_Orientation`

## Fatigue Assessment / Batch ILI Assessment / Manual Entry Table

- ➕ Add Flaw Row (button)

- ➖ Remove Last Row (button)

## Fatigue Assessment / Batch ILI Assessment / Paste Excel Data

- Paste Tab-Separated Rows from Excel (8 Columns) (textbox)

- 📋 Load Pasted Data into Table (button)

## Fatigue Assessment / Batch ILI Assessment / File Upload (Excel/CSV)

- Upload ILI Data (file)

- Generate FFP Diagram (a/t vs. 2c) [Surface Cracks] (checkbox)

- EXECUTE BATCH ASSESSMENT (button)

## Fatigue Assessment / Batch ILI Assessment / Structural Visualizer

- Orthographic Structural Views (plot)

## Fatigue Assessment / Batch ILI Assessment / FAD Diagram

- Batch Failure Assessment Diagram (FAD) (plot)

## Fatigue Assessment / Batch ILI Assessment / FFP Diagram (a/t vs. 2c)

- Batch Surface Crack Fitness-For-Purpose Diagram (plot)

- System Status & Part 9 Combination Log (textbox)

- Grouped Assessment Results (dataframe)

- 📄 Download Detailed Engineering Report (.xlsx) (file)

## Fatigue Assessment / Method C – Fatigue Screening

#### Fatigue Assessment (Method C - Screening), <small>Verification via Example Problem 14.2 of PTB-14 (2023)</small>
Leave cycles (N) as `0` for any step that does not apply.

- Material Category (dropdown)

- Elastic Modulus at temperature (Et) (ksi) (number)

## Fatigue Assessment / Method C – Fatigue Screening / Full-range pressure cycles

- Cycles (N_delta_FP) (number)

- Allowable stress (S) (ksi) (number)

- Fatigue strength reduction factor (Kfc) (number)

- Stress concentration factor (Hc) (number)

## Fatigue Assessment / Method C – Fatigue Screening / Pressure fluctuation cycles during normal operation

- Cycles (N_delta_P) (number)

- Max range of pressure fluctuation (delta_PN) (psi) (number)

- Design pressure (P) (psi) (number)

- Allowable stress (S) (ksi) (number)

- Fatigue strength reduction factor (Kfc) (number)

- Stress concentration factor (Hc) (number)

## Fatigue Assessment / Method C – Fatigue Screening / Temperature differences during startup and shutdown

- Cycles (N_delta_TN) (number)

- Max temp diff range (delta_TN) (F) (number)

- Mean elastic modulus (Eym) (ksi) (number)

- Thermal expansion (alpha) (1/F) (number)

- Fatigue strength reduction factor (Kfc) (number)

- Stress concentration factor (Hc) (number)

## Fatigue Assessment / Method C – Fatigue Screening / Temperature differences during normal operation

- Cycles (N_delta_TR) (number)

- Max temp diff range (delta_TR) (psi) (number)

- Mean elastic modulus (Eym) (ksi) (number)

- Thermal expansion (alpha) (1/F) (number)

- Fatigue strength reduction factor (Kfc) (number)

- Stress concentration factor (Hc) (number)

## Fatigue Assessment / Method C – Fatigue Screening / Components having different coefficients of thermal expansion

- Cycles (N_delta_TM) (number)

- Max temp diff range (delta_TM) (F) (number)

- Elastic modulus Mat 1 (Ey1) (ksi) (number)

- Thermal expansion Mat 1 (alpha1) (1/F) (number)

- Elastic modulus Mat 2 (Ey2) (ksi) (number)

- Thermal expansion Mat 2 (alpha2) (1/F) (number)

- Fatigue strength reduction factor (Kfc) (number)

- Stress concentration factor (Hc) (number)

## Fatigue Assessment / Method C – Fatigue Screening / Mechanical loads

- Cycles (N_delta_ML) (number)

- Equivalent stress range (delta_SML) (psi) (number)

- Fatigue strength reduction factor (Kfc) (number)

- Stress concentration factor (Hc) (number)

- Calculate Fatigue Damage (button)

- Fatigue Damage Report (textbox)

## Free Span

#### Free Span Assessment, <small>Verification via DNV Free Span Workshop Exercise (DNVGL-RP-F105 2017)</small>

---

- 1. Pipe, Coating, Functional Loads & Soil (Shared Across Levels) (accordion)

- Outer Steel Diameter Ds [m] (number)

- Steel Wall Thickness t [m] (number)

- Concrete Coating t_con [m] (number)

- Anti-Corrosion t_corr [m] (number)

- Residual Lay Tension H_eff [N] (number)

- Operating Pressure p [bar] (number)

- Temp. Difference dT [°C] (number)

- Seabed Soil Type (dropdown)

- Advanced Material Constants & Densities (accordion)

- Steel Modulus E [N/m²] (number)

- Poisson Ratio nu [-] (number)

- Thermal Exp. alpha [1/°C] (number)

- Concrete Factor kc [-] (number)

- Concrete f_cn [MPa] (number)

- rho_steel [kg/m³] (number)

- rho_concrete [kg/m³] (number)

- rho_coating [kg/m³] (number)

- rho_content [kg/m³] (number)

- rho_water [kg/m³] (number)

## Free Span / Free Span Assessment

- 2. Free Span Scenario & Modal Source (accordion)

- Water Depth h [m] (number)

- Free Span Length L [m] (number)

- Seabed Gap e [m] (number)

- Trench Depth d [m] (number)

- Flow Angle theta [deg] (number)

- Modal Input Source (dropdown)

- FEA f0 IL [Hz] (number)

- FEA A_in [MPa] (number)

- FEA f0 CF [Hz] (number)

- FEA A_cr [MPa] (number)

- 3. Damping, S-N Curve, Safety Class & CD/CM (accordion)

- S-N Curve Preset (dropdown)

- Safety Class (dropdown)

- Span Classification (dropdown)

- m1 (number)

- m2 (number)

- Log(C1) (number)

- Log(C2) (number)

- logN_sw (number)

- Cutoff S0 [MPa] (number)

- SCF [-] (number)

- Structural Damping (number)

- Hydro Damping RM (number)

- Design Life [yrs] (number)

- Psi_R Scale (number)

- Dynamic RP-F105 CD/CM (checkbox)

- Surface Roughness k (dropdown)

- Manual CD (number)

- Manual CM (number)

- 4. Static Free Span & Bar Buckling (accordion)

- Nominal Wall t [mm] (number)

- Corrosion Allow. [mm] (number)

- Marine Growth [mm] (number)

- Yield Fy [MPa] (number)

- Restrained Pipe Section (checkbox)

- Fixity K (20=Fix-Pin) (number)

- Route Radius R [m] (number)

- Design H_max [m] (number)

- Associated T_ass [s] (number)

- 5. Current & Wave Metocean Data (accordion)

- Current Distribution Mode (radio)

- Discrete Current Histogram (dataframe)

- Scale alpha [m/s] (number)

- Shape beta [-] (number)

- Loc. gamma [m/s] (number)

- Bin step dU [m/s] (number)

- Max U [m/s] (number)

- Scale Surface Current to 1.0m above seabed (1/7th power law) (checkbox)

- Uc 1-yr [m/s] (number)

- Uc 10-yr [m/s] (number)

- Uc 100-yr [m/s] (number)

- Turbulence Intensity Ic (number)

- Enable Wave Modelling (Joint P(Hs)*P(Uc)) (checkbox)

- Wave Return Period Data (when Wave Modelling is enabled) (accordion)

- Hs 1-yr [m] (number)

- Hs 10-yr [m] (number)

- Hs 100-yr [m] (number)

- Tp 1-yr [s] (number)

- Tp 10-yr [s] (number)

- Tp 100-yr [s] (number)

- JONSWAP gamma (number)

- Joint Grid N (number)

- Run Assessment (button)

### Assessment Results Viewer

- Assessment Summary & Calculation Sheet (textbox)

- Download Complete Calculation Sheet (.txt) (file)

- Dynamic Stress & Von Mises Check (1 / 10 / 100-yr) (dataframe)

- Palmgren-Miner Fatigue Damage Breakdown (dataframe)

- VIV Response Model & Fatigue Damage Plots (accordion)

- In-Line VIV Response Model (Ay/D vs VR) (plot)

- Annual Fatigue Damage Distribution (plot)

- Current Distribution (plot)

## Free Span / Abaqus Script (.py)

### Level 3 Abaqus Free-Span Modal Model Configuration

- Seabed Modeling Approach (radio)

- Abaqus Job Name (textbox)

- PIPE31 Element Size [m] (number)

- Eigenmodes (number)

- Free-Span Length(s) [m] (textbox)

- Intermediate Shoulder(s) [m] (textbox)

- Outer Shoulder Length [m] (number)

- Benchmark (L = 60*Ds, S_eff = 0) (checkbox)

- Include Submerged Weight (Static Sag) (checkbox)

- Upload Seabed Profile CSV (x_m, z_m) (file)

- Pipe-Soil Friction mu [-] (number)

- Smooth Spline Interpolation (checkbox)

- Seabed Control Points (x_m, z_m) (dataframe)

- Auto-Submit Job & Export ODB CSVs (checkbox)

- Generate Abaqus Script (.py) (button)

### Generated Abaqus/CAE Python Script

- Abaqus/CAE Python Source (.py) (code)

- Download .py Script File (file)

## 🔒 Admin Dashboard

🔒 Secure Area

Please enter your Admin Authorization Key in the Global Key box at the top of the screen and press Enter to unlock your databases.

### 🗄️ License Requests (`license_requests.csv`)

- 🔄 Refresh License Data (button)

- 🗑️ Clear License Data (button)

### 💼 Consultation Requests (`consultation_requests.csv`)

- 🔄 Refresh Consultation Data (button)

- 🗑️ Clear Consultation Data (button)

### 🎓 Course Registrations (`course_registrations.csv`)

- 🔄 Refresh Course Data (button)

- 🗑️ Clear Course Data (button)