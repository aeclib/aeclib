# AGENTS.md — aeclib

## Scope & Architectural Boundaries (Atomic Code Provisions Only)

`aeclib` is a **geometry-agnostic, stateless building code logic layer**. Every public function must map to a specific code provision, table, equation, or eligibility rule — never to an application workflow or an assumed building geometry.

- **In Scope (Code Primitives):**
  - Regulatory table lookups, coefficients, thresholds, and eligibility checks (e.g., `K_z`, `q_z`, `C_p`, `GC_pf`, `a`, `F_a`/`F_v`, `SDC`, `C_s`, `k`, `C_vx`).
  - Code equations that explicitly take a geometric scalar or ratio defined by the standard (e.g., `l_over_b`, `h_over_l`, `mean_roof_height_ft`, `least_horizontal_dim_ft`, `story_weights_kips`, `elevations_ft`).
  - **1:1 Equation Granularity:** Keep coefficient/table lookups (`get_*`) separate from single-element/single-surface code equations (`calc_*`). Do not bundle a table lookup with an opinionated multi-surface or multi-zone dictionary.
  - **Chapter Isolation (Nominal Loads Only):** Load-generation chapters (Wind, Seismic, Live, etc.) return **unfactored nominal loads** (`W`, `E`, `L`). Never add `load_factor` parameters to load-generation equations — LRFD/ASD factoring belongs exclusively in Chapter 2 (`load_combinations`) or the consuming application.
- **Out of Scope (Keep in Consumer Apps / Modelers):**
  - **Assumed building shapes & area/weight takeoffs:** Do not compute floor areas (`L * B`), perimeters (`2*(L + B)`), roof-shape vertical projections (gable/hip triangles), or dead-load weight assemblies by assuming a rectangular box.
  - **Tributary integration & statics:** Do not integrate pressures over half-story wall bands, split loads to grade vs. diaphragms, or convert forces to per-unit-width (`plf`) for a rectangular footprint.
  - **End-to-end application orchestrators:** Do not add mega-wrapper functions that chain 10+ provisions around one consumer app's input schema, UI labels (e.g., `"Roof"` / `"Level 1"`), or product constraints (e.g., `"100 ft visualization scope"`).

### Quick Litmus Test Before Adding a Function
1. **Shape Test:** Does it assume the building is a rectangular box or has uniform story geometry? If yes, keep it in the consumer app.
2. **Code-Input Test:** If a code equation requires a geometric value (like `W`, `L/B`, or `h`), accept that quantity directly rather than deriving it from assumed building dimensions.
3. **Multi-Consumer Test:** Could a Revit plugin, an irregular-plan FEM solver, and a simple web calculator all call this function cleanly without fighting its assumptions?

## Building Code Provision & Table Citation Rules

- **Docstrings (`Applicable to:` block):** Every public function must map to its governing standard **Title, Edition/Version, and Section/Table** using a concise `Applicable to:` list:
  ```python
  def example_rule(arg: MyEnum) -> ComplianceResult:
      """
      Concise description of the provision.

      Applicable to:
      - ASCE 7-22 Table 26.6-1

      Args:
          arg: Parameter description.

      Returns:
          Return value description.
      """
  ```
- **Inline Comments:** Factual inline comments citing a section or table are permitted directly above hardcoded constants, caps, or equations (e.g., `# phi = 0.75 for shear (ACI 318-25 Table 21.2.1)`).
- **No Section Numbers in Runtime Strings:** Do **not** include building code section or table numbers in `logger.info` messages, `ComplianceResult` messages, or exception messages — restrict code citations to docstrings and comments so runtime interfaces remain stable across code editions.
- **Copyright Compliance:** Never copy copyrighted building code text verbatim. Implement the underlying physical and mathematical intent and cite only the provision or table identifier for traceability.
