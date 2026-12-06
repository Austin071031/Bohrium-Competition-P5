#!/usr/bin/env python3
"""Scale-driven study-quality grading over extracted documents.

Every grade is emitted by a replayable rule: evidence priority
methods/results > body > abstract, decisive grades never from the abstract,
explicit "not implemented" sentences grade 明确存在 while "not described"
sentences grade 证据不足, and silence is never upgraded to a reassuring grade.
The overall level is computed from the applicable bias_risk rows only.

No network, no model calls. The deterministic output of this module is the
fallback result; agent-supplied rows are merged later by run.py --finalize.
"""

from __future__ import annotations

import re
from typing import Any

from extract import Document, DocLine

VERSION = "1.2.0"

GRADE_ENUM = {
    "study_design": ["支持", "部分支持", "不支持", "不可评价"],
    "evidence_sufficiency": ["充分", "不足", "不可评价"],
    "bias_risk": ["明确存在", "可能存在", "未见迹象", "证据不足", "不可评价"],
    "reporting_completeness": ["已报告", "部分报告", "未报告", "不可评价"],
}

SCALE: dict[str, Any] = {
    "name": "local-study-quality-v1",
    "version": VERSION,
    "families": {
        "study_design": "研究设计是否被命名、与问题相称、特征齐备",
        "evidence_sufficiency": "样本量、精度与多重性是否支撑结论",
        "bias_risk": "选择、实施、测量、失访、报告五类偏倚的具体表现",
        "reporting_completeness": "结局、危害、局限、资助与数据可得性是否报告",
    },
    "grade_enum": GRADE_ENUM,
    "evidence_priority": ["methods", "results", "body", "abstract"],
    "overall_threshold": {
        "高风险": "任一适用 bias_risk 行为『明确存在』",
        "中等风险": "无『明确存在』且任一适用 bias_risk 行为『可能存在』",
        "证据不足": "以上都不是且任一适用 bias_risk 行为『证据不足』",
        "低风险": "适用 bias_risk 行 ≥3 且全部为『未见迹象』",
        "不可评价": "没有可判定的 bias_risk 行（如无文本层）",
    },
    "abstain_when": "该章节无任何文本，或研究类型 unclear；条目适用但无支持句也不是缺失句时写 证据不足，不写 不可评价",
    "boundary": {
        "versus_generic_summary": "泛化摘要复述结论；本量表每行是 维度—判断—证据—等级，等级可由 rule_id 与 threshold 重放",
        "versus_reporting_checklist": "报告清单只查有无；本量表把『原文自述未报告』与『找不到句子』分开，前者有引文后者进复核队列",
        "versus_editor_screen": "编辑初筛给整体印象；本量表的总等级由 bias_risk 适用行按 overall_threshold 机械汇总，可重算",
        "not_a_substitute_for": ["同行评审", "完整 CONSORT/PRISMA 清单", "RoB 2 或 ROBINS-I 评估", "临床或政策决策"],
    },
}

TIER1 = ("methods", "results")
BODY = ("body", "introduction", "discussion", "conclusion")
ABS = ("abstract", "title")
TIERS = (TIER1, BODY, ABS)

ABSENCE_RX = (
    r"not reported|not described|not stated|not itemized|not mentioned|"
    r"not specified|was not collected|were not collected|"
    r"未报告|未描述|未说明|未提及|未交代|没有报告"
)

# ---------------------------------------------------------------------------
# Type detection (methods/results naming sentences only; abstract as fallback)
# ---------------------------------------------------------------------------

TYPE_PATTERNS: list[tuple[str, str]] = [
    ("meta_analysis", r"meta-analysis|meta analysis|荟萃分析|元分析"),
    ("systematic_review", r"systematic review|系统综述|系统评价"),
    ("rct_crossover", r"crossover|cross-over|交叉(设计|试验|研究)"),
    ("cluster_rct", r"cluster[- ]random|整群随机"),
    ("rct_parallel", r"randomi[sz]ed|randomly (assigned|allocated)|随机对照|随机(分组|分配)|\bRCT\b"),
    ("quasi_experimental", r"quasi-experimental|non-randomi[sz]ed|before-and-after|准实验|非随机"),
    ("diagnostic", r"diagnostic accuracy|sensitivity and specificity|reference standard|诊断准确|金标准"),
    ("cohort", r"\bcohort\b|prospective study|队列研究|前瞻性"),
    ("case_control", r"case-control|case control|病例对照"),
    ("cross_sectional", r"cross[- ]sectional (study|survey|design|analysis)|横断面(研究|调查)|现况调查"),
    ("case_report", r"case report|case presentation|病例报告|病例展示"),
    ("animal_preclinical", r"\bmice\b|\bmouse\b|\brats?\b|murine|animal model|动物模型|小鼠|大鼠"),
    ("in_vitro", r"in vitro|cell line|cell culture|细胞系|细胞培养"),
    ("qualitative", r"qualitative|semi-structured interview|thematic analysis|定性研究|访谈"),
]

