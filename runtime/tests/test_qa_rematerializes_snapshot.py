# 该文件由 Cursor 自动生成
"""qa stage 入口处 re-materialize WorldSnapshot 的回归测试。

背景（002 全新项目端到端验证发现的 bug）：
  - review accept / persist 等 stage append 事件后不会同步重写 state/current.json。
  - 老版本 qa.py 直接读 state/current.json，遇到上游 append 过事件但 current.json 没更新的情况，
    会判断 ending_closure 失败、completedChapterIds 缺失，最后误报 critical issue。
  - 002 端到端验证里，手动跑一次 `novel-cli snapshot 002` 后 qa 才正确通过——这是 workaround。

修复（A 路径根治的一部分）：
  - qa.py:run() 入口调 materialize_current_snapshot(project_root)，保证读到的 snapshot 是事件流的真实重放。

本测试构造：
  - current.json 故意写成「滞后版本」（completedOutlineNodeIds 缺 node-007-ending）。
  - events.jsonl 含一条 chapter_confirmed 把 ending node 加进 completedOutlineNodeIds。
  - 运行 qa.run() → 断言：
    1) current.json 已经被刷新到包含 ending node。
    2) gate["pass"] is True（结局闭合判定用的是新 snapshot，不是滞后的）。
"""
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


def _seed_stale_snapshot_project(project_root: Path) -> None:
    """种一份「current.json 滞后但 events.jsonl 已含 ending」的项目。"""
    bible = project_root / "bible"
    state = project_root / "state"
    chapters_dir = project_root / "chapters"
    drafts_dir = project_root / "drafts"
    for d in (bible / "characters", bible / "relationships", state, chapters_dir, drafts_dir):
        d.mkdir(parents=True, exist_ok=True)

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

    (bible / "characters" / "ch-001.json").write_text(json.dumps({
        "id": "ch-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓", "ageStage": "teen", "role": "protagonist",
        "personality": {"core": "内向"},
        "voice": {"register": "neutral", "verbosity": "concise"},
        "goals": [{"id": "goal-belong", "kind": "long_term", "description": "找到归属感"}],
    }, ensure_ascii=False), encoding="utf-8")

    # current.json：故意写「滞后版本」，缺 ending node、缺 ch-ep03
    (state / "current.json").write_text(json.dumps({
        "id": "snap-stale", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "characters": {"ch-001": {"name": "林晓"}},
        "world": {"openHooks": []},
        # ↓ 故意只写 hook，没写 ending（events.jsonl 里有）
        "completedOutlineNodeIds": ["node-001-hook"],
        # ↓ 故意只写 2 章，没写 ch-ep03（events.jsonl 里有）
        "completedChapterIds": ["ch-ep01", "ch-ep02"],
        "lastEventIndex": 1,
    }, ensure_ascii=False), encoding="utf-8")

    # events.jsonl：真实事件流——包含把 ending node + ch-ep03 加进 snapshot 的事件
    events = [
        {"id": "00000000-0000-4000-8000-000000000001",
         "projectId": project_root.name, "kind": "character_attribute_change",
         "createdAt": "2026-05-15T10:00:00Z", "storyTime": "2024-03-01T10:00:00",
         "realIndex": 1, "summary": "林晓状态变化",
         "consequences": [{"op": "set", "path": "characters/ch-001/mood", "value": "确定"}],
         "sourceRefs": {"characterId": "ch-001"}},
        # ch-ep01 confirmed：补 hook（current.json 已有；幂等不变）
        {"id": "00000000-0000-4000-8000-000000000002",
         "projectId": project_root.name, "kind": "chapter_confirmed",
         "createdAt": "2026-05-15T10:10:00Z", "storyTime": "2024-03-01T11:00:00",
         "realIndex": 2, "summary": "ch-ep01 confirmed",
         "consequences": [
             {"op": "add", "path": "completedChapterIds", "value": "ch-ep01"},
             {"op": "add", "path": "completedOutlineNodeIds", "value": "node-001-hook"},
         ],
         "sourceRefs": {"chapterId": "ch-ep01"}},
        {"id": "00000000-0000-4000-8000-000000000003",
         "projectId": project_root.name, "kind": "chapter_confirmed",
         "createdAt": "2026-05-15T10:20:00Z", "storyTime": "2024-03-02T10:00:00",
         "realIndex": 3, "summary": "ch-ep02 confirmed",
         "consequences": [
             {"op": "add", "path": "completedChapterIds", "value": "ch-ep02"},
         ],
         "sourceRefs": {"chapterId": "ch-ep02"}},
        # ★ ch-ep03 confirmed：本测试的关键 —— current.json 没写、events.jsonl 写了
        {"id": "00000000-0000-4000-8000-000000000004",
         "projectId": project_root.name, "kind": "chapter_confirmed",
         "createdAt": "2026-05-15T10:30:00Z", "storyTime": "2024-03-03T10:00:00",
         "realIndex": 4, "summary": "ch-ep03 confirmed（结局章）",
         "consequences": [
             {"op": "add", "path": "completedChapterIds", "value": "ch-ep03"},
             {"op": "add", "path": "completedOutlineNodeIds", "value": "node-007-ending"},
         ],
         "sourceRefs": {"chapterId": "ch-ep03"}},
    ]
    (state / "events.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n",
        encoding="utf-8",
    )

    (chapters_dir / "chapters.json").write_text(json.dumps([
        {"id": f"ch-ep0{i}", "projectId": project_root.name,
         "index": i, "title": f"第{i}章", "status": "CONFIRMED",
         "summary": "test", "actPosition": "rising_action"}
        for i in range(1, 4)
    ], ensure_ascii=False), encoding="utf-8")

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


def test_qa_rematerializes_stale_current_snapshot(temp_project_root, template_root):
    """qa.run() 入口应该 re-materialize current.json；否则用滞后版本会误报。"""
    _seed_stale_snapshot_project(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    # 跑前：current.json 是「滞后版本」（不含 ending node、缺 ch-ep03）
    snap_before = json.loads(
        (temp_project_root / "state" / "current.json").read_text(encoding="utf-8"),
    )
    assert "node-007-ending" not in snap_before.get("completedOutlineNodeIds", [])
    assert "ch-ep03" not in snap_before.get("completedChapterIds", [])

    gate = qa_stage.run(project=project, global_config=cfg, llm=None, force=False)

    # 1) current.json 已被 qa 入口 re-materialize 到包含 ending node + ch-ep03
    snap_after = json.loads(
        (temp_project_root / "state" / "current.json").read_text(encoding="utf-8"),
    )
    assert "node-007-ending" in snap_after.get("completedOutlineNodeIds", []), (
        "qa 入口没有 re-materialize WorldSnapshot —— current.json 还是滞后版本"
    )
    assert "ch-ep03" in snap_after.get("completedChapterIds", [])

    # 2) qa 用的是刷新后的 snapshot，所以结局闭合通过、整体 pass
    assert gate["pass"] is True, (
        f"qa 没用上刷新后的 snapshot 反而误判 fail。dimensions={gate['score']['dimensions']}"
    )
    assert gate["criticalCount"] == 0
    # 结局闭合维度应该满分（ending node 已 completed）
    assert gate["score"]["dimensions"]["结局可达性闭合"] >= 0.99
