# 该文件由 Cursor 自动生成
"""backfill stage 集成测试：诊断 + 追加 + replay 验证。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.errors import StageError
from runtime.stages import backfill as backfill_stage


def _build_project(project_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed(project_root: Path) -> None:
    """种最小数据：3 个 PERSISTED 章节 + 2 主角 + outline 含 ending；
    events.jsonl 故意只有空 chapter_confirmed（模拟 001 项目的状态）。"""
    bible = project_root / "bible"
    chars_dir = bible / "characters"
    state = project_root / "state"
    chapters_dir = project_root / "chapters"
    for d in (chars_dir, state, chapters_dir):
        d.mkdir(parents=True, exist_ok=True)

    # spec/schemas/Character.schema.json：core + modules 嵌套结构
    (chars_dir / "ch-001.json").write_text(json.dumps({
        "id": "ch-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓",
        "core": {
            "roleInStory": "protagonist",
            "age": {"stage": "teen"},
            "shortDescription": "高二转学生，敏感而内向。",
            "values": ["归属"],
        },
        "modules": {
            "background": {"origin": "县城"},
            "personality": {"bigfive": {"O": 0.7}},
        },
    }, ensure_ascii=False), encoding="utf-8")
    (chars_dir / "ch-002.json").write_text(json.dumps({
        "id": "ch-002", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "陈宇",
        "core": {
            "roleInStory": "deuteragonist",
            "age": {"stage": "teen"},
            "shortDescription": "广播站站长，沉稳。",
        },
        "modules": {},
    }, ensure_ascii=False), encoding="utf-8")

    (bible / "outline.json").write_text(json.dumps({
        "id": "outline-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "structure": "single_act", "acts": [],
        "nodes": [
            {"id": "node-hook", "kind": "inciting_incident", "isKeyNode": True,
             "summary": "起点"},
            {"id": "node-ending", "kind": "ending", "isKeyNode": True,
             "summary": "终点"},
        ],
        "ending": {
            "nodeId": "node-ending", "summary": "结局",
            "characterEndStates": [
                {"characterId": "ch-001", "endState": "成长，找到归属。",
                 "primaryGoalStatus": "achieved"},
                {"characterId": "ch-002", "endState": "继续坚持。",
                 "primaryGoalStatus": "transformed"},
            ],
        },
        "acceptableOpenHooks": [],
    }, ensure_ascii=False), encoding="utf-8")

    # chapters：3 章 PERSISTED
    (chapters_dir / "chapters.json").write_text(json.dumps([
        {"id": "ch-ep01", "projectId": project_root.name,
         "index": 1, "title": "第一章", "status": "PERSISTED",
         "summary": "ep01", "actPosition": "setup",
         "outlineNodeIds": ["node-hook"], "storyTimeEnd": "2024-09-15"},
        {"id": "ch-ep02", "projectId": project_root.name,
         "index": 2, "title": "第二章", "status": "PERSISTED",
         "summary": "ep02", "actPosition": "rising_action",
         "outlineNodeIds": [], "storyTimeEnd": "2024-10-01"},
        {"id": "ch-ep03", "projectId": project_root.name,
         "index": 3, "title": "第三章", "status": "PERSISTED",
         "summary": "ep03", "actPosition": "ending",
         "outlineNodeIds": ["node-ending"], "storyTimeEnd": "2025-01-20"},
    ], ensure_ascii=False), encoding="utf-8")

    # events.jsonl：故意只有空 chapter_confirmed（复刻 001 现状）
    events = []
    for i, cid in enumerate(["ch-ep01", "ch-ep02", "ch-ep03"], start=1):
        events.append({
            "id": f"00000000-0000-4000-8000-{i:012d}",
            "projectId": project_root.name,
            "kind": "chapter_confirmed",
            "createdAt": "2026-05-18T08:00:00Z",
            "storyTime": "INIT", "realIndex": i,
            "summary": f"章节确认：{cid}",
            "consequences": [],  # ← 空，就是问题所在
            "sourceRefs": {"chapterId": cid, "agentId": "review-stage"},
            "tags": ["chapter_confirmed", cid],
        })
    (state / "events.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n",
        encoding="utf-8",
    )


# ────────────────────────────────────────────────────────────


def test_backfill_diagnose_dry_run(temp_project_root, template_root):
    _seed(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    result = backfill_stage.run(
        project=project, global_config=cfg,
        dry_run=True,
    )

    diag = result["diagnose"]
    assert sorted(diag["charactersMissing"]) == ["ch-001", "ch-002"]
    assert sorted(diag["chaptersMissing"]) == ["ch-ep01", "ch-ep02", "ch-ep03"]
    assert ("ch-ep01", "node-hook") in diag["outlineNodesMissing"]
    assert ("ch-ep03", "node-ending") in diag["outlineNodesMissing"]
    assert sorted(diag["arcProgressMissing"]) == ["ch-001", "ch-002"]
    assert diag["foreshadowToClose"] == []

    # dry-run 不写 events，preview 应该非空
    assert result["dry_run"] is True
    assert result["appended"] == 0
    assert len(result["to_append_preview"]) >= 5  # 2 char_intro + ≥1 milestone + 2 arc

    # events.jsonl 没被改
    ev_text = (temp_project_root / "state" / "events.jsonl").read_text(encoding="utf-8")
    assert "character_introduced" not in ev_text
    assert "project_milestone" not in ev_text


def test_backfill_applies_and_replays(temp_project_root, template_root):
    _seed(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    result = backfill_stage.run(
        project=project, global_config=cfg,
        dry_run=False,
    )

    assert result["dry_run"] is False
    assert result["appended"] >= 5

    snap = result["snapshot"]
    # 2 个主角都被物化
    assert sorted(snap["characters"]) == ["ch-001", "ch-002"]
    # 3 章都被标记完成
    assert sorted(snap["completedChapterIds"]) == ["ch-ep01", "ch-ep02", "ch-ep03"]
    # 2 个 keyNode 都标记完成
    assert sorted(snap["completedOutlineNodeIds"]) == ["node-ending", "node-hook"]

    # current.json 实际落盘且字段在顶层（spec 契约）
    current = json.loads(
        (temp_project_root / "state" / "current.json").read_text(encoding="utf-8")
    )
    assert "ch-001" in (current.get("characters") or {})
    ch001 = current["characters"]["ch-001"]
    assert ch001.get("name") == "林晓"
    # 3.5：backfill 物化必须含完整 core + modules（与 A 路径 preparation 对齐）
    assert ch001.get("core", {}).get("roleInStory") == "protagonist"
    assert ch001.get("core", {}).get("age", {}).get("stage") == "teen"
    assert "personality" in (ch001.get("modules") or {})
    assert sorted(current.get("completedChapterIds") or []) == \
           ["ch-ep01", "ch-ep02", "ch-ep03"]
    assert sorted(current.get("completedOutlineNodeIds") or []) == \
           ["node-ending", "node-hook"]


def test_backfill_idempotent(temp_project_root, template_root):
    """连续跑两次 backfill，第二次应该 appended=0。"""
    _seed(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    r1 = backfill_stage.run(project=project, global_config=cfg, dry_run=False)
    assert r1["appended"] >= 5

    r2 = backfill_stage.run(project=project, global_config=cfg, dry_run=False)
    assert r2["appended"] == 0
    diag = r2["diagnose"]
    assert diag["charactersMissing"] == []
    assert diag["chaptersMissing"] == []
    assert diag["outlineNodesMissing"] == []
    assert diag["arcProgressMissing"] == []


def test_backfill_requires_chapters(temp_project_root, template_root):
    """chapters.json 缺失或空时报错。"""
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    with pytest.raises(StageError, match="chapters.json 缺失或空"):
        backfill_stage.run(project=project, global_config=cfg)


def test_backfill_unlocks_qa(temp_project_root, template_root):
    """关键集成：backfill 后，qa stage 应该至少把 0 分维度抬到非 0。"""
    _seed(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    backfill_stage.run(project=project, global_config=cfg, dry_run=False)

    # 让章节状态对 qa 来说 eligible（PERSISTED ⊆ {CONFIRMED, PERSISTED}）
    # 需要 ai-validation.json 让 style_consistency 也有得算
    drafts_dir = temp_project_root / "drafts"
    for cid in ["ch-ep01", "ch-ep02", "ch-ep03"]:
        d = drafts_dir / cid
        d.mkdir(parents=True, exist_ok=True)
        (d / "ai-validation.json").write_text(json.dumps({
            "id": f"gd-{cid}", "projectId": project.id, "stage": "ai-validation",
            "scope": {"chapterId": cid}, "pass": True,
            "score": {"overall": 0.83, "dimensions": {}, "rubricId": "style-fit"},
            "criticalCount": 0, "mustCount": 0, "shouldCount": 0, "niceCount": 0,
            "issues": [], "nextAction": "proceed",
            "createdAt": "2026-05-15T10:00:00Z",
        }, ensure_ascii=False), encoding="utf-8")

    from runtime.stages import qa as qa_stage
    gate = qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    # 结局节点完成 + 主角物化 → qa 应该过
    assert gate["pass"] is True, f"qa 未通过：notes={gate.get('notes')}"
    assert gate["criticalCount"] == 0
    dims = gate["score"]["dimensions"]
    # 关键 3 维都应该 >0
    assert dims["结局可达性闭合"] > 0
    assert dims["人物弧线落实"] > 0
    assert dims["全文事实一致"] > 0