# item_id -> (family, spec). spec kinds: risk / partial / protect / absence
BIAS_SPECS: dict[str, dict[str, str]] = {
    "selection_bias": {
        "risk": r"assigned by (the |an )?(treating )?(investigator|physician)|convenience sample|alternat(ing|ion)|非随机分配|由研究者分配|便利抽样",
        "protect": r"randomi[sz]ed|random[- ]number|computer[- ]generated|随机数字表|计算机(产生|生成)|随机序列",
        "absence": r"(selection|sequence|allocation).{0,40}not described|随机序列未|未描述(随机|分配)序列",
    },
    "performance_bias": {
        "risk": r"open[- ]label|unblinded|unmasked|no blinding|not blinded|非盲|开放标签|未设盲|未实施盲法",
        "partial": r"single[- ]blind|单盲",
        "protect": r"double[- ]blind|triple[- ]blind|participants were blinded|双盲|三盲",
        "absence": r"blinding .{0,40}not (described|reported)|盲法未|未描述盲法",
    },
    "detection_bias": {
        "risk": r"unblinded (outcome|assessor)|assessors? (were|was) not blinded|open-label outcome|评估者未设盲",
        "partial": r"self[- ]reported outcome|主观结局",
        "protect": r"(outcome )?assessors? (were|was) blinded|blinded (outcome )?assess|independent adjudicat|盲法(结局)?评估|独立评判",
        "absence": r"(outcome )?assess\w+ .{0,40}not (described|reported)|结局评估未",
    },
    "attrition_bias": {
        "risk": r"per[- ]protocol analysis only|high attrition|大量失访",
        "partial": r"lost to follow[- ]?up|\d+ (withdrew|dropped out)|失访",
        "protect": r"intention[- ]to[- ]treat|all \d+ participants (were )?(included|completed)|no loss to follow|意向性治疗|无失访",
        "absence": r"attrition .{0,30}not reported|(失访|脱落)未报告",
    },
    "reporting_bias": {
        "risk": r"(outcomes?|harms?|adverse events?) (were|was) not collected|not pre-?specified|未收集(结局|不良事件)|结局未预先",
        "partial": r"protocol (is )?available on request|方案可索取",
        "protect": r"(trial )?regist(ration|ered)|NCT\d+|ISRCTN\d+|all pre-?specified outcomes (were|are) reported|试验注册|注册号",
        "absence": r"protocol .{0,30}not (reported|available)|方案未(报告|注册)",
    },
    # --- type checkpoints graded as bias ---
    "randomization_sequence": {
        "risk": r"assigned by (the |an )?(treating )?(investigator|physician)|alternat(ing|ion)|由研究者分配",
        "protect": r"random[- ]number|computer[- ]generated|randomi[sz]ation (was )?(performed|done) (by|with|using)|随机数字表|计算机(产生|生成)随机",
        "absence": r"(randomization|allocation) sequence .{0,30}not (described|reported)|随机序列未|未描述(随机|分配)序列",
    },
    "allocation_concealment": {
        "risk": r"unconcealed|open allocation|未隐藏分配",
        "protect": r"sealed (opaque )?envelopes?|central (allocation|randomi[sz]ation)|不透明信封|分配隐藏|中心随机",
        "absence": r"(allocation )?concealment .{0,30}not|allocation .{0,30}not described|分配隐藏未|未描述分配隐藏",
    },
    "blinding_participants": {
        "risk": r"open[- ]label|participants (were|were not) not blinded|unblinded participants|开放标签|受试者未盲",
        "partial": r"single[- ]blind|单盲",
        "protect": r"double[- ]blind|participants (were|are) blinded|双盲",
        "absence": r"blinding of participants .{0,30}not|受试者盲法未",
    },
    "blinding_outcome_assessor": {
        "risk": r"assessors? (were|was) not blinded|unblinded assess|open-label outcome|评估者未设盲",
        "partial": r"self[- ]reported|主观评分",
        "protect": r"(outcome )?assessors? (were|was) blinded|blinded (outcome )?assess|independent adjudicat|盲法评估|独立评判",
        "absence": r"(outcome )?assess\w+ .{0,40}not (described|reported)|结局评估未",
    },
    "selective_reporting": {
        "risk": r"(outcomes?|harms?) (were|was) not collected|outcome (was )?changed|未收集(结局|不良事件)",
        "partial": r"protocol available on request",
        "protect": r"all pre-?specified outcomes (were|are) reported|regist(ration|ered) (number|id)|NCT\d+|所有预设结局(均)?报告",
        "absence": r"(protocol|registration) .{0,30}not (reported|available)|方案未",
    },
    "washout": {
        "risk": r"without (a )?washout|no washout (was )?(used|applied)|未设洗脱",
        "protect": r"washout (period )?of \d+|washout period|\d+[- ]day washout|洗脱期",
        "absence": r"no washout period is stated|washout .{0,30}not (stated|described|reported)|洗脱.{0,6}未",
    },
    "carryover": {
        "risk": r"carryover (effect )?was (observed|present)|存在残留效应",
        "protect": r"(no|absence of) carryover|carryover .{0,20}(assessed|tested|absent)|无残留效应|评估了残留",
        "absence": r"carryover .{0,30}not (assessed|reported|mentioned)|残留效应未",
    },
    "period_effect": {
        "risk": r"period effect (was )?(observed|significant|present)|存在(周期|时期)效应",
        "protect": r"no period effect|period effect .{0,20}(tested|not detected|absent)|无(周期|时期)效应",
        "absence": r"period effect .{0,30}not (assessed|reported)|(周期|时期)效应未",
    },
    "confounding_adjustment": {
        "risk": r"unadjusted|no adjustment|未(校正|调整)",
        "partial": r"age[- ]adjusted only|仅校正",
        "protect": r"adjusted for|multivariable|multi-variable|propensity|多因素|校正了|调整了",
        "absence": r"confound\w+ .{0,30}not (adjusted|reported)|混杂未",
    },
    "follow_up_completeness": {
        "risk": r"follow[- ]up (rate )?(was )?(<|below) ?\d{2}%|大量失访",
        "partial": r"lost to follow[- ]?up|失访",
        "protect": r"follow[- ]up (was )?complete|\d{2,3}% (were )?followed|随访完整|随访率",
        "absence": r"follow[- ]up .{0,30}not reported|随访未报告",
    },
    "immortal_time": {
        "risk": r"immortal time bias|存在不朽时间",
        "protect": r"landmark analysis|time[- ]dependent|时间依赖|界标分析",
        "absence": r"immortal time .{0,30}not|不朽时间未",
    },
    "control_selection": {
        "risk": r"unmatched volunteers|hospital controls|未匹配",
        "protect": r"matched controls?|controls (were|are) (matched|selected)|匹配对照|对照组匹配",
        "absence": r"controls? .{0,30}not described|对照未描述",
    },
    "recall_bias": {
        "risk": r"recall bias (is |was )?(likely|present)|存在回忆偏倚",
        "protect": r"(records|registry|medical records) (were|was) used|病历记录|减少回忆偏倚",
        "absence": r"recall bias .{0,30}not|回忆偏倚未",
    },
    "measurement_validity": {
        "risk": r"self[- ]reported only|仅自报",
        "protect": r"validated (scale|questionnaire|instrument)|校准|验证过的(量表|工具)",
        "absence": r"(validity|validation) .{0,30}not reported|效度未",
    },
    "dual_screening": {
        "risk": r"single reviewer|一名(研究者|评审)(独立)?筛选",
        "protect": r"(two|2) (reviewers|investigators) (independently )?(screened|selected|extracted)|双人(独立)?(筛选|提取)|两名研究者独立",
        "absence": r"(screening|selection) .{0,30}(single|not described)|筛选(方式|流程)未|未描述筛选",
    },
    "publication_bias": {
        "risk": r"publication bias (was )?(present|detected|suspected)|存在发表偏倚",
        "partial": r"funnel plot|漏斗图",
        "protect": r"(egger|begg).{0,20}(test|p)|funnel plot .{0,30}symmetr|发表偏倚.{0,10}(检验|评估)|评估了发表偏倚",
        "absence": r"publication bias .{0,30}not (assessed|reported)|未(评估|检验)发表偏倚|发表偏倚未",
    },
    "reference_standard": {
        "risk": r"reference standard .{0,20}(not applied|inconsistent)|金标准未(统一)?施加",
        "protect": r"reference standard .{0,30}(applied|used)|金标准",
        "absence": r"reference standard .{0,30}not (described|reported)|金标准未描述",
    },
    "spectrum_bias": {
        "risk": r"(healthy|asymptomatic) controls only|仅健康对照",
        "protect": r"consecutive (patients|participants)|spectrum .{0,20}representative|连续纳入",
        "absence": r"(spectrum|case mix) .{0,30}not|谱系未",
    },
    "animal_randomization": {
        "risk": r"(animals|mice|rats) (were )?assigned (by|according)|动物由研究者分配",
        "protect": r"(animals|mice|rats) (were )?randomi[sz]ed|randomly assigned (animals|mice|rats)|动物随机(分组|分配)",
        "absence": r"(randomization|random allocation) .{0,30}not (described|reported)|随机(分组|分配)未描述",
    },
    "animal_allocation_concealment": {
        "risk": r"unconcealed (allocation|assignment)|未隐藏分配",
        "protect": r"concealed (allocation|assignment)|分配隐藏",
        "absence": r"(allocation )?concealment .{0,30}not|分配隐藏未",
    },
    "animal_blinding": {
        "risk": r"unblinded|open[- ]label|未设盲",
        "protect": r"blinded (assess|evaluation|measurement)|评估者盲法|盲法测量",
        "absence": r"blinding .{0,30}not (described|reported)|盲法未",
    },
}

