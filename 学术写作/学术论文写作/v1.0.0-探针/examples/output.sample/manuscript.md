# Manuscript (example-manuscript-01)

<!-- task_type=generate; audience=peer researchers in lithium-ion cathode studies; genre=short methods-and-results manuscript; format=markdown -->

Source wording is copied from the given materials. Missing required sections are marked and not invented.

## Abstract

[MISSING] No source paragraph for this required section was found in the materials. Human confirmation needed.

## Introduction

[MISSING] No source paragraph for this required section was found in the materials. Human confirmation needed.

## Methods

<!-- source: experiment_notes.md:3 -->
The NCM811 cathode electrodes were prepared by mixing active material, carbon black, and PVDF in a 8:1:1 mass ratio and coating onto aluminum foil. The electrolyte was 1.0 M LiPF6 in EC/DMC (1:1 by volume). Cells were assembled in an argon-filled glovebox and cycled at 25 °C. Formation consisted of 5 cycles at 0.1 C, following the protocol described by Smith (2020).

## Results

<!-- source: experiment_notes.md:6 -->
Table 1 lists discharge capacities measured on the same batch of cells. After 5 formation cycles the mean discharge capacity was 192 mAh g-1 at 0.1 C (n = 3). After 100 cycles the mean discharge capacity was 168 mAh g-1 at 0.1 C (n = 3). Capacity retention from cycle 5 to cycle 100 was 87.5%.

<!-- source: results.csv:1 -->
CSV header: cycle,capacity_mAh_g,std,n,C_rate

<!-- source: results.csv:2 -->
cycle=1; capacity_mAh_g=205; std=4; n=3; C_rate=0.1

<!-- source: results.csv:3 -->
cycle=5; capacity_mAh_g=192; std=3; n=3; C_rate=0.1

<!-- source: results.csv:4 -->
cycle=50; capacity_mAh_g=176; std=5; n=3; C_rate=0.1

<!-- source: results.csv:5 -->
cycle=100; capacity_mAh_g=168; std=6; n=3; C_rate=0.1

## Discussion

[MISSING] No source paragraph for this required section was found in the materials. Human confirmation needed.

## Conclusion

[MISSING] No source paragraph for this required section was found in the materials. Human confirmation needed.

## References

<!-- source: references.bib:1 -->
@article{Smith2020,
  author = {Smith, Jane and Ortiz, M.},
  title = {A fixture protocol for NCM811 half cells},
  journal = {Journal of Fixture Studies},
  year = {2020},
  volume = {12},
  pages = {45-52},
  doi = {10.0000/fixture.2020.001}
}

<!-- source: references.bib:11 -->
@article{Lee2021,
  author = {Lee, A. and Chen, B.},
  title = {Capacity fade in layered oxide cathodes},
  journal = {Example Energy Letters},
  year = {2021},
  volume = {3},
  pages = {10-18},
  doi = {10.0000/fixture.2021.010}
}

## Data Availability

<!-- source: experiment_notes.md:9 -->
Raw cycling files for this fixture batch are stored with the laboratory notebook entry LN-2026-1102. No additional external dataset DOI is provided in these materials.
