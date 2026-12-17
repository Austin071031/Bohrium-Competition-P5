# expected_output.md（示例，不是正式案例结果）

本文件是 `examples/minimal/`（两篇虚构短文）上运行 `scripts/run.py` 的产物节选，只用于说明接口与字段形态；正式案例由平台提供，本包不夹带任何正式答案。

真实 `result.json` 还会多出 `year_basis`、`quantitative_anchors`、`conflicts`、`synthesis`、`uncertainty`、`reconciliation`、`quality_metrics`、`reproducibility`、`contract_map` 等键；这里只摘主要产物与闸门结果。

```json
{
  "case_id": "example-minimal",
  "research_question": "How did the example literature change over the two years shown?",
  "corpus_identity": {
    "counting_unit": "work",
    "file_count": 2,
    "fulltext_file_count": 2,
    "work_count": 2,
    "duplicate_file_count": 0,
    "works": [
      {
        "carrier": "S01",
        "members": [
          "S01"
        ],
        "title": "We propose a transformer that applies self-attention over each time step for",
        "kind_seal": "published",
        "version_chain": [
          {
            "source_id": "S01",
            "rel": "materials/paper_2020.txt",
            "kind_seal": "published"
          }
        ]
      },
      {
        "carrier": "S02",
        "members": [
          "S02"
        ],
        "title": "We propose Patching, which turns a series into subseries tokens before the",
        "kind_seal": "preprint",
        "version_chain": [
          {
            "source_id": "S02",
            "rel": "materials/paper_2021.txt",
            "kind_seal": "preprint"
          }
        ]
      }
    ],
    "merged_works": [],
    "ghost_records": [],
    "identity_conflicts": [],
    "unreadable": [],
    "record_count": 0,
    "matched_record_count": 0,
    "rule": "files are not works: same DOI, same arXiv id, or title-token Jaccard >= 0.75 merges into one work; only the carrier is counted"
  },
  "time_trend": {
    "year_basis": "per_source_venue_then_arxiv_then_metadata",
    "year_basis_definition": "each source takes the venue year printed on its own page; a source without a venue line takes its arXiv first-posting year; only then the provenance metadata year. The basis actually used is recorded per source, not assumed global.",
    "basis_mix": {
      "venue_year": 1,
      "arxiv_first_posting_year": 1
    },
    "counts_by_basis": {
      "venue_year": {
        "2020": [
          "S01"
        ]
      },
      "arxiv_first_posting_year": {
        "2021": [
          "S02"
        ]
      }
    },
    "counts": {
      "2020": [
        "S01"
      ],
      "2021": [
        "S02"
      ]
    },
    "years_covered": [
      2020,
      2021
    ],
    "span": {
      "first": 2020,
      "last": 2021,
      "sources_with_a_year": 2,
      "sources_total": 2
    },
    "changes": [
      {
        "year": 2020,
        "count": 1,
        "prev_count": 0,
        "delta": 1,
        "classification": "single_year_fluctuation",
        "sources": [
          "S01"
        ],
        "rule": "a change counts as a turning point only with |delta|>=2 and >=2 sources in the year; otherwise it is a single-year fluctuation"
      },
      {
        "year": 2021,
        "count": 1,
        "prev_count": 1,
        "delta": 0,
        "classification": "flat",
        "sources": [
          "S02"
        ],
        "rule": "a change counts as a turning point only with |delta|>=2 and >=2 sources in the year; otherwise it is a single-year fluctuation"
      }
    ],
    "turning_points": [],
    "fluctuations": [
      {
        "year": 2020,
        "count": 1,
        "prev_count": 0,
        "delta": 1,
        "classification": "single_year_fluctuation",
        "sources": [
          "S01"
        ],
        "rule": "a change counts as a turning point only with |delta|>=2 and >=2 sources in the year; otherwise it is a single-year fluctuation"
      }
    ],
    "basis_sensitivity": [
      {
        "basis": "per_source_venue_then_arxiv_then_metadata",
        "years_covered": [
          2020,
          2021
        ],
        "counts": {
          "2020": 1,
          "2021": 1
        },
        "peak_year": 2020,
        "sources_with_this_basis": 2,
        "note": "per-source basis mix: {'venue_year': 1, 'arxiv_first_posting_year': 1}"
      },
      {
        "basis": "venue_year",
        "years_covered": [
          2020
        ],
        "counts": {
          "2020": 1
        },
        "peak_year": 2020,
        "sources_with_this_basis": 1
      },
      {
        "basis": "arxiv_first_posting_year",
        "years_covered": [
          2021
        ],
        "counts": {
          "2021": 1
        },
        "peak_year": 2021,
        "sources_with_this_basis": 1
      },
      {
        "basis": "per_file_resolved_year",
        "years_covered": [
          2020,
          2021
        ],
        "counts": {
          "2020": 1,
          "2021": 1
        },
        "peak_year": 2020,
        "sources_with_this_basis": 2,
        "note": "what a per-file pipeline would report; merged versions count twice here"
      }
    ],
    "basis_changes_conclusion": true,
    "basis_note": "the peak year differs across year bases, so a trend sentence must name the basis it uses",
    "counting_unit": "work: a preprint and its published version are one work; only the carrier file is counted",
    "counts_by_file": {
      "2020": [
        "S01"
      ],
      "2021": [
        "S02"
      ]
    },
    "unit_changes_conclusion": false,
    "double_count_correction": []
  },
  "theme_evolution": {
    "themes": [
      {
        "theme_id": "T01",
        "theme": "transformer_attention",
        "label": "Transformer / self-attention architecture",
        "years": [
          2020,
          2021
        ],
        "status": "appearing",
        "trajectory": {
          "first_year": 2020,
          "last_year": 2021,
          "years_present": [
            2020,
            2021
          ],
          "n_years": 2
        },
        "per_year": {
          "2020": {
            "sources": [
              "S01"
            ],
            "passage_hits": 1,
            "sub_themes": [
              "self_attention"
            ]
          },
          "2021": {
            "sources": [
              "S02"
            ],
            "passage_hits": 1,
            "sub_themes": []
          }
        },
        "sub_theme_first_year": {
          "self_attention": 2020
        },
        "merge_events": [],
        "first_evidence": {
          "source_id": "S01",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
          "year": 2020,
          "passage_id": "P00000",
          "kind": "prose",
          "specificity_score": 5,
          "selects_by": "each source's own most specific statements of the theme, up to ten per source ordered by year; the paper's contribution sentence is preferred"
        },
        "supporting_evidence": [
          {
            "source_id": "S02",
            "page": 1,
            "line": 2,
            "quote": "Abstract We propose Patching, which turns a series into subseries tokens before the transformer sees it.",
            "year": 2021
          }
        ],
        "note": "year is the source's resolved_year; a theme is only reported for a year when a passage of that year's source contains a lexicon term"
      },
      {
        "theme_id": "T02",
        "theme": "linear_mlp",
        "label": "Linear / MLP non-attention baselines",
        "years": [],
        "status": "not_evidenced_in_material",
        "note": "no passage in the local material contains a term for this theme; this is an evidence-coverage result, not a claim that the theme does not exist in the literature",
        "first_evidence": null
      },
      {
        "theme_id": "T03",
        "theme": "series_decomposition",
        "label": "Series decomposition (trend/seasonal split)",
        "years": [
          2020,
          2021
        ],
        "status": "appearing",
        "trajectory": {
          "first_year": 2020,
          "last_year": 2021,
          "years_present": [
            2020,
            2021
          ],
          "n_years": 2
        },
        "per_year": {
          "2020": {
            "sources": [
              "S01"
            ],
            "passage_hits": 1,
            "sub_themes": [
              "trend_remainder"
            ]
          },
          "2021": {
            "sources": [
              "S02"
            ],
            "passage_hits": 1,
            "sub_themes": [
              "explicit_decomposition"
            ]
          }
        },
        "sub_theme_first_year": {
          "trend_remainder": 2020,
          "explicit_decomposition": 2021
        },
        "merge_events": [],
        "first_evidence": {
          "source_id": "S01",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
          "year": 2020,
          "passage_id": "P00000",
          "kind": "prose",
          "specificity_score": 5,
          "selects_by": "each source's own most specific statements of the theme, up to ten per source ordered by year; the paper's contribution sentence is preferred"
        },
        "supporting_evidence": [
          {
            "source_id": "S02",
            "page": 1,
            "line": 4,
            "quote": "With patch tokens, prior decomposition is applied to the series as a preprocessing step outside the network.",
            "year": 2021
          }
        ],
        "note": "year is the source's resolved_year; a theme is only reported for a year when a passage of that year's source contains a lexicon term"
      },
      {
        "theme_id": "T04",
        "theme": "frequency_domain",
        "label": "Frequency-domain modelling (Fourier / FFT)",
        "years": [],
        "status": "not_evidenced_in_material",
        "note": "no passage in the local material contains a term for this theme; this is an evidence-coverage result, not a claim that the theme does not exist in the literature",
        "first_evidence": null
      },
      {
        "theme_id": "T05",
        "theme": "patching",
        "label": "Subseries / patch tokenisation",
        "years": [
          2021
        ],
        "status": "appearing",
        "trajectory": {
          "first_year": 2021,
          "last_year": 2021,
          "years_present": [
            2021
          ],
          "n_years": 1
        },
        "per_year": {
          "2021": {
            "sources": [
              "S02"
            ],
            "passage_hits": 3,
            "sub_themes": [
              "patching",
              "subseries"
            ]
          }
        },
        "sub_theme_first_year": {
          "patching": 2021,
          "subseries": 2021
        },
        "merge_events": [],
        "first_evidence": {
          "source_id": "S02",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose Patching, which turns a series into subseries tokens before the transformer sees it.",
          "year": 2021,
          "passage_id": "P00002",
          "kind": "prose",
          "specificity_score": 6,
          "selects_by": "each source's own most specific statements of the theme, up to ten per source ordered by year; the paper's contribution sentence is preferred"
        },
        "supporting_evidence": [
          {
            "source_id": "S02",
            "page": 1,
            "line": 4,
            "quote": "With patch tokens, prior decomposition is applied to the series as a preprocessing step outside the network.",
            "year": 2021
          },
          {
            "source_id": "S02",
            "page": 1,
            "line": 6,
            "quote": "The choice of patch length is still an open question and should be studied.",
            "year": 2021
          }
        ],
        "note": "year is the source's resolved_year; a theme is only reported for a year when a passage of that year's source contains a lexicon term"
      },
      {
        "theme_id": "T06",
        "theme": "frequency_smoothing",
        "label": "Frequency smoothing / EMA decomposition",
        "years": [],
        "status": "not_evidenced_in_material",
        "note": "no passage in the local material contains a term for this theme; this is an evidence-coverage result, not a claim that the theme does not exist in the literature",
        "first_evidence": null
      },
      {
        "theme_id": "T07",
        "theme": "hierarchical_interpolation",
        "label": "Multi-rate / hierarchical interpolation",
        "years": [],
        "status": "not_evidenced_in_material",
        "note": "no passage in the local material contains a term for this theme; this is an evidence-coverage result, not a claim that the theme does not exist in the literature",
        "first_evidence": null
      },
      {
        "theme_id": "T08",
        "theme": "long_horizon",
        "label": "Long-horizon / long-sequence forecasting task framing",
        "years": [
          2020
        ],
        "status": "appearing",
        "trajectory": {
          "first_year": 2020,
          "last_year": 2020,
          "years_present": [
            2020
          ],
          "n_years": 1
        },
        "per_year": {
          "2020": {
            "sources": [
              "S01"
            ],
            "passage_hits": 2,
            "sub_themes": [
              "horizon"
            ]
          }
        },
        "sub_theme_first_year": {
          "horizon": 2020
        },
        "merge_events": [],
        "first_evidence": {
          "source_id": "S01",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
          "year": 2020,
          "passage_id": "P00000",
          "kind": "prose",
          "specificity_score": 4,
          "selects_by": "each source's own most specific statements of the theme, up to ten per source ordered by year; the paper's contribution sentence is preferred"
        },
        "supporting_evidence": [
          {
            "source_id": "S01",
            "page": 1,
            "line": 6,
            "quote": "Long-horizon forecasting remains challenging because expressiveness grows without bound, and a deeper investigation of this should be carried out in future work.",
            "year": 2020
          }
        ],
        "note": "year is the source's resolved_year; a theme is only reported for a year when a passage of that year's source contains a lexicon term"
      }
    ],
    "term_drift": [
      {
        "drift_id": "DR1",
        "term": "decomposition",
        "meaning_a": "decomposition as a model-internal block that splits the series inside the network",
        "meaning_b": "decomposition as a pre-processing / prior step applied before the model sees the series",
        "meaning_a_evidence": [
          {
            "source_id": "S01",
            "page": 1,
            "line": 2,
            "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
            "year": 2020,
            "cue_hits": 1
          }
        ],
        "meaning_b_evidence": [
          {
            "source_id": "S02",
            "page": 1,
            "line": 4,
            "quote": "With patch tokens, prior decomposition is applied to the series as a preprocessing step outside the network.",
            "year": 2021,
            "cue_hits": 3
          }
        ],
        "selection_rule": "per meaning, the passages with the most explicit cues first",
        "verdict": "both meanings are present in the material, so the term alone cannot be read as one theme",
        "same_name_different_meaning": true
      },
      {
        "drift_id": "DR2",
        "term": "attention",
        "meaning_a": "attention computed over individual time points",
        "meaning_b": "attention computed over patch / subseries tokens",
        "meaning_a_evidence": [
          {
            "source_id": "S01",
            "page": 1,
            "line": 2,
            "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
            "year": 2020,
            "cue_hits": 1
          }
        ],
        "meaning_b_evidence": [],
        "selection_rule": "per meaning, the passages with the most explicit cues first",
        "verdict": "only one meaning is evidenced in this material",
        "same_name_different_meaning": false
      }
    ],
    "lexicon_version": "1.0.0",
    "lexicon_is_a_claim": false,
    "note": "the lexicon only says which terms to look for; a theme is reported only where a quotable passage contains one"
  },
  "representative_works": {
    "selection_rule": "methodological first (theme first appearing in the corpus in this source) weighted 2x, then theme breadth inside the stage; total citation count is not available in the local material and is not used",
    "stages": [
      {
        "stage": 2020,
        "stage_label": "stage_2020",
        "sources": [
          "S01"
        ],
        "source_count": 1,
        "representatives": [
          {
            "source_id": "S01",
            "themes_introduced": [
              "T01",
              "T03",
              "T08"
            ],
            "themes_present": [
              "long_horizon",
              "series_decomposition",
              "transformer_attention"
            ],
            "rule_score": 9,
            "self_claim": {
              "page": 1,
              "line": 2,
              "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
              "cue": "we propose",
              "novelty_statement": false
            },
            "self_claims": [
              {
                "page": 1,
                "line": 2,
                "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
                "cue": "we propose",
                "novelty_statement": false
              }
            ]
          }
        ],
        "coverage": {
          "represented": [
            "S01"
          ],
          "stage_sources": 1,
          "coverage_ratio": 1.0
        },
        "selection_rule": "methodological first (theme first appearing in the corpus in this source) weighted 2x, then theme breadth inside the stage; total citation count is not available in the local material and is not used",
        "long_tail_note": "a stage representative may be a low-visibility first-mover: it is picked because it introduces a theme, not because it is the most cited"
      },
      {
        "stage": 2021,
        "stage_label": "stage_2021",
        "sources": [
          "S02"
        ],
        "source_count": 1,
        "representatives": [
          {
            "source_id": "S02",
            "themes_introduced": [
              "T05"
            ],
            "themes_present": [
              "patching",
              "series_decomposition",
              "transformer_attention"
            ],
            "rule_score": 5,
            "self_claim": {
              "page": 1,
              "line": 2,
              "quote": "Abstract We propose Patching, which turns a series into subseries tokens before the transformer sees it.",
              "cue": "we propose",
              "novelty_statement": false
            },
            "self_claims": [
              {
                "page": 1,
                "line": 2,
                "quote": "Abstract We propose Patching, which turns a series into subseries tokens before the transformer sees it.",
                "cue": "we propose",
                "novelty_statement": false
              }
            ]
          }
        ],
        "coverage": {
          "represented": [
            "S02"
          ],
          "stage_sources": 1,
          "coverage_ratio": 1.0
        },
        "selection_rule": "methodological first (theme first appearing in the corpus in this source) weighted 2x, then theme breadth inside the stage; total citation count is not available in the local material and is not used",
        "long_tail_note": "a stage representative may be a low-visibility first-mover: it is picked because it introduces a theme, not because it is the most cited"
      }
    ],
    "theme_first_year": {
      "T01": {
        "year": 2020,
        "source_id": "S01",
        "theme": "transformer_attention"
      },
      "T03": {
        "year": 2020,
        "source_id": "S01",
        "theme": "series_decomposition"
      },
      "T05": {
        "year": 2021,
        "source_id": "S02",
        "theme": "patching"
      },
      "T08": {
        "year": 2020,
        "source_id": "S01",
        "theme": "long_horizon"
      }
    },
    "sources_covered": [
      "S01",
      "S02"
    ],
    "sources_total_with_year": 2,
    "coverage_ratio": 1.0
  },
  "research_gaps": {
    "quoted_gaps": [
      {
        "kind": "source_stated_unresolved",
        "source_id": "S01",
        "page": 1,
        "line": 6,
        "quote": "Long-horizon forecasting remains challenging because expressiveness grows without bound, and a deeper investigation of this should be carried out in future work.",
        "cue": "remains challenging",
        "year": 2020,
        "retrieval_range": {
          "sources_searched": [
            "S01",
            "S02"
          ],
          "years_covered": [
            2020,
            2021
          ],
          "source_count": 2
        },
        "exclusion": [
          "sources without a reported long-horizon forecasting result",
          "sources that could not be read (0)"
        ],
        "basis": "the source itself states the question is unresolved"
      },
      {
        "kind": "source_stated_unresolved",
        "source_id": "S02",
        "page": 1,
        "line": 6,
        "quote": "The choice of patch length is still an open question and should be studied.",
        "cue": "an open question",
        "year": 2021,
        "retrieval_range": {
          "sources_searched": [
            "S01",
            "S02"
          ],
          "years_covered": [
            2020,
            2021
          ],
          "source_count": 2
        },
        "exclusion": [
          "sources without a reported long-horizon forecasting result",
          "sources that could not be read (0)"
        ],
        "basis": "the source itself states the question is unresolved"
      }
    ],
    "repeatedly_raised": [],
    "coverage_gaps": [],
    "gap_rule": "a research gap requires (a) a verbatim statement of the open question, (b) the retrieval range searched, (c) the exclusion conditions; absence of a finding is never reported as a gap",
    "counts": {
      "quoted": 2,
      "repeated_across_sources": 0,
      "coverage_only": 0
    }
  },
  "gate_report": {
    "submitted": 7,
    "accepted": 7,
    "rejected": 0,
    "quote_veracity_all": 1.0,
    "locator_veracity_all": 1.0,
    "quote_veracity_accepted": 1.0,
    "locator_veracity_accepted": 1.0,
    "locator_repairs": 0,
    "reject_reasons": {},
    "fail_closed": true
  },
  "run_status": {
    "status": "success",
    "limits": [],
    "status_breakdown": {
      "material_missing": [],
      "undetermined": [],
      "run_failure": []
    },
    "outcome_note": "partial means the named limits hold; what it still supports is stated in uncertainty.scope_statement",
    "partial_supports": "trend, theme, representative and gap statements that carry accepted evidence ids remain valid for the sources named in them"
  }
}
```