# reporting_completeness items: present / partial / absence
REPORT_SPECS: dict[str, dict[str, str]] = {
    "primary_outcome": {
        "present": r"primary (outcome|endpoint)|主要(结局|终点)|主要观察指标",
        "partial": r"(outcome|endpoint) (was|is)|(结局|终点)为",
        "absence": r"primary outcome .{0,30}not (defined|reported)|主要结局未",
    },
    "harms": {
        "present": r"adverse events? (were|was|are)|side effects?|harms? (were|was)|不良事件|不良反应",
        "partial": r"tolerab|安全性",
        "absence": r"adverse events? (were|are|was) not (reported|collected)|harms? .{0,20}not reported|未(报告|收集)不良事件|不良事件未",
    },
    "limitations": {
        "present": r"limitations?|局限(性)?|不足之处",
        "partial": r"caution|谨慎解释",
        "absence": r"limitations? .{0,30}not (itemized|reported|discussed)|局限性未",
    },
    "funding_coi": {
        "present": r"funding|funded by|grant|conflict\w* of interest|competing interests?|资助|基金|利益冲突",
        "partial": r"acknowledg",
        "absence": r"(funding|conflict\w* of interest) .{0,30}not|资助未|利益冲突未",
    },
    "data_availability": {
        "present": r"data (are|is) available|availability of data|supplementary (data|material)|数据(可|可获|共享)|补充材料",
        "partial": r"available on request|可索取",
        "absence": r"data availability .{0,30}not|数据可得性未",
    },
    "protocol_registration": {
        "present": r"(trial )?regist(ration|ered)|NCT\d+|ISRCTN\d+|ChiCTR|注册(号)?",
        "partial": r"protocol (was )?published|方案已发表",
        "absence": r"(not|without) (prospectively )?registered|未(前瞻)?注册",
    },
    "search_dates": {
        "present": r"(searched|search).{0,40}(from|between|up to|to) .{0,30}\b(19|20)\d{2}\b|检索(时间|日期|至)|截至.{0,4}\d{4}",
        "partial": r"databases? (were|was) searched|检索了?数据库",
        "absence": r"search (dates? )?.{0,30}not reported|检索时间未",
    },
    "databases_listed": {
        "present": r"MEDLINE|PubMed|Embase|Cochrane|Web of Science|Scopus|PsycINFO|CINAHL|CNKI|万方|数据库",
        "partial": r"electronic databases?|电子数据库",
        "absence": r"databases? .{0,30}not (listed|reported)|数据库未",
    },
    "eligibility_criteria": {
        "present": r"(inclusion|eligibility) criteria|exclusion criteria|纳入(标准|排除)|排除标准",
        "partial": r"(studies|patients) (were|was) eligible|符合条件",
        "absence": r"(eligibility|inclusion) criteria .{0,30}not|纳入标准未",
    },
    "rob_tool": {
        "present": r"risk of bias|RoB ?2|ROBINS|Newcastle-Ottawa|QUADAS|AMSTAR|偏倚风险(评估|工具)",
        "partial": r"quality (assessment|appraisal)|质量评价",
        "absence": r"risk of bias .{0,30}not (assessed|reported)|未评估偏倚",
    },
    "indeterminate_handling": {
        "present": r"indeterminate|uninterpretable|不可判读|不确定结果",
        "partial": r"excluded from analysis|排除出分析",
        "absence": r"indeterminate .{0,30}not|不确定结果未",
    },
    "inclusion_exclusion": {
        "present": r"(inclusion|exclusion) criteria|纳入标准|排除标准",
        "partial": r"(animals|mice) (were )?excluded|剔除",
        "absence": r"(inclusion|exclusion) criteria .{0,30}not|纳入标准未",
    },
    "diagnostic_basis": {
        "present": r"histopatholog|biopsy|diagnosed by|confirmed by|病理(证实|诊断)|确诊",
        "partial": r"clinical diagnosis|临床诊断",
        "absence": r"diagnos\w+ .{0,30}not (described|confirmed)|诊断依据未",
    },
    "follow_up": {
        "present": r"follow[- ]up (of|for|period)|随访",
        "partial": r"monitor",
        "absence": r"follow[- ]up .{0,30}not reported|随访未报告",
    },
}

# evidence_sufficiency items: strong / weak patterns
SUFF_SPECS: dict[str, dict[str, str]] = {
    "sample_size": {
        "strong": r"\b[nN]\s*=\s*\d+|\b\d+\s+(adults|participants|patients|subjects|mice|rats|animals)\b|\d+\s*(例|名|只)",
        "weak": r"\b(sample|cohort|group)\b",
    },
    "sample_size_justification": {
        "strong": r"sample size (calculation|was calculated|was estimated)|power(ed)? (calculation|analysis|to detect)|样本量(计算|估算)|功效(分析|检验)",
        "weak": r"pilot (study|trial)|预实验",
    },
    "effect_estimate_precision": {
        "strong": r"(mean difference|odds ratio|hazard ratio|risk ratio|效应值|风险比|比值比).{0,120}(95%|confidence interval|置信区间)|95%\s*(CI|置信区间).{0,60}p\s*[<=>]",
        "weak": r"p\s*[<=>]\s*0?\.\d+|95%\s*CI|confidence interval|置信区间|mean difference|均值差",
    },
    "multiplicity": {
        "strong": r"Bonferroni|Holm|Benjamini|false discovery|multiple (comparisons|testing) (were|was) (adjusted|corrected)|多重(比较|校正)",
        "weak": r"(multiple|several|\d+) (outcomes|endpoints|comparisons)|多个(结局|终点)|secondary outcomes?",
    },
    "paired_analysis": {
        "strong": r"paired (t[- ]?test|test|analysis)|period effect .{0,30}(tested|analysed)|配对(t)?(检验|分析)",
        "weak": r"t[- ]?test|检验",
    },
    "response_rate": {
        "strong": r"response rate (of|was)? ?\d+|\d+% (responded|response)|应答率|回收率",
        "weak": r"(questionnaires?|surveys?) (were|was) (returned|completed)|问卷",
    },
    "heterogeneity": {
        "strong": r"I\s*[²2]\s*=|I\s*[²2]\s*of|heterogeneity .{0,20}(assessed|statistic|test)|异质性(检验|评估)",
        "weak": r"heterogeneity|异质性",
    },
    "certainty_of_evidence": {
        "strong": r"GRADE|certainty of evidence|证据(质量|确定性|等级)",
        "weak": r"quality of evidence",
    },
    "animal_sample_size": {
        "strong": r"\b[nN]\s*=\s*\d+ (mice|rats|animals)|\d+ (mice|rats|animals) per (group|cage)|每组\d+|\d+\s*只",
        "weak": r"\b(mice|rats|animals)\b",
    },
}

# study_design fixed items are graded by dedicated logic, not regex specs.
DESIGN_ITEMS = ("design_statement", "design_matches_question", "design_features")

FIXED_ITEMS: list[tuple[str, str]] = (
    [(item, "study_design") for item in DESIGN_ITEMS]
    + [(item, "evidence_sufficiency") for item in ("sample_size", "sample_size_justification", "effect_estimate_precision", "multiplicity")]
    + [(item, "bias_risk") for item in ("selection_bias", "performance_bias", "detection_bias", "attrition_bias", "reporting_bias")]
    + [(item, "reporting_completeness") for item in ("primary_outcome", "harms", "limitations", "funding_coi", "data_availability")]
)

