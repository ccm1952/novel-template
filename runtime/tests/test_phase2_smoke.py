# 该文件由 Cursor 自动生成
"""Phase 2 端到端 smoke：mock LLM 跿通 chapter_split → beats → drafting → ai_validation → review accept → persist。

不联网；验证：
1) 各 stage 落盘文件结构 + schema 校验通过；
2) 章节状态机全链路：PLANNED → BEATS_AWAITING_HUMAN → BEATS_READY → DRAFTING_DONE → AI_VALIDATED → CONFIRMED → PERSISTED；
3) events.jsonl 累积关键事件（包含 chapter_confirmed）；
4) manuscript/ 产物完备（md / meta / INDEX）。

注：scene-writer / continuity-checker / style-auditor 等 agent 的产出全由 mock_responses 注入。
"""
from __future__ import annotations

import json
from pathlib import Path

from runtime.config import ProjectConfig, load_global_config
from runtime.stages import _chapter_state as cs
from runtime.stages import ai_validation as ai_stage
from runtime.stages import beat_planning as beat_stage
from runtime.stages import chapter_split as split_stage
from runtime.stages import drafting as draft_stage
from runtime.stages import persist as persist_stage
from runtime.stages import beat_review as beat_review_stage
from runtime.stages import review as review_stage

# ─── fixtures：构造 Phase 1 已经跑完的最小项目 ──────────────────


