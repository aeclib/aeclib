# AGENTS.md — aeclib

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
