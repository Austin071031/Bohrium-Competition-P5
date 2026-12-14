# 示例输出（示意，不是正式案例结果）

本文件是一份**示意输出**，用于说明接口与完整使用流程。它由 `examples/minimal` 里两篇**虚构**短文跑出，不对应任何真实文献，也不能当作平台的正式案例结果。

复现：

```bash
python3 "$SKILL/scripts/run.py" --input examples/minimal --work /tmp/w --output /tmp/o
```

真实 `result.json` 会多出 `year_basis`、`conflicts`、`uncertainty`、`reproducibility`、`contract_map` 等键；这里只摘四类产物与闸门结果。

```json
{
  "case_id": "example-minimal",
  "time_trend": {
    "year_basis": "per_source_venue_then_arxiv_then_metadata",
    "year_basis_definition": "each source takes the venue year printed on its own page; a source without a venue line takes its arXiv first-posting year; only then the provenance metadata year. The basis actually used is recorded per source, not assumed global.",
    "basis_mix": {
      "venue_year": 1,
      "arxiv_first_posting_year": 1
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
      }
    ],
    "basis_changes_conclusion": true,
    "basis_note": "the peak year differs across year bases, so a trend sentence must name the basis it uses"
  },
  "theme_evolution": {
    "themes": [
      {
        "theme": "transformer_attention",
        "years": [
          2020,
          2021
        ],
        "status": "appearing",
        "sub_theme_first_year": {
          "self_attention": 2020
        },
        "first_evidence": {
          "source_id": "S01",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
          "year": 2020,
          "passage_id": "P00000"
        }
      },
      {
        "theme": "linear_mlp",
        "years": [],
        "status": "not_evidenced_in_material",
        "sub_theme_first_year": null,
        "first_evidence": null
      },
      {
        "theme": "series_decomposition",
        "years": [
          2020,
          2021
        ],
        "status": "appearing",
        "sub_theme_first_year": {
          "trend_remainder": 2020,
          "explicit_decomposition": 2021
        },
        "first_evidence": {
          "source_id": "S01",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
          "year": 2020,
          "passage_id": "P00000"
        }
      },
      {
        "theme": "frequency_domain",
        "years": [],
        "status": "not_evidenced_in_material",
        "sub_theme_first_year": null,
        "first_evidence": null
      },
      {
        "theme": "patching",
        "years": [
          2021
        ],
        "status": "appearing",
        "sub_theme_first_year": {
          "patching": 2021,
          "subseries": 2021
        },
        "first_evidence": {
          "source_id": "S02",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose Patching, which turns a series into subseries tokens before the transformer sees it.",
          "year": 2021,
          "passage_id": "P00002"
        }
      },
      {
        "theme": "frequency_smoothing",
        "years": [],
        "status": "not_evidenced_in_material",
        "sub_theme_first_year": null,
        "first_evidence": null
      },
      {
        "theme": "hierarchical_interpolation",
        "years": [],
        "status": "not_evidenced_in_material",
        "sub_theme_first_year": null,
        "first_evidence": null
      },
      {
        "theme": "long_horizon",
        "years": [
          2020
        ],
        "status": "appearing",
        "sub_theme_first_year": {
          "horizon": 2020
        },
        "first_evidence": {
          "source_id": "S01",
          "page": 1,
          "line": 2,
          "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
          "year": 2020,
          "passage_id": "P00000"
        }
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
            "rule_score": 9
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
            "rule_score": 5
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
  "quality_metrics": {
    "evidence_accepted": 7,
    "evidence_rejected": 0,
    "quote_veracity_accepted": 1.0,
    "year_coverage_ratio": 1.0,
    "year_basis_declared": true,
    "turning_point_criteria_declared": true,
    "theme_coverage_ratio": 0.5,
    "representative_stage_coverage": 1.0,
    "gap_with_retrieval_range": 2,
    "gap_with_exclusion": 2,
    "drift_cases": 1,
    "sources_readable": 2,
    "sources_total": 2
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
  },
  "evidence_matrix": [
    {
      "evidence_id": "A0001",
      "source_id": "S01",
      "locator": {
        "page": 1,
        "line": 1
      },
      "quote": "Published as a conference paper at ICLR 2020",
      "claim": "the resolved year of this source is 2020 (venue_year)",
      "kind": "year_basis",
      "stance": "quantitative",
      "sub_question_id": "SQ_TIME",
      "comparison_fields": {
        "year": 2020,
        "year_basis": "venue_year"
      },
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S01 at page 1 line 1 and accepted by the fail-closed gate"
    },
    {
      "evidence_id": "A0002",
      "source_id": "S02",
      "locator": {
        "page": 1,
        "line": 1
      },
      "quote": "arXiv:2106.13008v5 [cs.LG] 7 Jan 2022",
      "claim": "the resolved year of this source is 2021 (arxiv_first_posting_year)",
      "kind": "year_basis",
      "stance": "quantitative",
      "sub_question_id": "SQ_TIME",
      "comparison_fields": {
        "year": 2021,
        "year_basis": "arxiv_first_posting_year"
      },
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S02 at page 1 line 1 and accepted by the fail-closed gate"
    },
    {
      "evidence_id": "A0003",
      "source_id": "S01",
      "locator": {
        "page": 1,
        "line": 2
      },
      "quote": "Abstract We propose a transformer that applies self-attention over each time step for long-term forecasting, and our decomposition block splits trend and seasonal parts inside the network.",
      "claim": "theme 'transformer_attention' is first evidenced here (2020)",
      "kind": "theme_first",
      "stance": "quantitative",
      "sub_question_id": "SQ_THEME",
      "comparison_fields": {
        "theme": "transformer_attention",
        "year": 2020
      },
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S01 at page 1 line 2 and accepted by the fail-closed gate"
    },
    {
      "evidence_id": "A0004",
      "source_id": "S02",
      "locator": {
        "page": 1,
        "line": 2
      },
      "quote": "Abstract We propose Patching, which turns a series into subseries tokens before the transformer sees it.",
      "claim": "theme 'patching' is first evidenced here (2021)",
      "kind": "theme_first",
      "stance": "quantitative",
      "sub_question_id": "SQ_THEME",
      "comparison_fields": {
        "theme": "patching",
        "year": 2021
      },
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S02 at page 1 line 2 and accepted by the fail-closed gate"
    },
    {
      "evidence_id": "A0005",
      "source_id": "S02",
      "locator": {
        "page": 1,
        "line": 4
      },
      "quote": "With patch tokens, prior decomposition is applied to the series as a preprocessing step outside the network.",
      "claim": "term 'decomposition' used with meaning_b",
      "kind": "term_drift",
      "stance": "quantitative",
      "sub_question_id": "SQ_THEME",
      "comparison_fields": null,
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S02 at page 1 line 4 and accepted by the fail-closed gate"
    },
    {
      "evidence_id": "A0006",
      "source_id": "S01",
      "locator": {
        "page": 1,
        "line": 6
      },
      "quote": "Long-horizon forecasting remains challenging because expressiveness grows without bound, and a deeper investigation of this should be carried out in future work.",
      "claim": "the source states this question is unresolved",
      "kind": "unresolved_question",
      "stance": "quantitative",
      "sub_question_id": "SQ_GAP",
      "comparison_fields": null,
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S01 at page 1 line 6 and accepted by the fail-closed gate"
    },
    {
      "evidence_id": "A0007",
      "source_id": "S02",
      "locator": {
        "page": 1,
        "line": 6
      },
      "quote": "The choice of patch length is still an open question and should be studied.",
      "claim": "the source states this question is unresolved",
      "kind": "unresolved_question",
      "stance": "quantitative",
      "sub_question_id": "SQ_GAP",
      "comparison_fields": null,
      "quote_veracity": true,
      "locator_veracity": true,
      "inclusion_reason": "verbatim quote cut from S02 at page 1 line 6 and accepted by the fail-closed gate"
    }
  ],
  "synthesis": [
    {
      "kind": "overall_verdict",
      "statement": "总体判断：按 per_source_venue_then_arxiv_then_metadata 口径，本批 2 个有年份的来源覆盖 2020–2021；产出变化中 0 处达到转折点判据、1 处只是单年波动；峰值年份为 2020。趋势方向依赖年份口径。",
      "evidence_ids": [
        "A0001",
        "A0002"
      ],
      "answer_fields": {
        "year_basis": "per_source_venue_then_arxiv_then_metadata",
        "years": [
          2020,
          2021
        ],
        "turning_points": 0,
        "fluctuations": 1,
        "basis_changes_conclusion": true
      }
    },
    {
      "kind": "theme_conclusion",
      "statement": "主题演化：4/8 个词表主题在本批材料中有可引用证据，4 个无证据；其中衰退 0 个、持续 0 个、增长 0 个。",
      "evidence_ids": [
        "A0003",
        "A0004"
      ],
      "answer_fields": {
        "themes_evidenced": [
          "transformer_attention",
          "series_decomposition",
          "patching",
          "long_horizon"
        ],
        "themes_without_evidence": [
          "linear_mlp",
          "frequency_domain",
          "frequency_smoothing",
          "hierarchical_interpolation"
        ],
        "drift_cases": 2
      }
    },
    {
      "kind": "representative_works_conclusion",
      "statement": "代表性工作：按 2 个阶段给出代表文献，选取规则为方法首创加权（非总被引）；阶段覆盖 2/2。",
      "evidence_ids": [
        "A0001",
        "A0002",
        "A0003",
        "A0004"
      ],
      "answer_fields": {
        "stages": [
          2020,
          2021
        ],
        "representatives": {
          "2020": [
            "S01"
          ],
          "2021": [
            "S02"
          ]
        },
        "coverage_ratio": 1.0
      }
    },
    {
      "kind": "gaps_conclusion",
      "statement": "研究空白：2 条空白带原文未决陈述与检索范围，其中 0 条被跨来源重复提出；0 条只是检索覆盖缺口。",
      "evidence_ids": [
        "A0006",
        "A0007"
      ],
      "answer_fields": {
        "quoted": 2,
        "repeated_across_sources": 0,
        "coverage_only": 0
      }
    }
  ]
}
```

要点：

- 年份口径是逐来源解析（见刊行 → arXiv 首发 → 元数据），两篇分别落在 2020 与 2021，来源与依据都写在 `year_basis` 里。
- `patching` 只在 2021 出现 → `appearing`；`long_horizon` 只在 2020 出现 → 无后续证据。
- 两个阶段的代表作各一个，规则是主题方法首创加权，不是被引排序。
- 两条空白都带原文未决陈述、检索范围与排除条件；`Table` 之类的表注不会进来。
- 闸门接受 7 条、拒绝 0 条，引文与定位真实性均为 1.0。