TYPE_CHECKS: dict[str, list[tuple[str, str]]] = {
    "rct_parallel": [
        ("randomization_sequence", "bias_risk"),
        ("allocation_concealment", "bias_risk"),
        ("blinding_participants", "bias_risk"),
        ("blinding_outcome_assessor", "bias_risk"),
        ("protocol_registration", "reporting_completeness"),
        ("selective_reporting", "bias_risk"),
    ],
    "rct_crossover": [
        ("randomization_sequence", "bias_risk"),
        ("allocation_concealment", "bias_risk"),
        ("blinding_participants", "bias_risk"),
        ("blinding_outcome_assessor", "bias_risk"),
        ("protocol_registration", "reporting_completeness"),
        ("selective_reporting", "bias_risk"),
        ("washout", "bias_risk"),
        ("carryover", "bias_risk"),
        ("period_effect", "bias_risk"),
        ("paired_analysis", "evidence_sufficiency"),
    ],
    "cluster_rct": [
        ("randomization_sequence", "bias_risk"),
        ("allocation_concealment", "bias_risk"),
        ("blinding_participants", "bias_risk"),
        ("blinding_outcome_assessor", "bias_risk"),
        ("protocol_registration", "reporting_completeness"),
        ("selective_reporting", "bias_risk"),
    ],
    "quasi_experimental": [
        ("eligibility", "study_design"),
        ("confounding_adjustment", "bias_risk"),
        ("follow_up_completeness", "bias_risk"),
    ],
    "cohort": [
        ("eligibility", "study_design"),
        ("exposure_measurement", "study_design"),
        ("confounding_adjustment", "bias_risk"),
        ("follow_up_completeness", "bias_risk"),
        ("immortal_time", "bias_risk"),
    ],
    "case_control": [
        ("control_selection", "bias_risk"),
        ("matching", "study_design"),
        ("recall_bias", "bias_risk"),
    ],
    "cross_sectional": [
        ("sampling_frame", "study_design"),
        ("response_rate", "evidence_sufficiency"),
        ("measurement_validity", "bias_risk"),
    ],
    "systematic_review": [
        ("search_dates", "reporting_completeness"),
        ("databases_listed", "reporting_completeness"),
        ("eligibility_criteria", "reporting_completeness"),
        ("dual_screening", "bias_risk"),
        ("rob_tool", "reporting_completeness"),
        ("heterogeneity", "evidence_sufficiency"),
        ("publication_bias", "bias_risk"),
        ("certainty_of_evidence", "evidence_sufficiency"),
    ],
    "meta_analysis": [
        ("search_dates", "reporting_completeness"),
        ("databases_listed", "reporting_completeness"),
        ("eligibility_criteria", "reporting_completeness"),
        ("dual_screening", "bias_risk"),
        ("rob_tool", "reporting_completeness"),
        ("heterogeneity", "evidence_sufficiency"),
        ("publication_bias", "bias_risk"),
        ("certainty_of_evidence", "evidence_sufficiency"),
    ],
    "diagnostic": [
        ("reference_standard", "bias_risk"),
        ("spectrum_bias", "bias_risk"),
        ("indeterminate_handling", "reporting_completeness"),
    ],
    "animal_preclinical": [
        ("animal_randomization", "bias_risk"),
        ("animal_allocation_concealment", "bias_risk"),
        ("animal_blinding", "bias_risk"),
        ("animal_sample_size", "evidence_sufficiency"),
        ("inclusion_exclusion", "reporting_completeness"),
    ],
    "case_report": [
        ("diagnostic_basis", "reporting_completeness"),
        ("follow_up", "reporting_completeness"),
    ],
}

# design-family type checkpoints use small dedicated specs
DESIGN_CHECKPOINT_SPECS: dict[str, dict[str, str]] = {
    "eligibility": {
        "strong": r"(inclusion|eligibility) criteria (were|was|are)|eligible (patients|participants) (were|are)|纳入(标准|条件)",
        "weak": r"(patients|participants) (were|was) (recruited|enrolled)|纳入",
    },
    "exposure_measurement": {
        "strong": r"exposure (was |is )?(measured|assessed|defined)|暴露(测量|评估|定义)",
        "weak": r"exposure|暴露",
    },
    "matching": {
        "strong": r"matched (for|by|on)|1:\d+ match|匹配(了|因素)",
        "weak": r"match",
    },
    "sampling_frame": {
        "strong": r"sampling frame|random sample|stratified|抽样框|分层抽样|随机抽样",
        "weak": r"sample|样本",
    },
}

FEATURE_PATTERNS: dict[str, str] = {
    "rct_parallel": r"random|allocat|blind",
    "rct_crossover": r"crossover|washout|period",
    "cluster_rct": r"cluster|整群",
    "quasi_experimental": r"intervention|control group|对照组",
    "cohort": r"follow[- ]up|exposure|随访|暴露",
    "case_control": r"controls?|cases? and|对照",
    "cross_sectional": r"survey|questionnaire|prevalence|问卷|患病率",
    "diagnostic": r"sensitivity|specificity|reference standard|灵敏度|特异度|金标准",
    "systematic_review": r"search|databases?|eligibility|检索|数据库",
    "meta_analysis": r"pooled|forest|heterogeneity|合并|森林图",
    "case_report": r"presented with|diagnos|就诊|确诊",
    "animal_preclinical": r"\bmice\b|\brats?\b|animals?|小鼠|大鼠",
    "in_vitro": r"cells?|culture|细胞",
    "qualitative": r"interview|theme|访谈|主题",
}

DECISIVE_BY_FAMILY = {
    "study_design": {"支持"},
    "bias_risk": {"明确存在", "未见迹象"},
    "evidence_sufficiency": set(),
    "reporting_completeness": set(),
}

# -- v1.4.0: expanded protection-sentence rule family (ported from v1.3.0 §10.2) --
# Real papers state protective features in many phrasings; the v1.2.0 set was
# too narrow and left honest protective sentences unresolvable as 证据不足.
# Each entry extends the item's "protect" pattern so the sentence, when present,
# is found — evidence is located, judgments are never loosened. recheck.py must
# mirror these exact additions (its replay table is a copy of the scale data).
EXTRA_PROTECT: dict[str, str] = {
    "randomization_sequence": (
        r"randomi[sz]ation (was )?(performed|done|carried out)|"
        r"randomly assigned|random assignment|random digit|random table|"
        r"randomi[sz]ed (into|to) (the )?(groups|arms|interventions)|"
        r"计算机(生成)?随机|随机(分配|分组)由"
    ),
    "allocation_concealment": (
        r"concealed allocation|allocation was concealed|"
        r"central(ized)? (allocation|randomi[sz]ation)|"
        r"opaque sealed|sealed (and )?numbered envelope|不透明密封信封|中心化分配"
    ),
    "blinding_participants": (
        r"participants and (personnel|investigators) (were|are) blinded|"
        r"blinding was maintained|double[- ]blind|双盲|参与者与(研究者|工作人员)均设盲"
    ),
    "blinding_outcome_assessor": (
        r"blinded (outcome )?(assessment|evaluation|review)|"
        r"assessors? were masked|结局评估(设盲|盲法)|盲法评估结局"
    ),
    "attrition_bias": (
        r"all \d+ participants (completed|were analyzed)|"
        r"no (participants|subjects|mice|rats) (withdrew|dropped)|"
        r"completion rate (of|was) \d+|全部(受试者|小鼠|大鼠)完成|无脱落"
    ),
    "reporting_bias": (
        r"all pre-?specified outcomes (were|are) reported|all outcomes (were|are) reported|"
        r"registered (prospectively )?(at|with)|NCT\d+|ISRCTN\d+|登记号|预注册"
    ),
    "dual_screening": (
        r"(two|2) (reviewers|investigators|authors) (independently )?(screened|selected|extracted)|"
        r"disagreements? (were|was) (resolved|discussed)|两名(评审|研究者)(独立)?(筛选|提取)|分歧(经)?协商"
    ),
    "animal_randomization": (
        r"(mice|rats|animals) (were )?randomly (assigned|divided)|"
        r"randomi[sz]ed into (groups|arms)|动物随机(分组|分配)为"
    ),
    "animal_allocation_concealment": (
        r"(animals|mice|rats) (were )?(randomly )?(assigned|distributed) by a (person|investigator) (blinded|unaware)|"
        r"allocation (was )?concealed|分组(由)?盲法(人员)?进行"
    ),
    "animal_blinding": (
        r"blinded (assessment|evaluation|measurement)s?|investigator was blinded|"
        r"(researcher|assessor) (was|were) blinded to (group|treatment)|盲法(评估|测量|分组)"
    ),
}

for _extra_item, _extra_pat in EXTRA_PROTECT.items():
    if _extra_item in BIAS_SPECS:
        cur = BIAS_SPECS[_extra_item].get("protect", "")
        BIAS_SPECS[_extra_item]["protect"] = (cur + "|" + _extra_pat).strip("|")

