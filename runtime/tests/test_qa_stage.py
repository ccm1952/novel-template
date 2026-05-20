# 该文件由 Cursor 自动生成
"""Phase 3 — qa stage 集成测试（程序化判官 + LLM Director / Deep 占位）。"""
from __future__ import annotations

import json
from pathlib import Path

from runtime.config import ProjectConfig, load_global_config
from runtime.stages import qa as qa_stage


def _build_project(project_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed_for_qa(project_root: Path, *, ending_done: bool = True) -> None:
    """种最小数据集：3 个 CONFIRMED 章节 + ai-validation + bible + snapshot + events。"""
    bible = project_root / "bible"
    state = project_root / "state"
    chapters_dir = project_root / "chapters"
    drafts_dir = project_root / "drafts"
    for d in (bible / "characters", bible / "relationships", state, chapters_dir, drafts_dir):
        d.mkdir(parents=True, exist_ok=True)

    # outline
    (bible / "outline.json").write_text(json.dumps({
        "id": "outline-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "structure": "single_act",
        "acts": [],
        "ending": {
            "nodeId": "node-007-ending", "summary": "结局",
            "tone": "bittersweet",
            "characterEndStates": [
                {"characterId": "ch-001", "endState": "成长", "primaryGoalStatus": "transformed"},
            ],
        },
        "nodes": [
            {"id": "node-001-hook", "kind": "inciting_incident", "isKeyNode": True},
            {"id": "node-007-ending", "kind": "ending", "isKeyNode": True},
        ],
    }, ensure_ascii=False), encoding="utf-8")

    # characters
    (bible / "characters" / "ch-001.json").write_text(json.dumps({
        "id": "ch-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓", "ageStage": "teen", "role": "protagonist",
        "personality": {"core": "内向"},
        "voice": {"register": "neutral", "verbosity": "concise"},
        "goals": [{"id": "goal-belong", "kind": "long_term", "description": "找到归属感"}],
    }, ensure_ascii=False), encoding="utf-8")

    # events.jsonl：本 fixture 严格遵循 A 路径要求 —— events 是 single source of truth，
    # snapshot 由 replay 推出来；qa.run() 入口会 re-materialize，所以 current.json 不必预写
    # （写了也会被覆盖）。每个 ch-ep0X 必须有自己的 chapter_confirmed，否则 completedChapterIds 缺。
    events: list[dict] = [
        {"id": "00000000-0000-4000-8000-000000000001",
         "projectId": project_root.name, "kind": "character_attribute_change",
         "createdAt": "2026-05-15T10:00:00Z", "storyTime": "2024-03-01T10:00:00",
         "realIndex": 1, "summary": "林晓状态变化",
         "consequences": [
             {"op": "set", "path": "characters/ch-001/mood", "value": "确定"},
             # 同时把 ch-001 的核心字段写进 snapshot，让 arc check 有 character 可看
             {"op": "merge", "path": "characters/ch-001",
              "value": {"name": "林晓", "ageStage": "teen"}},
         ],
         "sourceRefs": {"characterId": "ch-001"}},
    ]
    # 3 章 chapter_confirmed —— consequences 推 completedChapterIds + node-001-hook
    for i in range(1, 4):
        cons = [{"op": "add", "path": "completedChapterIds", "value": f"ch-ep0{i}"}]
        if i == 1:
            cons.append({"op": "add", "path": "completedOutlineNodeIds", "value": "node-001-hook"})
        if i == 3 and ending_done:
            cons.append({"op": "add", "path": "completedOutlineNodeIds", "value": "node-007-ending"})
        events.append({
            "id": f"00000000-0000-4000-8000-00000000000{i + 1}",
            "projectId": project_root.name, "kind": "chapter_confirmed",
            "createdAt": f"2026-05-15T10:0{i}:00Z",
            "storyTime": f"2024-03-0{i}T10:00:00",
            "realIndex": i + 1,
            "summary": f"ch-ep0{i} confirmed",
            "consequences": cons,
            "sourceRefs": {"chapterId": f"ch-ep0{i}"},
        })
    (state / "events.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n",
        encoding="utf-8",
    )

    # chapters.json（顶层 list[dict]；3 章都 CONFIRMED）
    (chapters_dir / "chapters.json").write_text(json.dumps([
        {"id": f"ch-ep0{i}", "projectId": project_root.name,
         "index": i, "title": f"第{i}章", "status": "CONFIRMED",
         "summary": "test", "actPosition": "rising_action"}
        for i in range(1, 4)
    ], ensure_ascii=False), encoding="utf-8")

    # 各章 ai-validation.json（GateDecision 结构）
    for i in range(1, 4):
        ch_dir = drafts_dir / f"ch-ep0{i}"
        ch_dir.mkdir(parents=True, exist_ok=True)
        (ch_dir / "ai-validation.json").write_text(json.dumps({
            "id": f"gd-ch-ep0{i}-aival-xxx",
            "projectId": project_root.name,
            "stage": "ai-validation",
            "scope": {"chapterId": f"ch-ep0{i}"},
            "pass": True,
            "score": {"overall": 0.83 + 0.01 * i, "dimensions": {}, "rubricId": "style-fit"},
            "criticalCount": 0, "mustCount": 1, "shouldCount": 2, "niceCount": 1,
            "issues": [],
            "nextAction": "proceed", "createdAt": "2026-05-15T10:00:00Z",
        }, ensure_ascii=False), encoding="utf-8")


# ────────────────────────────────────────────────────────────


def test_qa_pass_minimal(temp_project_root, template_root):
    _seed_for_qa(temp_project_root, ending_done=True)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    gate = qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    assert gate["pass"] is True
    assert gate["criticalCount"] == 0
    assert gate["nextAction"] == "proceed"
    assert gate["stage"] == "qa"
    # 8 个维度都填了
    dims = gate["score"]["dimensions"]
    assert len(dims) == 8
    assert all(0 <= v <= 1 for v in dims.values())
    # 落盘
    assert (temp_project_root / "qa" / "final-qa.json").exists()
    assert (temp_project_root / "qa" / "final-qa.md").exists()
    # 事件
    ev_text = (temp_project_root / "state" / "events.jsonl").read_text(encoding="utf-8")
    assert "QA: 全文终审 通过" in ev_text


def test_qa_fail_ending_not_done(temp_project_root, template_root):
    _seed_for_qa(temp_project_root, ending_done=False)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    gate = qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    assert gate["pass"] is False
    # 结局未闭合 → escalate_to_hitl
    assert gate["nextAction"] == "escalate_to_hitl"
    # critical issue 应该有（结局节点未完成）
    assert gate["criticalCount"] >= 1


def test_qa_requires_chapters_confirmed(temp_project_root, template_root):
    _seed_for_qa(temp_project_root, ending_done=True)
    # 改一章状态为 DRAFTING_DONE → 应该报错
    chs_path = temp_project_root / "chapters" / "chapters.json"
    d = json.loads(chs_path.read_text(encoding="utf-8"))
    d[0]["status"] = "DRAFTING_DONE"
    chs_path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    import pytest as _pytest

    from runtime.errors import StageError
    with _pytest.raises(StageError, match="尚未 CONFIRMED/PERSISTED"):
        qa_stage.run(project=project, global_config=cfg, llm=None, force=False)


def test_qa_threshold_via_env(temp_project_root, template_root, monkeypatch):
    """通过 NOVEL_QA_THRESHOLD 抬高阈值，让一个本来过的项目变成不过。"""
    _seed_for_qa(temp_project_root, ending_done=True)
    monkeypatch.setenv("NOVEL_QA_THRESHOLD", "0.99")
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    gate = qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    assert gate["pass"] is False
    assert gate["nextAction"] == "retry_same_stage"  # 没 critical，普通重试


def test_qa_force_overwrite(temp_project_root, template_root):
    """已存在 qa/final-qa.json 时，未 --force 应该报错；--force 通过。"""
    _seed_for_qa(temp_project_root, ending_done=True)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    import pytest as _pytest

    from runtime.errors import StageError
    with _pytest.raises(StageError, match="已存在"):
        qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    # 加 --force 通过
    gate = qa_stage.run(project=project, global_config=cfg, llm=None, force=True)
    assert gate["pass"] is True


# ────────────────────────────────────────────────────────────
# LLM Director 覆写测试（mock）
# ────────────────────────────────────────────────────────────


def test_qa_llm_director_overrides_hint(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    _seed_for_qa(temp_project_root, ending_done=False)  # 故意让它失败
    mock_responses.set("director", {
        "nextAction": "escalate_to_hitl",
        "retryHint": "建议先调整 outline.ending 与正文匹配后再跑 qa。",
        "narrativeReason": "结局未闭合是结构问题，自动重跑无法修复。",
        "forceHumanIfFailAgain": True,
    })

    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    gate = qa_stage.run(
        project=project, global_config=cfg, llm=mock_llm,
        force=False, use_llm_director=True, deep=False,
    )

    assert "outline.ending" in gate["retryHint"]
    assert gate["nextAction"] == "escalate_to_hitl"
    assert "结局未闭合" in gate.get("notes", "")


def test_qa_llm_director_cannot_proceed_with_critical(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    """LLM Director 想让 critical>0 的也 proceed？被安全阀阻止。"""
    _seed_for_qa(temp_project_root, ending_done=False)
    mock_responses.set("director", {
        "nextAction": "proceed",  # 试图绕过 critical
        "retryHint": "",
        "narrativeReason": "其实问题不大",
    })

    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    gate = qa_stage.run(
        project=project, global_config=cfg, llm=mock_llm,
        force=False, use_llm_director=True, deep=False,
    )
    # 安全阀：critical>0 时 nextAction 不允许 proceed
    assert gate["criticalCount"] > 0
    assert gate["nextAction"] != "proceed"


# ────────────────────────────────────────────────────────────
# Deep 模式测试（mock 一次跨章扫描）
# ────────────────────────────────────────────────────────────


def test_qa_deep_mode_appends_issues(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    _seed_for_qa(temp_project_root, ending_done=True)
    mock_responses.set("cross-chapter-auditor", {
        "issues": [
            {
                "severity": "must", "category": "character_voice",
                "ruleId": "Q-CROSS-01",
                "message": "ch-ep01 vs ch-ep03：林晓性格突变，缺过渡。",
                "suggestion": "在 ch-ep02 加入一段心理转折。",
                "location": {"type": "global", "ref": "cross:ch-ep01-vs-ch-ep03"},
            },
        ],
    })

    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    gate = qa_stage.run(
        project=project, global_config=cfg, llm=mock_llm,
        force=False, use_llm_director=False, deep=True,
    )

    # 跨章 issue 被追加：mustCount 严格 +1（baseline=0）
    assert gate["mustCount"] == 1
    issues = gate.get("issues") or []
    cross = [i for i in issues if i.get("ruleId") == "Q-CROSS-01"]
    assert len(cross) == 1
    assert cross[0]["createdBy"] == "cross-chapter-auditor"
    # notes 里应该有 "Deep audit: 追加 1 条跨章 issue"
    assert "Deep audit: 追加 1 条" in gate.get("notes", "")