def _build_project(project_root: Path, template_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed_phase1_artifacts(project_root: Path) -> None:
    """伪造 chapter_split 之前需要的 Phase 1 产物（intake / preparation 已跑过）。

    - bible/world.json    world 设定
    - bible/style.json    StyleProfile
    - bible/characters/   ch-001.json
    - bible/outline.json  含 1 个 plot point
    - bible/story-brief.json
    - state/current.json  最小 WorldSnapshot
    """
    bible = project_root / "bible"
    chars_dir = bible / "characters"
    chars_dir.mkdir(parents=True, exist_ok=True)
    (bible / "world.json").write_text(json.dumps({
        "id": "world-001",
        "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "places": [{"id": "loc-classroom", "name": "高二3班教室", "description": "新班级"}],
        "timeline": [],
        "rules": [],
        "factions": [],
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "style.json").write_text(json.dumps({
        "id": "sp-001",
        "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "校园清新",
        "dialogueRatio": {"min": 0.3, "target": 0.4, "max": 0.5},
        "metaphorDensity": 0.4,
        "loanedVocab": [],
        "preferredDevices": ["比喻", "拟人"],
        "lyricismLevel": 0.6,
        "rhythmProfile": "steady",
    }, ensure_ascii=False), encoding="utf-8")
    (chars_dir / "ch-001.json").write_text(json.dumps({
        "id": "ch-001",
        "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓",
        "ageStage": "teen",
        "background": "高二转学生",
        "personality": {"core": "内向", "tags": ["敏感"]},
        "voice": {"register": "neutral", "verbosity": "concise", "sample": "嗯。"},
        "goals": [{"id": "goal-belong", "kind": "long_term", "description": "找到归属感"}],
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "outline.json").write_text(json.dumps({
        "id": "outline-001",
        "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "structureType": "single_act",
        "totalChaptersEstimate": 1,
        "acts": [{
            "id": "act-1", "title": "第一幕", "positionPercent": 0,
            "purpose": "建立", "outlineNodeIds": ["node-1"],
        }],
        "plotPoints": [{
            "id": "node-1", "title": "转学第一天", "summary": "林晓入学",
            "actId": "act-1", "actPosition": "start",
            "storyTime": "2010-09-01T07:00:00",
            "participantIds": ["ch-001"], "settingIds": ["loc-classroom"],
            "keyNode": True,
        }],
        # 3.4：fixture 只有 1 章，把 node-1 同时当成 ending node，让 review accept
        # 触发结局章弧线终态事件发射；smoke 端到端覆盖 _emit_arc_events_if_ending。
        "ending": {
            "nodeId": "node-1",
            "tone": "open",
            "characterEndStates": [
                {
                    "characterId": "ch-001",
                    "endState": "林晓在新校园找到归属感，与同伴建立联系。",
                    "primaryGoalStatus": "achieved",
                    "wealthLevel": 30,
                },
            ],
        },
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "story-brief.json").write_text(json.dumps({
        "id": "brief-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "rawInput": "校园故事",
        "genre": "校园群像", "lengthCategory": "short", "language": "zh-CN",
        "premise": "一个转学生通过广播站找到归属。",
        "themes": ["成长"],
    }, ensure_ascii=False), encoding="utf-8")
    (project_root / "state").mkdir(parents=True, exist_ok=True)
    (project_root / "state" / "current.json").write_text(json.dumps({
        "id": "snap-init", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "lastEventIndex": 0, "branch": "main",
        "meta": {"projectStatus": "PREPARATION"},
        "characters": {"ch-001": {"name": "林晓", "ageStage": "teen"}},
        "relationships": {},
        "outline": {
            "completedChapterIds": [], "currentChapterId": None,
            "currentBeatId": None, "keyNodeProgress": {},
        },
    }, ensure_ascii=False), encoding="utf-8")


# ─── 端到端 smoke ─────────────────────────────────────────────


def test_phase2_full_chain_state_machine(
    temp_project_root: Path, template_root: Path, mock_responses, mock_llm,
) -> None:
    """全链路：split → beats → drafting → validate → review accept → persist。

    每一步过后检查 chapter.status 推进 + 产物落地。
    """
    cfg = load_global_config(template_root=template_root)
    _seed_phase1_artifacts(temp_project_root)
    project = _build_project(temp_project_root, template_root)

    # ── 2.A: chapter_split ─────────────────────────────────────
    chapter_mock = {"chapters": [{
        "id": "ch-ep01",
        "projectId": project.id,
        "index": 1,
        "title": "转学第一天",
        "summary": "林晓转学到县一中，开学第一天的孤独与希望。",
        "storyTimeStart": "2010-09-01T07:00:00",
        "storyTimeEnd": "2010-09-01T18:00:00",
        "participantIds": ["ch-001"],
        "outlineNodeIds": ["node-1"],
        "actId": "act-1", "actPosition": "setup",
        "status": "PLANNED",
        "createdAt": "2026-05-15T10:00:00Z",
    }]}
    # set 两份，兜住 BaseAgent 的 self-correction retry（schema 失败时会再调一次 chat）
    mock_responses.set("chapter-splitter", chapter_mock)
    mock_responses.set("chapter-splitter", chapter_mock)
    chapters = split_stage.run(project=project, global_config=cfg, llm=mock_llm)
    assert len(chapters) == 1
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "PLANNED"

    # ── 2.B: beat_planning ────────────────────────────────────
    beats_mock = {"beats": [
        _make_beat("ch-ep01", 1, "走进新班级", 250),
        _make_beat("ch-ep01", 2, "陈宇邀约", 250),
    ]}
    mock_responses.set("beat-planner", beats_mock)
    mock_responses.set("beat-planner", beats_mock)  # 兜住 retry
    beats = beat_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(beats) == 2
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "BEATS_AWAITING_HUMAN"
    assert (project.project_root / "beats" / "ch-ep01.json").exists()

    beat_review_stage.run_accept(
        project=project, global_config=cfg, chapter_id="ch-ep01", author="tester",
    )
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "BEATS_READY"

    # ── 2.C: drafting ─────────────────────────────────────────
    mock_responses.set("scene-writer", _make_scene_payload(
        "scene-ep01-01", "ch-ep01", "beat-ch-ep01-01",
        body="林晓走进高二3班教室，所有目光都集中在她身上。她攥紧书包带子，"
             "低头快步走到最后一排靠窗的空位。"
             "教室里弥漫着新课本的油墨味。同学们都在小声交谈，"
             "没有人来跟她打招呼。她从书包里抽出崭新的课本，"
             "封面光滑反光。窗外阳光斜斜地照进来，"
             "在桌面上投下一道明亮的矩形。" * 4,
        word_count=320,
    ))
    mock_responses.set("scene-writer", _make_scene_payload(
        "scene-ep01-02", "ch-ep01", "beat-ch-ep01-02",
        body='“你是林晓吗？”一个清朗的声音响起。' * 3
             + "林晓抬头，看到一个穿校服外套的男生。"
             '“我叫陈宇，广播站的。”他笑着说，' * 3
             + "把蓝色文件夹放在她桌上。"
             '“你声音条件挺好的，要不来广播站试试？”'
             + "林晓愣了一下，心里却隐隐有一丝期待。" * 3,
        word_count=300,
    ))
    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 2
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "DRAFTING_DONE"
    for d in drafts:
        assert (project.project_root / "drafts" / "ch-ep01" / f"{d['id']}.json").exists()

    # ── 2.D: ai_validation（注入"干净"continuity + style，让 gate 通过）─
    mock_responses.set("continuity-checker", {"issues": []})
    mock_responses.set("continuity-checker", {"issues": []})
    mock_responses.set("style-auditor", _make_style_payload("scene-ep01-01"))
    mock_responses.set("style-auditor", _make_style_payload("scene-ep01-02"))
    gate = ai_stage.run(
        project=project, global_config=cfg, llm=mock_llm,
        chapter_id="ch-ep01",
    )
    assert gate["pass"] is True, f"Gate 未通过：{gate.get('rationale')}"
    assert gate["nextAction"] == "proceed"
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "AI_VALIDATED"
    assert (project.project_root / "drafts" / "ch-ep01" / "ai-validation.json").exists()

    # ── 2.E: review（stop + resume，模拟人工选 accept）────────
    review_stage.run_stop(
        project=project, global_config=cfg, chapter_id="ch-ep01",
    )
    form_path = project.project_root / "reviews" / "ch-ep01" / "review-form.md"
    assert form_path.exists()
    # 默认 review-form.md 第一行 accept 已是选中态（行首 [x]），可直接 resume
    review_result = review_stage.run_resume(
        project=project, global_config=cfg, chapter_id="ch-ep01", author="tester",
    )
    assert review_result["kind"] == "accept"
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "CONFIRMED"
    assert "confirmedAt" in ch
    assert ch.get("reviewSessionId", "").startswith("rs-ep01-")

    # ── 2.G: persist → manuscript/ ─────────────────────────────
    pr = persist_stage.run(
        project=project, global_config=cfg, chapter_id="ch-ep01",
    )
    assert pr["md_path"].exists()
    assert pr["meta_path"].exists()
    assert pr["scene_count"] == 2
    md = pr["md_path"].read_text(encoding="utf-8")
    assert "转学第一天" in md
    assert "陈宇" in md
    assert "◆ ◆ ◆" in md  # 两场之间的分隔符
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "PERSISTED"
    assert "persistedAt" in ch

    # ── 事件链路完整性 ────────────────────────────────────────
    events_path = project.project_root / "state" / "events.jsonl"
    assert events_path.exists()
    events = [json.loads(ln) for ln in events_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    kinds = [e["kind"] for e in events]
    # 必须包含人工确认事件
    assert "chapter_confirmed" in kinds, f"events 缺 chapter_confirmed：{kinds}"

    # A 路径根治：chapter_confirmed 必须带 consequences（顶层 path），让跨章 skill 不靠 backfill 兜底
    cc_events = [e for e in events if e["kind"] == "chapter_confirmed"]
    assert cc_events, "缺 chapter_confirmed"
    cc = cc_events[-1]
    add_ops = [(c.get("path"), c.get("value")) for c in (cc.get("consequences") or []) if c.get("op") == "add"]
    assert ("completedChapterIds", "ch-ep01") in add_ops, f"chapter_confirmed.consequences 缺 completedChapterIds add：{add_ops}"
    assert ("completedOutlineNodeIds", "node-1") in add_ops, f"chapter_confirmed.consequences 缺 completedOutlineNodeIds add：{add_ops}"
    assert cc.get("storyTime") == "2010-09-01T18:00:00", f"chapter_confirmed.storyTime 应为 chapter.storyTimeEnd：{cc.get('storyTime')}"
    assert "ch-001" in (cc.get("participants") or []), f"chapter_confirmed.participants 缺 ch-001：{cc.get('participants')}"
    assert "milestone" in (cc.get("tags") or []), f"chapter_confirmed.tags 缺 milestone：{cc.get('tags')}"

    # A 路径根治 3.3：drafting 应该发 scene_confirmed（不再是 bible_revision），
    # 每个 scene 一条，consequences 来自 SceneDraft.exitState 物化。
    sc_events = [e for e in events if e["kind"] == "scene_confirmed"]
    assert len(sc_events) == 2, f"应有 2 条 scene_confirmed（每个 scene 一条），实际：{len(sc_events)}"
    # 旧逻辑发的 bible_revision 已经被 scene_confirmed 替换，drafting 阶段不再发 bible_revision
    drafting_bible_rev = [
        e for e in events
        if e["kind"] == "bible_revision"
        and (e.get("sourceRefs") or {}).get("stageId") == "drafting"
    ]
    assert not drafting_bible_rev, f"drafting 阶段不该再发 bible_revision：{drafting_bible_rev}"
    # 每条 scene_confirmed 字段齐全
    for sc in sc_events:
        srefs = sc.get("sourceRefs") or {}
        assert srefs.get("chapterId") == "ch-ep01"
        assert srefs.get("sceneId", "").startswith("scene-ep01-")
        assert srefs.get("beatId", "").startswith("beat-ch-ep01-")
        assert srefs.get("draftVersion") == 1
        assert srefs.get("agentId") == "scene-writer"
        assert srefs.get("stageId") == "drafting"
        assert sc.get("location") == "loc-classroom"
        assert "ch-001" in (sc.get("participants") or [])
        # exitState.characterEmotions[ch-001].mood → merge 到 characters/ch-001/core/emotionalState
        emo_cons = [
            c for c in (sc.get("consequences") or [])
            if c.get("op") == "merge"
            and c.get("path") == "characters/ch-001/core/emotionalState"
        ]
        assert emo_cons, f"scene_confirmed 缺 emotion consequence：{sc.get('consequences')}"
        assert emo_cons[0]["value"].get("mood") == "紧张"

    # 3.4：结局章 accept 后必须 emit character_attribute_change 弧线终态事件，
    # 让 qa.check_arc_progress_global 直接拿到主角推进证据，不再依赖 backfill。
    # fixture 把 node-1 同时当成 ending node，所以 ch-ep01 是结局章；ch-001
    # ∈ participantIds → 1 条 finalState。
    arc_events = [
        e for e in events
        if e["kind"] == "character_attribute_change"
        and (e.get("sourceRefs") or {}).get("stageId") == "hitl"
    ]
    assert len(arc_events) == 1, (
        f"结局章 accept 应 emit 1 条 character_attribute_change（ch-001），实际 {len(arc_events)}"
    )
    arc = arc_events[0]
    srefs = arc.get("sourceRefs") or {}
    assert srefs.get("characterId") == "ch-001"
    assert srefs.get("chapterId") == "ch-ep01"
    assert srefs.get("agentId") == "reviewer-liaison"
    assert "arc-progress" in (arc.get("tags") or [])
    assert "ending" in (arc.get("tags") or [])
    cons = arc.get("consequences") or []
    final_state = next(
        (c for c in cons if c.get("op") == "merge" and c.get("path") == "characters/ch-001/finalState"),
        None,
    )
    assert final_state is not None, f"缺 finalState merge consequence：{cons}"
    fv = final_state["value"]
    assert fv.get("endState", "").startswith("林晓在新校园")
    assert fv.get("primaryGoalStatus") == "achieved"
    assert fv.get("wealthLevel") == 30


# ─── helpers ─────────────────────────────────────────────────


def _make_beat(chapter_id: str, idx: int, summary: str, expected: int) -> dict:
    """构造一个最小合规 Beat。

    严格按 Beat.schema.json：required=id/projectId/chapterId/index/purpose/storyTime/location/participantIds，
    additionalProperties=false。
    """
    return {
        "id": f"beat-{chapter_id}-{idx:02d}",
        "projectId": "test",  # apply_envelope 也会覆盖一遍，写了不亏
        "chapterId": chapter_id,
        "index": idx,
        "title": summary,
        "purpose": summary + " — 推动情节的关键节拍",
        "storyTime": f"2010-09-01T0{8 + idx}:00:00",
        "location": "loc-classroom",
        "participantIds": ["ch-001"],
        "expectedWords": expected,
        "tensionLevel": 3,
    }


def _make_scene_payload(scene_id: str, chapter_id: str, beat_id: str,
                         body: str, word_count: int,
                         exit_state: dict | None = None) -> dict:
    """构造一个最小合规 SceneDraft。

    严格按 SceneDraft.schema.json：required=id/projectId/chapterId/beatId/draftVersion/status/body/generatedAt，
    additionalProperties=false；location 必须 ^loc-；generatedBy.tier ∈ small/medium/large。

    A 路径 3.3：默认带一个最小 exitState（ch-001 mood 变化），让 drafting 的
    scene_confirmed 至少有一条 consequences，端到端验证物化路径。
    传 exit_state={} 可显式抹掉；传 None 用默认；传 dict 用自定义。
    """
    payload = {
        "id": scene_id,
        "projectId": "test",
        "chapterId": chapter_id,
        "beatId": beat_id,
        "draftVersion": 1,
        "status": "DRAFT",
        "pov": "ch-001",
        "storyTime": "2010-09-01T08:00:00",
        "location": "loc-classroom",
        "participants": ["ch-001"],
        "body": body,
        "wordCount": word_count,
        "generatedBy": {"agentId": "scene-writer", "tier": "medium"},
        "generatedAt": "2026-05-15T10:00:00Z",
    }
    if exit_state is None:
        exit_state = {
            "characterEmotions": [
                {"characterId": "ch-001", "mood": "紧张", "stress": 0.6,
                 "note": "新环境"},
            ],
        }
    if exit_state:
        payload["exitState"] = exit_state
    payload["intents"] = [{
        "characterId": "ch-001",
        "actionSummary": "在场行动",
        "drivenByGoalId": "goal-belong",
        "dialogueGist": "陈宇" if "陈宇" in body else "",
    }]
    return payload


def _make_style_payload(scene_id: str) -> dict:
    """返回一个全维度都在「应通过」区间的 StyleScore。"""
    return {
        "sceneId": scene_id,
        "scores": {
            "dialogueNaturalness": 0.85,
            "rhetoricFit": 0.85,
            "characterVoiceFit": 0.85,
            "pacing": 0.85,
            "lyricism": 0.80,
            "rhythm": 0.85,
            "fluency": 0.90,
        },
        "overall": 0.85,
        "issues": [],
    }