# presence-side additions for reporting/sufficiency items (v1.4.0)
EXTRA_PRESENT: dict[str, str] = {
    "funding_coi": r"no conflict(s)? of interest|conflict(s)? of interest (were|are) (declared|stated)|无利益冲突|利益冲突(已)?声明",
    "data_availability": r"data (are|is) available|available (from|upon) (the )?authors|available upon (reasonable )?request|数据(可|已)(公开|共享|索取)",
    "primary_outcome": r"primary (outcome|endpoint) (was|were)|主要(结局|终点)(为|是)",
    "sample_size_justification": r"power (calculation|analysis)|sample size (was )?calculated|80% power|检验效能|把握度",
}
for _extra_item, _extra_pat in EXTRA_PRESENT.items():
    if _extra_item in REPORT_SPECS:
        cur = REPORT_SPECS[_extra_item].get("present", "")
        REPORT_SPECS[_extra_item]["present"] = (cur + "|" + _extra_pat).strip("|")
    if _extra_item in SUFF_SPECS:
        cur = SUFF_SPECS[_extra_item].get("strong", "")
        SUFF_SPECS[_extra_item]["strong"] = (cur + "|" + _extra_pat).strip("|")

ALL_ITEM_IDS = {item for item, _ in FIXED_ITEMS}
for _checks in TYPE_CHECKS.values():
    for _item, _fam in _checks:
        ALL_ITEM_IDS.add(_item)

# Fixed bias items whose construct is operationalized by a type checkpoint:
# they are not duplicated, the checkpoint row carries the evidence.
# v1.4.0 extends applicability to observational designs (方向 3：按文献类型
# 选择适用的偏倚领域) — 观察性/横断面/诊断研究没有「治疗分配盲法」构念，
# performance_bias（或连同 selection/detection/reporting）由设计类检查点承担，
# 不出重复行。case_report: 单病例无对照、无分配、无预设结局，这些偏倚领域不适用。
SKIP_FIXED_BIAS = {
    "rct_parallel": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "rct_crossover": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "cluster_rct": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "quasi_experimental": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "cohort": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "case_control": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "cross_sectional": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
    "animal_preclinical": ("selection_bias", "performance_bias", "detection_bias"),
    "diagnostic": ("selection_bias", "performance_bias", "detection_bias"),
    "case_report": ("selection_bias", "performance_bias", "detection_bias", "reporting_bias"),
}


def item_family(item_id: str, study_type: str | None = None) -> str | None:
    for item, fam in FIXED_ITEMS:
        if item == item_id:
            return fam
    if study_type:
        for item, fam in TYPE_CHECKS.get(study_type, []):
            if item == item_id:
                return fam
    for checks in TYPE_CHECKS.values():
        for item, fam in checks:
            if item == item_id:
                return fam
    return None


def _clauses(text: str) -> list[str]:
    parts = re.split(r"[;；.。]", text)
    return [p.strip() for p in parts if p.strip()] or [text.strip()]


def _is_absence(text: str) -> bool:
    return re.search(ABSENCE_RX, text, re.I) is not None


def _hit(lines: list[DocLine], pattern: str, sections: tuple[str, ...], positive: bool) -> DocLine | None:
    rx = re.compile(pattern, re.I)
    for ln in lines:
        if ln.section not in sections:
            continue
        units = _clauses(ln.text) if positive else [ln.text]
        for unit in units:
            if not rx.search(unit):
                continue
            if positive and _is_absence(unit):
                continue
            return ln
    return None


def _best_hit(lines: list[DocLine], pattern: str, positive: bool) -> tuple[DocLine | None, str]:
    """Return (line, tier_name) searching methods/results, then body, then abstract."""
    for tier_name, sections in zip(("methods_results", "body", "abstract"), TIERS):
        ln = _hit(lines, pattern, sections, positive)
        if ln:
            return ln, tier_name
    return None, "none"


def detect_type(lines: list[DocLine]) -> tuple[str, DocLine | None, str]:
    # ordered: first matching type with a methods/results or body sentence wins
    found: dict[str, tuple[DocLine, str]] = {}
    for label, pattern in TYPE_PATTERNS:
        ln, tier = _best_hit(lines, pattern, positive=True)
        if ln and tier != "none":
            found[label] = (ln, tier)
    if "meta_analysis" in found:
        ln, tier = found["meta_analysis"]
        return "meta_analysis", ln, tier
    if "systematic_review" in found:
        ln, tier = found["systematic_review"]
        return "systematic_review", ln, tier
    cross = found.get("rct_crossover")
    rand = found.get("rct_parallel")
    if cross and rand:
        ln, tier = cross if cross[0].line <= rand[0].line else rand
        return "rct_crossover", ln, tier
    if "cluster_rct" in found and rand:
        ln, tier = found["cluster_rct"]
        return "cluster_rct", ln, tier
    for label in (
        "rct_crossover",
        "rct_parallel",
        "quasi_experimental",
        "diagnostic",
        "cohort",
        "case_control",
        "cross_sectional",
        "case_report",
        "animal_preclinical",
        "in_vitro",
        "qualitative",
    ):
        if label in found:
            ln, tier = found[label]
            return label, ln, tier
    return "unclear", None, "none"


def detect_type_secondary(lines: list[DocLine]) -> tuple[str, DocLine | None, str]:
    """v1.4.0: second independent type reading — title/abstract naming only.

    Shares the same ordered selection as detect_type, so the two readings can
    disagree only through the evidence section, never through ordering rules.
    """
    found: dict[str, tuple[DocLine, str]] = {}
    for label, pattern in TYPE_PATTERNS:
        ln = _hit(lines, pattern, ("abstract", "title"), positive=True)
        if ln:
            found[label] = (ln, "abstract")
    if "meta_analysis" in found:
        ln, tier = found["meta_analysis"]
        return "meta_analysis", ln, tier
    if "systematic_review" in found:
        ln, tier = found["systematic_review"]
        return "systematic_review", ln, tier
    cross = found.get("rct_crossover")
    rand = found.get("rct_parallel")
    if cross and rand:
        ln, tier = cross if cross[0].line <= rand[0].line else rand
        return "rct_crossover", ln, tier
    if "cluster_rct" in found and rand:
        ln, tier = found["cluster_rct"]
        return "cluster_rct", ln, tier
    for label in (
        "rct_crossover",
        "rct_parallel",
        "quasi_experimental",
        "diagnostic",
        "cohort",
        "case_control",
        "cross_sectional",
        "case_report",
        "animal_preclinical",
        "in_vitro",
        "qualitative",
    ):
        if label in found:
            ln, tier = found[label]
            return label, ln, tier
    return "unclear", None, "none"


def _mk_row(
    doc: Document,
    row_id: str,
    item_id: str,
    family: str,
    type_scope: str,
    judgment: str,
    grade: str,
    ln: DocLine | None,
    rule_id: str,
    threshold: str,
    *,
    absence: bool = False,
    abstain: bool = False,
    conflict: bool = False,
    source: str = "rule",
    calc: dict | None = None,
) -> dict[str, Any]:
    row = {
        "row_id": row_id,
        "family": family,
        "item_id": item_id,
        "type_scope": type_scope,
        "judgment": judgment,
        "grade": grade,
        "locator": doc.locator(ln) if ln else {"file": doc.doc_id, "page": None, "line": None, "section": None},
        "quote": ln.text[:400] if ln else "",
        "rule_id": rule_id,
        "threshold": threshold,
        "absence": absence,
        "abstain": abstain,
        "conflict": conflict,
        "source": source,
    }
    if calc:
        row["calc"] = calc
    return row


