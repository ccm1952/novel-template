# 该文件由 Cursor 自动生成
"""skills 包导出 4 个核心校验 skill。

- length_check / dialog_ratio_check：确定性纯函数，无需 LLM；
- detect_continuity_issues / score_text_style：包装对应 Agent。

每个 skill 返回 (issues, extra) 或一致结构，由 ai_validation stage 聚合。
"""
from .cross_chapter import (
    check_arc_progress_global,
    check_ending_closure,
    check_foreshadow_closure,
    check_style_consistency,
)
from .deterministic import dialog_ratio_check, length_check
from .intents_coverage import check_intents_coverage
from .llm_based import detect_continuity_issues, score_text_style
from .longform import (
    build_snapshots_by_chapter,
    collect_longform_issues,
    is_longform_length,
    run_longform_final_audit,
    run_longform_incremental_audit,
    run_longform_window_audit,
)
from .intra_chapter_continuity import check_intra_chapter_continuity
from .writing_directives_check import check_writing_directives
from .longform_extra import resolve_length_category

__all__ = [
    "dialog_ratio_check",
    "length_check",
    "check_intents_coverage",
    "detect_continuity_issues",
    "score_text_style",
    "check_ending_closure",
    "check_foreshadow_closure",
    "check_arc_progress_global",
    "check_style_consistency",
    "build_snapshots_by_chapter",
    "collect_longform_issues",
    "is_longform_length",
    "run_longform_final_audit",
    "run_longform_incremental_audit",
    "run_longform_window_audit",
    "resolve_length_category",
    "check_writing_directives",
    "check_intra_chapter_continuity",
]
