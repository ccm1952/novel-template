# 该文件由 Cursor 自动生成
"""check_intents_coverage skill 单测。"""
from __future__ import annotations

from runtime.skills.intents_coverage import check_intents_coverage


def _scene(**kwargs):
    base = {
        "id": "scene-ep01-01",
        "participants": ["ch-001"],
        "body": "林晓走进教室，攥紧书包带子。",
        "intents": [{
            "characterId": "ch-001",
            "actionSummary": "低头走进教室",
            "drivenByGoalId": "goal-belong",
            "dialogueGist": "",
        }],
    }
    base.update(kwargs)
    return base


def _char(goal_id: str = "goal-belong"):
    return {
        "id": "ch-001",
        "goals": [{"id": goal_id, "status": "active", "description": "归属"}],
    }


def test_intents_coverage_passes_when_aligned():
    issues = check_intents_coverage(_scene(), characters=[_char()])
    must = [i for i in issues if i.get("severity") == "must"]
    assert must == []


def test_intents_missing_is_must():
    scene = _scene()
    del scene["intents"]
    issues = check_intents_coverage(scene, characters=[_char()])
    assert any(i.get("severity") == "must" for i in issues)


def test_participant_without_intent_is_must():
    scene = _scene(participants=["ch-001", "ch-002"], intents=[{
        "characterId": "ch-001",
        "actionSummary": "站着",
    }])
    issues = check_intents_coverage(scene, characters=[_char()])
    assert any("ch-002" in i.get("message", "") for i in issues)


def test_invalid_goal_is_must():
    scene = _scene(intents=[{
        "characterId": "ch-001",
        "actionSummary": "走着",
        "drivenByGoalId": "goal-wrong",
    }])
    issues = check_intents_coverage(scene, characters=[_char()])
    assert any(i.get("severity") == "must" and "goal" in i.get("message", "").lower()
               or "goal-wrong" in i.get("message", "") for i in issues)
