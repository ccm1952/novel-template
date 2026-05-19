# 该文件由 Cursor 自动生成
"""Smoke 测试：用 mock LLM 跑通 intake + preparation。

不联网，不调用真实 provider。验证：
1) BaseAgent prompt 拼装 + 模板替换无报错；
2) JSON 解析 / schema 校验链路联通；
3) 落盘文件结构正确；
4) events.jsonl 累积 + replay 可工作；
5) tier_map 默认回落正确。
"""
from __future__ import annotations

import json
from pathlib import Path

from runtime.agents import AgentContext
from runtime.agents.intake import IntakeAgent
from runtime.config import GlobalConfig, ProjectConfig, load_global_config
from runtime.events import append_event, materialize_current_snapshot, replay
from runtime.llm.tier_map import resolve_tier
from runtime.stages import intake as intake_stage
from runtime.validators import validate_against

# ─────────────────────────────────────────────────────────────


def _build_global_config(template_root: Path) -> GlobalConfig:
    return load_global_config(template_root=template_root)


def _build_project_config(project_root: Path, template_root: Path) -> ProjectConfig:
    # load_project 用 my-novels/<id>/ 约定；为了能加载 fixture 的临时 project，
    # 直接调用 load_project：它会去 (template_root / my-novels / id / project.json)
    # 但 fixture 的临时 project 不在 template_root 下，所以这里手动构造 ProjectConfig。
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"],
        title=raw["title"],
        language=raw["language"],
        project_root=project_root,
        raw=raw,
    )


# ─────────────────────────────────────────────────────────────


def test_global_config_loads(template_root: Path) -> None:
    cfg = _build_global_config(template_root)
    assert cfg.default_provider == "deepseek"
    assert cfg.providers["deepseek"].is_configured
    # 至少能识别 6 个 provider
    assert len(cfg.providers) == 6


def test_tier_map_resolves(template_root: Path) -> None:
    cfg = _build_global_config(template_root)
    target = resolve_tier(cfg, tier="medium", purpose="intake")
    assert target.provider.id == "deepseek"
    assert target.model == "deepseek-chat"


def test_intake_smoke(template_root: Path, temp_project_root: Path, mock_responses, mock_llm) -> None:
    cfg = _build_global_config(template_root)
    project = _build_project_config(temp_project_root, template_root)

    # 注入合规的 LLM 响应（必须能通过 StoryBrief schema）
    mock_responses.set(
        "intake",
        {
            "id": "brief-001",
            "projectId": project.id,
            "createdAt": "2026-05-15T00:00:00Z",
            "rawInput": "我想写一个关于校园里转学生融入新班级的故事。",
            "genre": "校园群像",
            "lengthCategory": "short",
            "language": "zh-CN",
            "premise": "一个内向的转学生在新班级里通过一次广播站值班逐渐找到属于自己的位置。",
            "themes": ["成长", "归属"],
        },
    )

    brief = intake_stage.run(
        project=project,
        global_config=cfg,
        llm=mock_llm,
        raw_input="我想写一个关于校园里转学生融入新班级的故事。",
    )

    assert brief["id"] == "brief-001"
    # 落盘
    out = project.project_root / "bible" / "story-brief.json"
    assert out.exists()
    payload = json.loads(out.read_text(encoding="utf-8"))
    errs = validate_against(payload, "StoryBrief", cfg.schemas_dir)
    assert errs == [], f"StoryBrief schema 校验失败：{errs}"

    # events.jsonl
    ev_path = project.project_root / "state" / "events.jsonl"
    assert ev_path.exists()
    lines = ev_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    ev = json.loads(lines[0])
    assert ev["kind"] == "bible_revision"
    assert ev["realIndex"] == 1


def test_events_replay_roundtrip(temp_project_root: Path) -> None:
    # 追加三条事件
    project_id = "p"
    append_event(temp_project_root, kind="bible_revision", project_id=project_id,
                 summary="a", story_time="INIT",
                 consequences=[{"op": "set", "path": "meta/projectStatus", "value": "PREPARATION"}])
    append_event(temp_project_root, kind="goal_changed", project_id=project_id,
                 summary="b", story_time="ch01-after",
                 consequences=[{"op": "set", "path": "characters/ch-001/goal", "value": "保送"}])
    append_event(temp_project_root, kind="character_attribute_change", project_id=project_id,
                 summary="c", story_time="ch02",
                 consequences=[{"op": "inc", "path": "characters/ch-001/age", "value": 1}])

    snap = replay(temp_project_root)
    assert snap["lastEventIndex"] == 3
    assert snap["meta"]["projectStatus"] == "PREPARATION"
    assert snap["characters"]["ch-001"]["goal"] == "保送"
    assert snap["characters"]["ch-001"]["age"] == 1

    # materialize 到 state/current.json
    snap2 = materialize_current_snapshot(temp_project_root)
    assert snap2 == snap
    out = temp_project_root / "state" / "current.json"
    assert out.exists()


def test_intake_agent_schema_repair(template_root: Path, temp_project_root: Path,
                                     mock_responses, mock_llm) -> None:
    """LLM 第一次输出不合规 → BaseAgent 自动重试一次。

    用 premise 过短（< 10 字符）作为不合规场景：StoryBrief.schema.json
    要求 premise minLength=10。
    """
    cfg = _build_global_config(template_root)
    project = _build_project_config(temp_project_root, template_root)

    # 第一次：premise 太短（仅 5 字），schema 校验必失败
    mock_responses.set("intake", {
        "id": "brief-001",
        "projectId": project.id,
        "createdAt": "2026-05-15T00:00:00Z",
        "genre": "校园群像",
        "lengthCategory": "short",
        "language": "zh-CN",
        "premise": "太短",
        "themes": ["成长"],
    })
    # 第二次：合规
    mock_responses.set("intake", {
        "id": "brief-001",
        "projectId": project.id,
        "createdAt": "2026-05-15T00:00:00Z",
        "genre": "校园群像",
        "lengthCategory": "short",
        "language": "zh-CN",
        "premise": "一个简单的校园故事，主角在一次合唱比赛中找到了自信。",
        "themes": ["成长"],
    })
    ctx = AgentContext(project=project, global_config=cfg, llm=mock_llm,
                       extra={"rawInput": "测试输入"})
    result = IntakeAgent(ctx).run()
    assert result.payload["themes"] == ["成长"]
    assert len(result.payload["premise"]) >= 10
