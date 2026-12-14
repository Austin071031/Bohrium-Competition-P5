# Manuscript (example-manuscript-01)

<!-- task_type=generate; audience=peer researchers in lithium-ion cathode studies; genre=short methods-and-results manuscript; format=markdown; citation_style=author-year -->

Source wording is copied from the given materials. Derived sections reuse material
sentences verbatim and tag each one with its source. Missing sections are marked,
never invented. Figure and table numbers are stable so the draft stays editable.

## Abstract

<!-- derived: extractive; sources: experiment_notes.md:3 experiment_notes.md:6 -->
Formation consisted of 5 cycles at 0.1 C, following the protocol described by Smith (2020). The NCM811 cathode electrodes were prepared by mixing active material, carbon black, and PVDF in a 8:1:1 mass ratio and coating onto aluminum foil. After 5 formation cycles the mean discharge capacity was 192 mAh g-1 at 0.1 C (n = 3). After 100 cycles the mean discharge capacity was 168 mAh g-1 at 0.1 C (n = 3). Capacity retention from cycle 5 to cycle 100 was 87.5%.

## Introduction

<!-- derived: extractive; sources: experiment_notes.md:3 -->
Formation consisted of 5 cycles at 0.1 C, following the protocol described by Smith (2020).

## Methods

<!-- source: experiment_notes.md:3 -->

The NCM811 cathode electrodes were prepared by mixing active material, carbon black, and PVDF in a 8:1:1 mass ratio and coating onto aluminum foil. The electrolyte was 1.0 M LiPF6 in EC/DMC (1:1 by volume). Cells were assembled in an argon-filled glovebox and cycled at 25 °C. Formation consisted of 5 cycles at 0.1 C, following the protocol described by Smith (2020).

## Results

<!-- source: experiment_notes.md:6 -->

Table 1 lists discharge capacities measured on the same batch of cells. After 5 formation cycles the mean discharge capacity was 192 mAh g-1 at 0.1 C (n = 3). After 100 cycles the mean discharge capacity was 168 mAh g-1 at 0.1 C (n = 3). Capacity retention from cycle 5 to cycle 100 was 87.5%.

## Discussion

<!-- derived: extractive; sources: experiment_notes.md:6 -->
Capacity retention from cycle 5 to cycle 100 was 87.5%. Table 1 lists discharge capacities measured on the same batch of cells.

## Conclusion

<!-- derived: extractive; sources: experiment_notes.md:6 -->
Table 1 lists discharge capacities measured on the same batch of cells. After 5 formation cycles the mean discharge capacity was 192 mAh g-1 at 0.1 C (n = 3).

## References

- Lee, A.; Chen, B. (2021). Capacity fade in layered oxide cathodes. Example Energy Letters, 3, 10-18, doi:10.0000/fixture.2021.010 [not cited in body]
- Smith, Jane; Ortiz, M. (2020). A fixture protocol for NCM811 half cells. Journal of Fixture Studies, 12, 45-52, doi:10.0000/fixture.2020.001 [cited]

## Data Availability

<!-- source: experiment_notes.md:9 -->

Raw cycling files for this fixture batch are stored with the laboratory notebook entry LN-2026-1102. No additional external dataset DOI is provided in these materials.

## Figures and Tables

**Table 1.** results.csv — 4 rows, columns: cycle, capacity_mAh_g, std, n, C_rate  <!-- source: results.csv:1 -->

## Claim–Citation Binding

Every in-text citation below is resolved to a bibliography entry with its DOI,
so a reader can check that the cited work actually supports the claim.

- `K1` Smith (2020) → **Smith 2020** (Journal of Fixture Studies, doi:10.0000/fixture.2020.001)  <!-- experiment_notes.md:3 -->
