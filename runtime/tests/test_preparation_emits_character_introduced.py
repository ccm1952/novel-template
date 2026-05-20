# 该文件由 Cursor 自动生成
"""验证 preparation 阶段会为每个新建角色 append 一条 character_introduced 事件。

A 路径根治：让未来新项目跑完 prepare 后，snapshot.characters 直接由事件物化，
不再依赖 backfill-events 补救。

策略：
- monkeypatch CharacterDesignerAgent.run，绕过 LLM 调用，直接返回合规 payload；
- skip world / outline / style 三步（预种文件），只让 characters 真跑；
- 断言 events.jsonl 包含 N 条 character_introduced，且 replay 出来的 snapshot.characters
  含完整 core + modules 结构。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from runtime.agents import character_designer as char_mod
from runtime.agents._base import AgentResult
from runtime.config import ProjectConfig, load_global_config
from runtime.events import replay
from runtime.stages import preparation as prep_stage

# ─── fixtures ────────────────────────────────────────────────


def _build_project(project_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed_skipped_artifacts(project_root: Path) -> None:
    """预种 world / outline / style / story-brief，让 preparation 能跳过这三步。"""
    bible = project_root / "bible"
    bible.mkdir(parents=True, exist_ok=True)
    (bible / "story-brief.json").write_text(json.dumps({
        "id": "brief-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "rawInput": "校园故事",
        "genre": "校园群像", "lengthCategory": "short", "language": "zh-CN",
        "premise": "一个转学生通过广播站找到归属。",
        "themes": ["成长"],
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "world.json").write_text("{}", encoding="utf-8")
    (bible / "outline.json").write_text("{}", encoding="utf-8")
    (bible / "style.json").write_text("{}", encoding="utf-8")


def _make_character(cid: str, name: str, role: str) -> dict[str, Any]:
    """构造一个合规的 Character（嵌套 core + modules）。"""
    return {
        "id": cid,
        "projectId": "p",  # 落盘前 preparation 不强制；envelope 会覆盖
        "name": name,
        "createdAt": "2026-05-15T10:00:00Z",
        "core": {
            "roleInStory": role,
            "age": {"stage": "teen"},
            "shortDescription": f"{name} 的一句话标签",
            "values": ["成长"],
        },
        "modules": {
            "background": {"origin": "县城高中"},
            "personality": {"bigfive": {"O": 0.6}},
        },
        "tags": ["主角候选"],
    }


def _make_relationship(rid: str, from_id: str, to_id: str) -> dict[str, Any]:
    return {
        "id": rid,
        "from": from_id,
        "to": to_id,
        "label": "acquaintance",
        "metrics": {"trust": 0.1, "affection": 0.0, "respect": 0.1,
                    "dependency": 0.0, "rivalry": 0.0, "intimacy": 0.0},
        "createdAt": "2026-05-15T10:00:00Z",
    }


# ─── 主测试 ──────────────────────────────────────────────────


def test_preparation_emits_character_introduced_per_character(
    temp_project_root: Path, template_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """跑 preparation（skip 三步，只跑 characters）后，每个角色都应有一条 character_introduced。"""
    cfg = load_global_config(template_root=template_root)
    _seed_skipped_artifacts(temp_project_root)
    project = _build_project(temp_project_root)

    # 准备 mock CharacterDesigner 输出：2 角色 + 1 关系
    characters = [
        _make_character("ch-lin-xiao", "林晓", "protagonist"),
        _make_character("ch-chen-zhou", "陈舟", "deuteragonist"),
    ]
    relationships = [_make_relationship("rel-001", "ch-lin-xiao", "ch-chen-zhou")]

    # 绕过 LLM：直接让 Agent.run() 返回合规 payload
    def _fake_run(self):
        return AgentResult(
            payload={"characters": characters, "relationships": relationships},
            raw_content="{}", model="mock", usage_total_tokens=0,
        )
    monkeypatch.setattr(char_mod.CharacterDesignerAgent, "run", _fake_run)

    # 跑 preparation：world/outline/style 走 skip 用预种文件
    prep_stage.run(
        project=project, global_config=cfg, llm=None,  # type: ignore[arg-type]
        skip_steps=["world", "outline", "style"],
    )

    # 验证：bible/characters/<id>.json 落盘
    char_dir = project.project_root / "bible" / "characters"
    for c in characters:
        assert (char_dir / f"{c['id']}.json").exists(), f"缺少 {c['id']}.json"

    # 验证：events.jsonl 包含 N 条 character_introduced（每角色 1 条），
    # 且 sourceRefs.characterId 命中
    events_path = project.project_root / "state" / "events.jsonl"
    assert events_path.exists()
    events = [json.loads(ln) for ln in events_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    intro_events = [e for e in events if e.get("kind") == "character_introduced"]
    assert len(intro_events) == len(characters), \
        f"应有 {len(characters)} 条 character_introduced，实际 {len(intro_events)}：" \
        f"{[e.get('kind') for e in events]}"
    intro_ids = {(e.get("sourceRefs") or {}).get("characterId") for e in intro_events}
    assert intro_ids == {c["id"] for c in characters}

    # 验证：每条事件 agentId / participants / tags 都对
    for ev in intro_events:
        cid = (ev.get("sourceRefs") or {}).get("characterId")
        assert (ev.get("sourceRefs") or {}).get("agentId") == "character-designer"
        assert ev.get("participants") == [cid]
        assert "character_introduced" in (ev.get("tags") or [])

    # 验证：replay 出来的 snapshot.characters 含完整 core + modules（D1 决策）
    snap = replay(project.project_root)
    chars_snap = snap.get("characters") or {}
    for c in characters:
        cid = c["id"]
        assert cid in chars_snap, f"snapshot.characters 缺 {cid}"
        node = chars_snap[cid]
        assert node.get("name") == c["name"]
        assert node.get("core", {}).get("roleInStory") == c["core"]["roleInStory"]
        assert node.get("core", {}).get("age", {}).get("stage") == "teen"
        # modules 完整保留（不只是平铺 personality）
        assert "personality" in (node.get("modules") or {}), \
            f"snapshot.characters/{cid}.modules.personality 缺失（D1 要求完整 core+modules）"
        assert node["modules"]["personality"].get("bigfive", {}).get("O") == 0.6


def test_preparation_skip_characters_does_not_emit_character_introduced(
    temp_project_root: Path, template_root: Path,
) -> None:
    """E1：skip 加载已有 character 文件时不发 character_introduced（避免重复）。"""
    cfg = load_global_config(template_root=template_root)
    _seed_skipped_artifacts(temp_project_root)
    project = _build_project(temp_project_root)

    # 预种已有 character 文件
    char_dir = project.project_root / "bible" / "characters"
    char_dir.mkdir(parents=True, exist_ok=True)
    (char_dir / "ch-existing.json").write_text(json.dumps(
        _make_character("ch-existing", "已有角色", "protagonist"),
        ensure_ascii=False), encoding="utf-8")
    (project.project_root / "bible" / "relationships.json").write_text(
        json.dumps({"items": []}, ensure_ascii=False), encoding="utf-8")

    # 全部 skip，不会触发 LLM；characters 走 _load_characters
    prep_stage.run(
        project=project, global_config=cfg, llm=None,  # type: ignore[arg-type]
        skip_steps=["world", "characters", "outline", "style"],
    )

    events_path = project.project_root / "state" / "events.jsonl"
    if not events_path.exists():
        return  # 全 skip → 没有事件，符合预期
    events = [json.loads(ln) for ln in events_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    intro = [e for e in events if e.get("kind") == "character_introduced"]
    assert intro == [], f"skip characters 时不应该发 character_introduced：{intro}"
