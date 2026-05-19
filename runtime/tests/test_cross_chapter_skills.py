# 该文件由 Cursor 自动生成
"""Phase 3 — 4 个跨章 skill 的单元测试（无 LLM、无文件 IO）。"""
from __future__ import annotations

from runtime.skills.cross_chapter import (
    check_arc_progress_global,
    check_ending_closure,
    check_foreshadow_closure,
    check_style_consistency,
)

# ────────────────────────────────────────────────────────────
# check_ending_closure
# ────────────────────────────────────────────────────────────


class TestEndingClosure:
    def _outline(self, ending_node="node-end-01") -> dict:
        return {
            "ending": {
                "nodeId": ending_node, "summary": "结局",
                "characterEndStates": [
                    {"characterId": "ch-001", "endState": "成长"},
                    {"characterId": "ch-002", "endState": "和解"},
                ],
            },
            "nodes": [
                {"id": "node-hook-01", "kind": "inciting_incident", "isKeyNode": True},
                {"id": "node-midpoint-01", "kind": "midpoint", "isKeyNode": True},
                {"id": ending_node, "kind": "ending", "isKeyNode": True},
            ],
        }

    def test_all_completed(self):
        snap = {"completedOutlineNodeIds": [
            "node-hook-01", "node-midpoint-01", "node-end-01",
        ], "characters": {"ch-001": {}, "ch-002": {}}}
        chars = [{"id": "ch-001"}, {"id": "ch-002"}]
        res = check_ending_closure(
            outline=self._outline(), current_snapshot=snap, characters=chars,
        )
        assert res["score"] == 1.0
        assert res["issues"] == []
        assert res["stats"]["endingNodeCompleted"] is True

    def test_ending_not_done(self):
        snap = {"completedOutlineNodeIds": ["node-hook-01", "node-midpoint-01"],
                "characters": {"ch-001": {}, "ch-002": {}}}
        chars = [{"id": "ch-001"}, {"id": "ch-002"}]
        res = check_ending_closure(
            outline=self._outline(), current_snapshot=snap, characters=chars,
        )
        assert res["score"] < 1.0
        # critical issue：结局节点未完成
        sev = [i["severity"] for i in res["issues"]]
        assert "critical" in sev

    def test_missing_ending(self):
        res = check_ending_closure(
            outline={}, current_snapshot={}, characters=[],
        )
        assert res["score"] == 0.0
        assert res["issues"][0]["ruleId"] == "Q-ENDING-01"


# ────────────────────────────────────────────────────────────
# check_foreshadow_closure
# ────────────────────────────────────────────────────────────


class TestForeshadowClosure:
    def test_all_closed(self):
        events = [
            {"kind": "foreshadow_opened", "sourceRefs": {"hookId": "hook-a"}, "id": "ev-1"},
            {"kind": "foreshadow_closed", "sourceRefs": {"hookId": "hook-a"}, "id": "ev-2"},
        ]
        res = check_foreshadow_closure(
            events=events, outline={}, current_snapshot={},
        )
        assert res["score"] == 1.0
        assert res["issues"] == []

    def test_unclosed_not_in_whitelist(self):
        events = [
            {"kind": "foreshadow_opened", "sourceRefs": {"hookId": "hook-a"}, "id": "ev-1"},
            {"kind": "foreshadow_opened", "sourceRefs": {"hookId": "hook-b"}, "id": "ev-2"},
            {"kind": "foreshadow_closed", "sourceRefs": {"hookId": "hook-a"}, "id": "ev-3"},
        ]
        res = check_foreshadow_closure(
            events=events, outline={}, current_snapshot={},
        )
        assert res["score"] == 0.5
        assert len(res["issues"]) == 1
        assert res["issues"][0]["ruleId"] == "Q-FORESHADOW-01"

    def test_unclosed_in_whitelist(self):
        events = [
            {"kind": "foreshadow_opened", "sourceRefs": {"hookId": "hook-b"}, "id": "ev-2"},
        ]
        outline = {"acceptableOpenHooks": [{"hookId": "hook-b", "reason": "续作伏笔"}]}
        res = check_foreshadow_closure(
            events=events, outline=outline, current_snapshot={},
        )
        assert res["score"] == 1.0  # 白名单豁免
        assert res["issues"] == []

    def test_empty(self):
        res = check_foreshadow_closure(events=[], outline={}, current_snapshot={})
        assert res["score"] == 1.0


# ────────────────────────────────────────────────────────────
# check_arc_progress_global
# ────────────────────────────────────────────────────────────


class TestArcProgress:
    def test_all_protag_touched(self):
        chars = [
            {"id": "ch-001", "role": "protagonist"},
            {"id": "ch-002", "role": "protagonist"},
        ]
        events = [
            {"kind": "character_attribute_change",
             "sourceRefs": {"characterId": "ch-001"}, "consequences": []},
            {"kind": "goal_status_change",
             "sourceRefs": {"characterId": "ch-002"}, "consequences": []},
        ]
        res = check_arc_progress_global(characters=chars, events=events)
        assert res["score"] == 1.0
        assert res["issues"] == []

    def test_cold_protag(self):
        chars = [
            {"id": "ch-001", "role": "protagonist"},
            {"id": "ch-002", "role": "protagonist"},
        ]
        events = [
            {"kind": "character_attribute_change",
             "sourceRefs": {"characterId": "ch-001"}, "consequences": []},
        ]
        res = check_arc_progress_global(characters=chars, events=events)
        assert res["score"] == 0.5
        assert len(res["issues"]) == 1
        assert res["issues"][0]["ruleId"] == "Q-ARC-01"
        assert "ch-002" in res["issues"][0]["message"]

    def test_consequence_path_match(self):
        """没在 sourceRefs.characterId 里，但 consequences.path 包含 ch-001 也算触达。"""
        chars = [{"id": "ch-001", "role": "protagonist"}]
        events = [
            {"kind": "wealth_level_change", "sourceRefs": {},
             "consequences": [{"path": "characters/ch-001/wealth"}]},
        ]
        res = check_arc_progress_global(characters=chars, events=events)
        assert res["score"] == 1.0

    def test_no_protag(self):
        res = check_arc_progress_global(characters=[], events=[])
        assert res["score"] == 1.0


# ────────────────────────────────────────────────────────────
# check_style_consistency
# ────────────────────────────────────────────────────────────


class TestStyleConsistency:
    def test_consistent(self):
        gates = [
            {"scope": {"chapterId": "ch-ep01"}, "score": {"overall": 0.83}},
            {"scope": {"chapterId": "ch-ep02"}, "score": {"overall": 0.85}},
            {"scope": {"chapterId": "ch-ep03"}, "score": {"overall": 0.82}},
        ]
        res = check_style_consistency(chapter_ai_validations=gates)
        assert res["score"] == 1.0
        assert res["issues"] == []

    def test_drift(self):
        gates = [
            {"scope": {"chapterId": "ch-ep01"}, "score": {"overall": 0.95}},
            {"scope": {"chapterId": "ch-ep02"}, "score": {"overall": 0.40}},
        ]
        res = check_style_consistency(chapter_ai_validations=gates)
        assert res["score"] < 1.0
        assert len(res["issues"]) == 1
        assert res["issues"][0]["ruleId"] == "Q-STYLE-CONS-01"

    def test_too_few(self):
        gates = [{"scope": {"chapterId": "ch-ep01"}, "score": {"overall": 0.83}}]
        res = check_style_consistency(chapter_ai_validations=gates)
        # 只有一章 → 跳过判断，给满分
        assert res["score"] == 1.0
