# 该文件由 Cursor 自动生成
"""Phase 3 — deliver stage 测试（4 个交付产物 + 前置校验）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.errors import StageError
from runtime.stages import deliver as deliver_stage


def _build_project(project_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed_for_deliver(project_root: Path, *, qa_pass: bool = True) -> None:
    """种最小数据集：3 个 PERSISTED 章节 + bible + manuscript + qa/final-qa.json。"""
    bible = project_root / "bible"
    chars_dir = bible / "characters"
    rels_dir = bible / "relationships"
    state = project_root / "state"
    chapters_dir = project_root / "chapters"
    manuscript_dir = project_root / "manuscript"
    for d in (chars_dir, rels_dir, state, chapters_dir, manuscript_dir):
        d.mkdir(parents=True, exist_ok=True)

    # bible/characters
    (chars_dir / "ch-001.json").write_text(json.dumps({
        "id": "ch-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓", "ageStage": "teen", "role": "protagonist",
        "background": "高二转学生",
        "personality": {"core": "内向", "tags": ["敏感"]},
        "voice": {"register": "neutral", "verbosity": "concise", "sample": "嗯。"},
        "goals": [
            {"id": "goal-belong", "kind": "long_term", "description": "找到归属感"},
        ],
    }, ensure_ascii=False), encoding="utf-8")
    (chars_dir / "ch-002.json").write_text(json.dumps({
        "id": "ch-002", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "陈舟", "ageStage": "teen", "role": "deuteragonist",
        "personality": {"core": "沉默", "tags": ["细心"]},
    }, ensure_ascii=False), encoding="utf-8")

    # bible/relationships
    (rels_dir / "rel-001.json").write_text(json.dumps({
        "id": "rel-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "aCharacterId": "ch-001", "bCharacterId": "ch-002",
        "label": "同班同学", "stage": "acquaintance",
        "trust": 0.3, "affinity": 0.4,
        "history": [
            {"storyTime": "2024-03-01", "note": "第一次接触"},
        ],
    }, ensure_ascii=False), encoding="utf-8")

    # bible/outline + style 给 project metadata 一些来源
    (bible / "outline.json").write_text(json.dumps({
        "id": "outline-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "structure": "single_act", "acts": [], "nodes": [],
        "ending": {
            "nodeId": "node-end-01", "summary": "结局",
            "characterEndStates": [
                {"characterId": "ch-001", "endState": "成长"},
            ],
        },
    }, ensure_ascii=False), encoding="utf-8")

    # state/current.json
    (state / "current.json").write_text(json.dumps({
        "id": "snap-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "characters": {
            "ch-001": {"name": "林晓", "ageStage": "teen", "mood": "确定"},
            "ch-002": {"name": "陈舟", "ageStage": "teen"},
        },
        "world": {"openHooks": []},
        "completedOutlineNodeIds": ["node-end-01"],
        "completedChapterIds": ["ch-ep01", "ch-ep02", "ch-ep03"],
        "relationships": {"rel-001": {"label": "朋友", "stage": "friendship"}},
    }, ensure_ascii=False), encoding="utf-8")

    # state/events.jsonl：含 1 条 relationship_label_change + 1 条 character_attribute_change
    events = [
        {"id": "00000000-0000-4000-8000-000000000001", "projectId": project_root.name,
         "kind": "relationship_label_change", "createdAt": "2026-05-15T10:00:00Z",
         "storyTime": "2024-03-15T18:00:00", "realIndex": 1,
         "summary": "ch-001 与 ch-002 关系从同班同学升级到朋友",
         "consequences": [{"op": "set", "path": "relationships/rel-001/label", "value": "朋友"}],
         "sourceRefs": {"chapterId": "ch-ep02", "relationshipId": "rel-001"}},
        {"id": "00000000-0000-4000-8000-000000000002", "projectId": project_root.name,
         "kind": "character_attribute_change", "createdAt": "2026-05-15T10:00:00Z",
         "storyTime": "2024-06-06T17:30:00", "realIndex": 2,
         "summary": "林晓在结局拍下了那块黑板的照片",
         "consequences": [{"op": "set", "path": "characters/ch-001/mood", "value": "确定"}],
         "sourceRefs": {"chapterId": "ch-ep03", "characterId": "ch-001"}},
    ]
    (state / "events.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n",
        encoding="utf-8",
    )

    # chapters.json：3 章都 PERSISTED
    (chapters_dir / "chapters.json").write_text(json.dumps([
        {"id": f"ch-ep0{i}", "projectId": project_root.name,
         "index": i, "title": f"第{i}章 · 标题{i}", "status": "PERSISTED",
         "summary": f"第{i}章梗概", "actPosition": "rising_action"}
        for i in range(1, 4)
    ], ensure_ascii=False), encoding="utf-8")

    # manuscript/<ch>.md + meta.json
    for i in range(1, 4):
        cid = f"ch-ep0{i}"
        body = f"第{i}章的正文 abc。" * 5
        (manuscript_dir / f"{cid}.md").write_text(
            f"---\nchapterId: {cid}\ntitle: 第{i}章 · 标题{i}\n---\n\n"
            f"# 第{i}章 · 标题{i}\n\n{body}\n",
            encoding="utf-8",
        )
        (manuscript_dir / f"{cid}.meta.json").write_text(
            json.dumps({"chapterId": cid, "wordCount": 100 * i}, ensure_ascii=False),
            encoding="utf-8",
        )

    # qa/final-qa.json（pass=True 或 False）
    qa_dir = project_root / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    (qa_dir / "final-qa.json").write_text(json.dumps({
        "id": "gd-qa-test", "projectId": project_root.name,
        "stage": "qa", "pass": qa_pass,
        "score": {"overall": 0.85 if qa_pass else 0.60, "dimensions": {}, "rubricId": "final-qa"},
        "criticalCount": 0, "mustCount": 0, "shouldCount": 0, "niceCount": 0,
        "issues": [], "nextAction": "proceed" if qa_pass else "retry_same_stage",
        "createdAt": "2026-05-15T10:00:00Z",
    }, ensure_ascii=False), encoding="utf-8")


# ────────────────────────────────────────────────────────────


def test_deliver_full_artifacts(temp_project_root, template_root):
    _seed_for_deliver(temp_project_root, qa_pass=True)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    result = deliver_stage.run(project=project, global_config=cfg, force=False)

    assert result["chapter_count"] == 3
    assert result["word_count"] == 100 + 200 + 300
    assert result["qa_passed"] is True
    assert set(result["files"].keys()) == {
        "story.md", "character-sheet.md", "timeline.md", "relationship-graph.md",
    }

    delivery_dir = temp_project_root / "delivery"

    # story.md：拼接了 3 章 + 章节目录
    story = (delivery_dir / "story.md").read_text(encoding="utf-8")
    assert "## 章节目录" in story
    assert "第 1 章" in story and "第 2 章" in story and "第 3 章" in story
    assert "标题1" in story and "标题3" in story
    # frontmatter 应该被剥掉了
    assert "chapterId: ch-ep01" not in story

    # character-sheet.md：含两个角色
    sheet = (delivery_dir / "character-sheet.md").read_text(encoding="utf-8")
    assert "林晓" in sheet and "ch-001" in sheet
    assert "陈舟" in sheet and "ch-002" in sheet
    assert "找到归属感" in sheet
    assert "故事终态" in sheet  # snapshot.characters

    # timeline.md：含两条故事内事件
    timeline = (delivery_dir / "timeline.md").read_text(encoding="utf-8")
    assert "relationship_label_change" in timeline
    assert "character_attribute_change" in timeline
    assert "2024-03-15T18:00:00" in timeline
    assert "ch-001" in timeline

    # relationship-graph.md：含 mermaid 节点 + 关系事件
    graph = (delivery_dir / "relationship-graph.md").read_text(encoding="utf-8")
    assert "```mermaid" in graph
    assert "ch_001" in graph and "ch_002" in graph  # _mid 转码
    assert "林晓 ↔ 陈舟" in graph or "陈舟 ↔ 林晓" in graph
    assert "朋友" in graph  # snapshot 最新 label

    # 事件已落
    ev_text = (temp_project_root / "state" / "events.jsonl").read_text(encoding="utf-8")
    assert "Delivery 完成" in ev_text


def test_deliver_blocked_by_unpersisted_chapter(temp_project_root, template_root):
    _seed_for_deliver(temp_project_root, qa_pass=True)
    # 把一个章节状态改成 CONFIRMED（未 PERSISTED）
    chs_path = temp_project_root / "chapters" / "chapters.json"
    d = json.loads(chs_path.read_text(encoding="utf-8"))
    d[0]["status"] = "CONFIRMED"
    chs_path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    with pytest.raises(StageError, match="尚未 PERSISTED"):
        deliver_stage.run(project=project, global_config=cfg, force=False)


def test_deliver_blocked_by_qa_fail(temp_project_root, template_root):
    _seed_for_deliver(temp_project_root, qa_pass=False)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    with pytest.raises(StageError, match="qa 未通过"):
        deliver_stage.run(project=project, global_config=cfg, force=False)


def test_deliver_skip_qa_check(temp_project_root, template_root):
    """qa 未通过但加 --skip-qa-check 强制交付。"""
    _seed_for_deliver(temp_project_root, qa_pass=False)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    result = deliver_stage.run(
        project=project, global_config=cfg, force=False, skip_qa_check=True,
    )
    assert result["qa_passed"] is False
    assert (temp_project_root / "delivery" / "story.md").exists()


def test_deliver_force_overwrite(temp_project_root, template_root):
    """已存在 delivery/*.md 时，未 --force 应该报错。"""
    _seed_for_deliver(temp_project_root, qa_pass=True)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    deliver_stage.run(project=project, global_config=cfg, force=False)

    with pytest.raises(StageError, match="已存在"):
        deliver_stage.run(project=project, global_config=cfg, force=False)

    # 加 --force 通过
    deliver_stage.run(project=project, global_config=cfg, force=True)


def test_deliver_blocked_when_no_qa_run(temp_project_root, template_root):
    _seed_for_deliver(temp_project_root, qa_pass=True)
    # 删掉 final-qa.json，模拟未跑过 qa
    (temp_project_root / "qa" / "final-qa.json").unlink()

    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)
    with pytest.raises(StageError, match="未找到 qa/final-qa.json"):
        deliver_stage.run(project=project, global_config=cfg, force=False)