def _grade_bias(doc: Document, item_id: str, spec: dict[str, str]) -> tuple[str, str, DocLine | None, str, bool, bool, DocLine | None, str | None]:
    """Return judgment, grade, line, reason, absence, conflict, other_line, baseline.

    baseline differs from grade only when an abstract-only quote was downgraded
    (decisive bias grades require a methods/results sentence).
    """
    lines = doc.lines
    hits: dict[str, tuple[DocLine | None, str]] = {}
    for kind in ("risk", "partial", "protect", "absence"):
        pattern = spec.get(kind)
        if pattern:
            hits[kind] = _best_hit(lines, pattern, positive=kind != "absence")
        else:
            hits[kind] = (None, "none")

    risk_ln, risk_tier = hits["risk"]
    prot_ln, prot_tier = hits["protect"]
    part_ln, part_tier = hits["partial"]
    abs_ln, abs_tier = hits["absence"]

    if abs_ln and (risk_ln or prot_ln):
        # explicit "not reported/described" sentence keeps 证据不足 over any inference
        return (
            "未报告",
            "证据不足",
            abs_ln,
            "the paper states this item is not reported; kept over weaker signals",
            True,
            False,
            risk_ln or prot_ln,
            None,
        )
    if risk_ln:
        conflict = prot_ln is not None
        reason = "explicit risk sentence in the text" + ("; a protection sentence also exists and is recorded as a conflict" if conflict else "")
        if risk_tier == "abstract":
            return (
                "证据不足",
                "证据不足",
                risk_ln,
                "risk sentence found only in the abstract; decisive grades need methods/results",
                False,
                conflict,
                prot_ln if conflict else None,
                "明确存在",
            )
        return "风险信号", "明确存在", risk_ln, reason, False, conflict, prot_ln if conflict else None, None
    if part_ln:
        return "部分迹象", "可能存在", part_ln, "partial signal in the text", False, False, None, None
    if prot_ln:
        # v1.4.0: a protection pattern matched whose immediate continuation
        # carries an execution negation ("could not be performed", "failed
        # to", "was not possible", "unable to") is a risk sentence, not a
        # protective statement. Only the stretch right after the pattern is
        # examined (limited to the same clause), so an unrelated "not blinded"
        # earlier in the line cannot invert a later protective sentence such
        # as "The trial is registered (NCT...)".
        prot_rx = re.compile(spec.get("protect", r"a^"), re.I)
        pm = prot_rx.search(prot_ln.text)
        if pm:
            tail = prot_ln.text[pm.end():pm.end() + 60]
            if re.search(r"could not be|was not possible|failed to|unable to|were unable|not (able to )?(be )?(performed|blinded|masked)|无法(进行|执行)|未能(实行|执行)", tail, re.I):
                return (
                    "风险信号",
                    "明确存在",
                    prot_ln,
                    "protection pattern with an execution-negated continuation; treated as a risk signal",
                    False,
                    False,
                    None,
                    None,
                )
        if prot_tier == "abstract":
            return (
                "证据不足",
                "证据不足",
                prot_ln,
                "protection sentence found only in the abstract; decisive grades need methods/results",
                False,
                False,
                None,
                "未见迹象",
            )
        return "未见该风险迹象", "未见迹象", prot_ln, "protection sentence in the text", False, False, None, None
    if abs_ln:
        return "未报告", "证据不足", abs_ln, "the paper states this item is not reported", True, False, None, None
    return "证据不足", "证据不足", None, "no sentence supports a grade; silence is not evidence of low risk", False, False, None, None


def _grade_report(doc: Document, item_id: str, spec: dict[str, str]) -> tuple[str, str, DocLine | None, str, bool, DocLine | None]:
    """Return judgment, grade, line, reason, absence, present_line."""
    lines = doc.lines
    abs_ln, _ = _best_hit(lines, spec["absence"], positive=False) if spec.get("absence") else (None, "none")
    pres_ln, _ = _best_hit(lines, spec["present"], positive=True) if spec.get("present") else (None, "none")
    part_ln, _ = _best_hit(lines, spec["partial"], positive=True) if spec.get("partial") else (None, "none")
    if abs_ln:
        return "未报告", "未报告", abs_ln, "the paper itself states this is not reported", True, pres_ln
    if pres_ln:
        return "已报告", "已报告", pres_ln, "locatable reporting sentence", False, None
    if part_ln:
        return "部分报告", "部分报告", part_ln, "partial reporting sentence", False, None
    return "未报告", "未报告", None, "no reporting sentence found; silence on a reporting item is 未报告", False, None


def _grade_suff(doc: Document, item_id: str, spec: dict[str, str]) -> tuple[str, str, DocLine | None, str]:
    strong_ln, _ = _best_hit(doc.lines, spec["strong"], positive=True)
    if strong_ln:
        return "有定位证据", "充分", strong_ln, "strong evidence sentence located"
    weak_ln, _ = _best_hit(doc.lines, spec.get("weak", r"a^"), positive=True)
    if weak_ln:
        return "证据偏弱", "不足", weak_ln, "only weak or partial evidence located"
    return "未定位到证据", "不足", None, "no evidence sentence located"


def _grade_design_checkpoint(doc: Document, item_id: str, spec: dict[str, str]) -> tuple[str, str, DocLine | None, str]:
    strong_ln, _ = _best_hit(doc.lines, spec["strong"], positive=True)
    if strong_ln:
        return "设计特征有原文支持", "支持", strong_ln, "design feature sentence located"
    weak_ln, _ = _best_hit(doc.lines, spec.get("weak", r"a^"), positive=True)
    if weak_ln:
        return "设计特征只有间接表述", "部分支持", weak_ln, "indirect design sentence"
    return "设计特征未在原文出现", "不支持", None, "no design feature sentence"


def _abstract_downgrade(
    family: str, grade: str, tier: str
) -> str | None:
    """Decisive grades may not come from the abstract."""
    if tier != "abstract":
        return None
    if grade in DECISIVE_BY_FAMILY.get(family, set()):
        if family == "study_design":
            return "部分支持"
        return "证据不足"
    return None


def _overall(rows: list[dict[str, Any]], no_text: bool) -> dict[str, Any]:
    bias = [r for r in rows if r["family"] == "bias_risk" and not r["abstain"]]
    graded = [r for r in bias if r["grade"] in ("明确存在", "可能存在", "未见迹象", "证据不足")]
    if no_text or not graded:
        level = "不可评价"
    elif any(r["grade"] == "明确存在" for r in graded):
        level = "高风险"
    elif any(r["grade"] == "可能存在" for r in graded):
        level = "中等风险"
    elif any(r["grade"] == "证据不足" for r in graded):
        level = "证据不足"
    elif len(graded) >= 3 and all(r["grade"] == "未见迹象" for r in graded):
        level = "低风险"
    else:
        level = "不可评价"
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["grade"]] = counts.get(r["grade"], 0) + 1
    return {
        "level": level,
        "threshold": f"{SCALE['overall_threshold'].get(level, '无可判定行')}（命中此条）",
        "from_items": [r["item_id"] for r in graded],
        "counts": counts,
    }


