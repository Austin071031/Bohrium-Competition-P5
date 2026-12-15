# Units, metrics and figure settings

## Mass to grams

`g = value`; `mg = value x 1e-3`; `ug` (also `µg`, `μg`) `= value x 1e-6`;
`kg = value x 1000`. The raw value, raw unit, resolved grams and source key are
stored in `result.json` (`active_mass`) and `data_audit.json`.

The active mass is the active material mass used for specific capacity. It is
not the electrode coating mass, foil mass or areal loading unless the supplied
configuration explicitly calls it the active mass.

## Absolute and specific capacity

```
Q_specific (mAh/g) = Q_absolute (mAh) / m_active (g)
Q_absolute (mAh)   = Q_specific (mAh/g) x m_active (g)
```

Conversion factors for an absolute capacity column are `mAh: 1`, `Ah: 1000`,
`uAh: 0.001`. A column whose unit is per gram (`mAh/g`, `mAh g-1`, `Ah/kg`)
is already specific and **must not** be divided by mass again.

The output basis follows `capacity_basis` when declared. When it is absent,
specific capacity is used if a positive active mass exists or the source column
is already specific; otherwise the figure uses absolute capacity and says so.

## Per-cycle aggregation

Within one cycle, all charge groups are summed to the cycle charge capacity and
all discharge groups to the cycle discharge capacity. A missing branch remains
`null`; its absence is not zero. A summary row carrying both branch columns is
split into its two branch values before the same logic runs.

## Coulombic efficiency

The configured definition is a numerator/denominator pair. The default is
`discharge/charge`:

```
CE (%) = 100 x Q_discharge / Q_charge
```

`charge/discharge` and `Qdis/Qchg`, `Qchg/Qdis`, `discharge over charge`,
`放电/充电`, `充电/放电` are parsed by order. The denominator must exist and be
positive; otherwise CE is `null`. Efficiencies above 100% are preserved rather
than clipped, because they can reflect a real pairing or measurement issue.

## Capacity retention

The reference branch and cycle come from the configuration:

| config | reference |
| --- | --- |
| number, `cycle 5`, `第5圈` | that cycle |
| `first`, `first_cycle`, `initial`, `首次`, `首圈` | first cycle with a measured value for the retention branch |
| `max`, `maximum`, `最高` | cycle with the largest measured capacity for that branch |
| `last`, `final` | last cycle with a measured value |
| absent | cycle 1, or the first measured cycle if cycle 1 has no value |

```
retention (%) = 100 x Q_branch(cycle) / Q_branch(reference cycle)
```

The reference uses the same quantity (specific when available, else absolute)
and its branch. A reference cycle that is absent, incomplete or not positive
leaves all retention values `null`; no substitute reference is invented.

## Configuration aliases

| Concept | Accepted keys (including common alternatives) |
| --- | --- |
| capacity branch | `capacity_type`, `performance_branch`, `capacity_used`, `容量类型` |
| capacity basis | `capacity_basis`, `capacity_output`, `output_capacity_basis` |
| counter | `capacity_mode`, `capacity_recording`, `counter_mode`, `counter_semantics` |
| CE | `ce_definition`, `coulombic_efficiency_definition`, `efficiency_definition` |
| retention | `retention_basis`, `retention_base`, `reference_cycle`, `retention_reference_cycle`, `baseline_cycle`, `retention` |
| active mass | `active_mass`, `active_material_mass`, `mass`, `active_mass_mg/g/ug`, `mass_unit` |
| targets | `target_cycles`, `target_cycle`, `profile_cycles`, `selected_cycles`, `voltage_cycles`, `cycles_to_plot` |
| width | `figure_width`, `figure_width_px/mm/cm/in`, `width_mm`, `width_px`, `target_figure_width` |

A cycle list may be `[1, 5, 12]` or `"1-5, 10"`. A single integer
`target_cycles` is read as the target cycle; a list is read as the requested
profile cycles. Representative profile cycles (first, second, middle, last) are
chosen only when no list is supplied. If a requested cycle is absent it is
reported, not fabricated.

## Figure width

The SVG `width` attribute preserves the declared value and unit (`640`,
`170mm`, `8.5in`). The internal `viewBox` is in CSS pixels at 96 dpi. A bare
number is interpreted as inches below 20, millimetres below 300 and pixels
above; the interpretation is recorded. Height is derived from the width unless
`figure_height` is supplied. No clipping or raster preview is required for the
deliverable.
