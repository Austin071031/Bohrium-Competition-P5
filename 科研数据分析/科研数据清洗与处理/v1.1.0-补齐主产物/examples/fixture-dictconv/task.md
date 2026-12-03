# EXAMPLE task: dictionary-driven unit conversion

EXAMPLE fixture, not an official case. The dictionary declares cadmium's canonical
unit as `μg/L` and provides the conversion `μg/mL -> μg/L = 1000`. Row D1 is
transcribed as `0.004 μg/mL`; it must become `4 μg/L`. The parent version uses a
hardcoded conversion table that lacks `μg/mL`, so it leaves the value unconverted.