def _queue(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    review: list[dict[str, Any]] = []
    resolved: list[str] = []
    for r in rows:
        needs = r["grade"] in ("可能存在", "证据不足", "不可评价") or r["conflict"]
        if needs:
            loc = r.get("locator") or {}
            opens = {
                "file": loc.get("file"),
                "page": loc.get("page"),
                "section": loc.get("section"),
            }
            if loc.get("table"):
                opens["table"] = loc["table"]
            why = (
                "等级为%s，需要人工回到原文确认" % r["grade"]
                if not r["conflict"]
                else "风险句与保护句并存，需要人工裁决"
            )
            review.append({"row_id": r["row_id"], "item_id": r["item_id"], "why": why, "opens": opens})
        else:
            resolved.append(r["row_id"])
    return review, resolved


def _coverage(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for fam in GRADE_ENUM:
        fam_rows = [r for r in rows if r["family"] == fam]
        out[fam] = {
            "applicable": len(fam_rows),
            "judged": len([r for r in fam_rows if not r["abstain"] and r["grade"] != "不可评价"]),
            "abstained": len([r for r in fam_rows if r["grade"] == "不可评价"]),
        }
    return out


def _polarity_selfcheck(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """v1.4.0: grade-quote consistency self-check (ported from v1.3.0 §10.5).

    For every bias_risk row with a quote, compare the grade's implied polarity
    against the item's risk/protect patterns. A row graded 未见迹象 whose quote
    carries the risk pattern (but not the protect pattern), or a row graded
    明确存在 whose quote carries the protect pattern (but not the risk pattern),
    is self-contradictory and is downgraded to 证据不足. It never upgrades a
    grade — it only removes wrong decisive grades. Returns (rows, conflicts).
    """
    out: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for row in rows:
        if row["family"] != "bias_risk":
            out.append(row)
            continue
        grade = row["grade"]
        quote = row.get("quote") or ""
        if grade not in ("明确存在", "未见迹象") or not quote:
            out.append(row)
            continue
        spec = BIAS_SPECS.get(row["item_id"])
        if spec is None:
            out.append(row)
            continue
        risk_m = spec.get("risk") and re.search(spec["risk"], quote, re.I)
        prot_m = spec.get("protect") and re.search(spec["protect"], quote, re.I)
        downgrade = False
        reason = ""
        if grade == "未见迹象" and risk_m and not prot_m:
            downgrade = True
            reason = "引文含风险信号却判『未见迹象』"
        elif grade == "明确存在" and prot_m and not risk_m:
            downgrade = True
            reason = "引文含保护句却判『明确存在』"
        if downgrade:
            new_row = dict(row)
            new_row["grade"] = "证据不足"
            new_row["threshold"] = (row.get("threshold") or "") + "；判级—引文一致性自检：引文极性与本级矛盾，降为证据不足"
            new_row["conflict"] = True
            conflicts.append({
                "kind": "grade_quote_conflict",
                "row_id": row["row_id"],
                "item_id": row["item_id"],
                "quote": quote[:200],
                "grade_before": grade,
                "grade_after": "证据不足",
                "reason": reason,
                "rule_id": "polarity.selfcheck.v1.4",
            })
            out.append(new_row)
        else:
            out.append(row)
    return out, conflicts


def _no_text_appraisal(doc: Document, reason: str) -> dict[str, Any]:
    rows = []
    for item_id, family in FIXED_ITEMS:
        rows.append(
            _mk_row(
                doc,
                f"rule:{doc.doc_id}:{item_id}",
                item_id,
                family,
                "fixed",
                "不可评价",
                "不可评价",
                None,
                f"{family}.{item_id}.v1.2",
                "no extractable text; no grade is assigned",
                abstain=True,
            )
        )
    review, resolved = _queue(rows)
    for entry in review:
        opens = entry.get("opens") or {}
        if opens.get("page") is None:
            opens["page"] = 1
            opens["section"] = opens.get("section") or "methods"
            entry["opens"] = opens
    return {
        "doc_id": doc.doc_id,
        "source_path": doc.path,
        "page_count": doc.page_count,
        "study_type": "unclear",
        "study_type_quote": "",
        "study_type_locator": {"file": doc.doc_id, "page": None, "line": None, "section": None},
        "study_type_confidence": "none",
        "coverage_matrix": _coverage(rows),
        "rows": rows,
        "overall": _overall(rows, True),
        "review_queue": review,
        "resolved_without_review": resolved,
        "human_review_item_count": len(review),
        "exceptions": {
            "full_text_unavailable": True,
            "abstract_only": False,
            "table_unparsable": False,
            "preprint": False,
            "non_english": False,
            "key_evidence_missing": [r["item_id"] for r in rows],
        },
        "conflicts": [],
        "scale_effects": [],
        "note": reason,
    }


def grade_document(doc: Document) -> dict[str, Any]:
    """Deterministic grading. Returns the full appraisal record for one doc."""
    if not doc.text.strip():
        return _no_text_appraisal(doc, "no extractable text layer (scanned PDF or unreadable file); nothing was invented")

    text = doc.text
    non_english = len(re.findall(r"[一-鿿]", text)) > 0.6 * max(len(re.findall(r"\S", text)), 1)
    preprint = bool(re.search(r"preprint|medrxiv|biorxiv|ssrn|预印本", text, re.I))
    abstract_only = "methods" not in doc.sections_seen and "results" not in doc.sections_seen and (
        "abstract" in doc.sections_seen or len(text) < 1500
    )
    mentions_table = bool(re.search(r"\btable\s+\d+|表\s*\d+", text, re.I))
    has_numeric = any(len(re.findall(r"\d", ln.text)) >= 3 for ln in doc.lines)
    table_unparsable = mentions_table and not has_numeric

    study_type, type_ln, type_tier = detect_type(doc.lines)
    sec_type, sec_ln, _ = detect_type_secondary(doc.lines)
    if abstract_only and type_tier != "none":
        type_tier = "abstract"

    # v1.4.0: two independent type readings (methods/results vs title/abstract)
    type_agree = study_type == sec_type or sec_type == "unclear"
    study_type_check = {
        "primary": study_type,
        "secondary": sec_type,
        "agree": type_agree,
        "primary_quote": type_ln.text[:200] if type_ln else "",
        "primary_locator": doc.locator(type_ln) if type_ln else None,
        "secondary_quote": sec_ln.text[:200] if sec_ln else "",
        "secondary_locator": doc.locator(sec_ln) if sec_ln else None,
    }
    type_conflicts: list[dict[str, Any]] = []
    if not type_agree and study_type != "unclear" and sec_type != "unclear":
        type_conflicts.append(
            {
                "kind": "type_conflict",
                "item_id": "study_type",
                "methods_reading": {"type": study_type, "quote": type_ln.text[:200] if type_ln else "",
                                    "locator": doc.locator(type_ln) if type_ln else None},
                "abstract_reading": {"type": sec_type, "quote": sec_ln.text[:200] if sec_ln else "",
                                     "locator": doc.locator(sec_ln) if sec_ln else None},
                "resolution": "两套独立类型读数不一致，取方法/结果侧的读数；保留两段引文等待人工裁决",
                "rule_id": "study_type.second_check.v1.4",
            }
        )

    rows: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    effects: list[dict[str, Any]] = []

    def add_effect(effect: str, row: dict[str, Any], baseline: str, other_ln: DocLine | None) -> None:
        ev_b = {
            "locator": row["locator"],
            "quote": row["quote"],
        }
        ev_a = {
            "locator": doc.locator(other_ln) if other_ln else {"file": doc.doc_id, "page": None, "line": None, "section": "abstract"},
            "quote": other_ln.text[:400] if other_ln else "",
        }
        effects.append(
            {
                "effect": effect,
                "row_id": row["row_id"],
                "item_id": row["item_id"],
                "baseline_grade": baseline,
                "final_grade": row["grade"],
                "evidence_a": ev_a,
                "evidence_b": ev_b,
                "rule_id": row["rule_id"],
            }
        )

    # --- study_design fixed items ---
    type_quote = type_ln.text[:400] if type_ln else ""
    type_loc = doc.locator(type_ln) if type_ln else {"file": doc.doc_id, "page": None, "line": None, "section": None}
    if study_type != "unclear" and type_ln is not None:
        base_grade = "支持"
        final = _abstract_downgrade("study_design", base_grade, type_tier) or base_grade
        row = _mk_row(
            doc,
            f"rule:{doc.doc_id}:design_statement",
            "design_statement",
            "study_design",
            "fixed",
            "设计在%s中有命名句" % (type_tier if type_tier != "none" else "正文"),
            final,
            type_ln,
            "study_design.design_statement.v1.2",
            "方法/结果/正文中的命名句给『支持』；仅摘要命名降为『部分支持』",
        )
        if final != base_grade:
            add_effect("abstract_downgrade", row, base_grade, type_ln)
        rows.append(row)

        row2 = _mk_row(
            doc,
            f"rule:{doc.doc_id}:design_matches_question",
            "design_matches_question",
            "study_design",
            "fixed",
            "命名设计与研究问题相称" if final == "支持" else "命名证据不足，相称性只能部分确认",
            final,
            type_ln,
            "study_design.design_matches_question.v1.2",
            "与 design_statement 同源：命名句成立则相称性『支持』，摘要来源降一级",
        )
        rows.append(row2)

        feature_rx = FEATURE_PATTERNS.get(study_type, r"a^")
        feat_ln, feat_tier = _best_hit(doc.lines, feature_rx, positive=True)
        if feat_ln:
            f_final = _abstract_downgrade("study_design", "支持", feat_tier) or "支持"
            row3 = _mk_row(
                doc,
                f"rule:{doc.doc_id}:design_features",
                "design_features",
                "study_design",
                "fixed",
                "该类型的关键特征在原文出现",
                f_final,
                feat_ln,
                "study_design.design_features.v1.2",
                "类型特征句在方法/结果/正文出现给『支持』，仅摘要降一级",
            )
            if f_final != "支持":
                add_effect("abstract_downgrade", row3, "支持", feat_ln)
        else:
            row3 = _mk_row(
                doc,
                f"rule:{doc.doc_id}:design_features",
                "design_features",
                "study_design",
                "fixed",
                "命名了类型但未找到特征句",
                "部分支持",
                None,
                "study_design.design_features.v1.2",
                "有命名句但无特征句给『部分支持』",
            )
        rows.append(row3)
    else:
        for item_id in DESIGN_ITEMS:
            rows.append(
                _mk_row(
                    doc,
                    f"rule:{doc.doc_id}:{item_id}",
                    item_id,
                    "study_design",
                    "fixed",
                    "研究类型 unclear，设计条目弃权",
                    "不可评价",
                    None,
                    f"study_design.{item_id}.v1.2",
                    "unclear 类型不借用任何清单，设计条目给『不可评价』",
                    abstain=True,
                )
            )

    # --- evidence_sufficiency fixed items ---
    for item_id in ("sample_size", "sample_size_justification", "effect_estimate_precision", "multiplicity"):
        judgment, grade, ln, reason = _grade_suff(doc, item_id, SUFF_SPECS[item_id])
        rows.append(
            _mk_row(
                doc,
                f"rule:{doc.doc_id}:{item_id}",
                item_id,
                "evidence_sufficiency",
                "fixed",
                judgment,
                grade,
                ln,
                f"evidence_sufficiency.{item_id}.v1.2",
                "强证据句给『充分』，弱证据或无定位句给『不足』",
            )
        )

    # --- bias_risk fixed items (skip those covered by type checkpoints) ---
    skip_fixed = set(SKIP_FIXED_BIAS.get(study_type, ()))
    for item_id in ("selection_bias", "performance_bias", "detection_bias", "attrition_bias", "reporting_bias"):
        if item_id in skip_fixed:
            continue
        judgment, grade, ln, reason, absence, conflict, other, baseline = _grade_bias(doc, item_id, BIAS_SPECS[item_id])
        row = _mk_row(
            doc,
            f"rule:{doc.doc_id}:{item_id}",
            item_id,
            "bias_risk",
            "fixed",
            judgment,
            grade,
            ln,
            f"bias_risk.{item_id}.v1.2",
            "明确存在需原文『未实施/开放标签/由研究者分配』句；『未描述』句给证据不足；摘要不给决定性等级",
            absence=absence,
            conflict=conflict,
        )
        if baseline is not None and ln is not None:
            add_effect("abstract_downgrade", row, baseline, ln)
        if absence and other is not None:
            add_effect("absence_not_risk", row, "未见迹象", other)
        if conflict and ln is not None and other is not None:
            conflicts.append(
                {
                    "item_id": item_id,
                    "kept_grade": final,
                    "risk": {"locator": row["locator"], "quote": row["quote"]},
                    "protect": {"locator": doc.locator(other), "quote": other.text[:400]},
                    "resolution": "风险句保留，判 明确存在，等待人工裁决",
                }
            )
        rows.append(row)

    # --- reporting_completeness fixed items ---
    for item_id in ("primary_outcome", "harms", "limitations", "funding_coi", "data_availability"):
        judgment, grade, ln, reason, absence, present_other = _grade_report(doc, item_id, REPORT_SPECS[item_id])
        row = _mk_row(
            doc,
            f"rule:{doc.doc_id}:{item_id}",
            item_id,
            "reporting_completeness",
            "fixed",
            judgment,
            grade,
            ln,
            f"reporting_completeness.{item_id}.v1.2",
            "原文自述未报告→『未报告』(有引文)；找不到句子→『未报告』(进队列核对)",
            absence=absence,
        )
        if absence and present_other is not None:
            add_effect("absence_not_risk", row, "已报告", present_other)
        rows.append(row)
        # special rule: "not collected" harms doubles as reporting_bias=明确存在 evidence
        if item_id == "harms" and ln is not None and re.search(r"not collected|未收集", ln.text, re.I):
            pass  # reporting_bias fixed item already scans for the same sentence

    # --- type checkpoints ---
    for item_id, family in TYPE_CHECKS.get(study_type, []):
        baseline: str | None = None
        if family == "bias_risk":
            judgment, grade, ln, reason, absence, conflict, other, baseline = _grade_bias(doc, item_id, BIAS_SPECS[item_id])
        elif family == "reporting_completeness":
            judgment, grade, ln, reason, absence, present_other = _grade_report(doc, item_id, REPORT_SPECS[item_id])
            conflict, other = False, present_other
        elif family == "evidence_sufficiency":
            judgment, grade, ln, reason = _grade_suff(doc, item_id, SUFF_SPECS[item_id])
            absence, conflict, other = False, False, None
        else:
            judgment, grade, ln, reason = _grade_design_checkpoint(doc, item_id, DESIGN_CHECKPOINT_SPECS[item_id])
            absence, conflict, other = False, False, None
        row = _mk_row(
            doc,
            f"rule:{doc.doc_id}:{item_id}",
            item_id,
            family,
            study_type,
            judgment,
            grade,
            ln,
            f"{family}.{item_id}.v1.2",
            "类型检查点按所属族的同一判级规则执行",
            absence=absence,
            conflict=conflict,
        )
        if baseline is not None and ln is not None:
            add_effect("abstract_downgrade", row, baseline, ln)
        if absence and other is not None:
            base = "未见迹象" if family == "bias_risk" else "已报告"
            add_effect("absence_not_risk", row, base, other)
        if conflict and ln is not None and other is not None:
            conflicts.append(
                {
                    "item_id": item_id,
                    "kept_grade": row["grade"],
                    "risk": {"locator": row["locator"], "quote": row["quote"]},
                    "protect": {"locator": doc.locator(other), "quote": other.text[:400]},
                    "resolution": "风险句保留，判 明确存在，等待人工裁决",
                }
            )
        rows.append(row)

    # v1.4.0: grade-quote polarity self-check before queue/overall aggregation
    rows, polarity_conflicts = _polarity_selfcheck(rows)
    conflicts.extend(polarity_conflicts)
    conflicts.extend(type_conflicts)

    review, resolved = _queue(rows)
    # a silent item still gets one unique place to open: the methods section
    methods_page = next((ln.page for ln in doc.lines if ln.section == "methods"), None)
    anchor_page = methods_page or (doc.lines[0].page if doc.lines else 1)
    for entry in review:
        opens = entry.get("opens") or {}
        if opens.get("page") is None:
            opens["page"] = anchor_page
            opens["section"] = opens.get("section") or "methods"
            entry["opens"] = opens
    missing = [r["item_id"] for r in rows if r["grade"] in ("证据不足", "不可评价")]
    return {
        "doc_id": doc.doc_id,
        "source_path": doc.path,
        "page_count": doc.page_count,
        "study_type": study_type,
        "study_type_quote": type_quote,
        "study_type_locator": type_loc,
        "study_type_confidence": type_tier if study_type != "unclear" else "none",
        "study_type_check": study_type_check,
        "coverage_matrix": _coverage(rows),
        "rows": rows,
        "overall": _overall(rows, False),
        "review_queue": review,
        "resolved_without_review": resolved,
        "human_review_item_count": len(review),
        "grade_quote_conflicts": len(polarity_conflicts),
        "exceptions": {
            "full_text_unavailable": False,
            "abstract_only": abstract_only,
            "table_unparsable": table_unparsable,
            "preprint": preprint,
            "non_english": non_english,
            "key_evidence_missing": missing,
        },
        "conflicts": conflicts,
        "scale_effects": effects,
    }
