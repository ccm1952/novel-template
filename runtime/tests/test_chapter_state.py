# 该文件由 Cursor 自动生成
"""章节状态机 helper 单测 + persist stage smoke test。"""
from __future__ import annotations

import json

import pytest

from runtime.stages import _chapter_state as cs

# ─── 状态机 helper ────────────────────────────────────────────


@pytest.fixture
def chapters_dir(tmp_path):
    """构造最小项目：chapters/chapters.json 含一个 chapter。"""
    proj_root = tmp_path / "proj"
    (proj_root / "chapters").mkdir(parents=True)
    chapters = [
        {
            "id": "ch-ep01",
            "projectId": "001",
            "index": 1,
            "title": "测试章",
            "summary": "测试用",
            "storyTimeStart": "2010-09-01T07:00:00",
            "storyTimeEnd": "2010-09-01T18:00:00",
            "participantIds": ["ch-001"],
            "outlineNodeIds": ["node-1"],
            "actId": "act-1",
            "actPosition": "start",
            "status": "PLANNED",
        },
    ]
    (proj_root / "chapters" / "chapters.json").write_text(
        json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    return proj_root


def test_set_status_basic_transition(chapters_dir):
    updated = cs.set_status(chapters_dir, "ch-ep01", "BEATS_READY")
    assert updated["status"] == "BEATS_READY"
    assert "updatedAt" in updated
    # 重新读盘验证持久化
    reread = cs.get_chapter(chapters_dir, "ch-ep01")
    assert reread["status"] == "BEATS_READY"


def test_set_status_confirmed_adds_confirmed_at(chapters_dir):
    updated = cs.set_status(chapters_dir, "ch-ep01", "CONFIRMED", review_session_id="rs-test")
    assert updated["status"] == "CONFIRMED"
    assert "confirmedAt" in updated
    assert updated["reviewSessionId"] == "rs-test"


def test_set_status_persisted_adds_persisted_at(chapters_dir):
    cs.set_status(chapters_dir, "ch-ep01", "CONFIRMED")
    updated = cs.set_status(chapters_dir, "ch-ep01", "PERSISTED")
    assert updated["status"] == "PERSISTED"
    assert "persistedAt" in updated
    # confirmedAt 应保留
    assert "confirmedAt" in updated


def test_set_status_invalid_raises(chapters_dir):
    with pytest.raises(ValueError, match="非法状态"):
        cs.set_status(chapters_dir, "ch-ep01", "WHATEVER")


def test_safe_set_status_unknown_chapter_returns_none(chapters_dir):
    """safe 版本对未知 chapter 静默返回 None，不抛错。"""
    assert cs.safe_set_status(chapters_dir, "ch-ep99", "BEATS_READY") is None


def test_safe_set_status_no_chapters_file_returns_none(tmp_path):
    """chapters.json 不存在时 safe 版应静默 None（流水线早期未拆章时不该报错）。"""
    assert cs.safe_set_status(tmp_path / "empty", "ch-ep01", "BEATS_READY") is None


def test_set_status_note_append(chapters_dir):
    cs.set_status(chapters_dir, "ch-ep01", "REVISING", note_append="brief=rb-1")
    cs.set_status(chapters_dir, "ch-ep01", "DRAFTING_DONE", note_append="brief=rb-2")
    ch = cs.get_chapter(chapters_dir, "ch-ep01")
    assert "brief=rb-1" in ch["notes"]
    assert "brief=rb-2" in ch["notes"]
    assert " | " in ch["notes"]  # 多次 append 用分隔符


# ─── persist stage smoke ─────────────────────────────────────


@pytest.fixture
def project_with_confirmed_chapter(tmp_path, template_root):
    """构造一个已 CONFIRMED 的最小项目，含 chapters / drafts / project.json。"""
    from runtime.config import ProjectConfig

    proj_root = tmp_path / "proj"
    (proj_root / "chapters").mkdir(parents=True)
    (proj_root / "drafts" / "ch-ep01").mkdir(parents=True)
    (proj_root / "state").mkdir(parents=True)
    (proj_root / "manuscript").mkdir(parents=True, exist_ok=True)

    chapters = [
        {
            "id": "ch-ep01", "projectId": "001", "index": 1, "title": "新生入校",
            "summary": "林晓转学到县一中，开学第一天的孤独与希望。",
            "storyTimeStart": "2010-09-01T07:00:00",
            "storyTimeEnd": "2010-09-01T18:00:00",
            "participantIds": ["ch-001"], "outlineNodeIds": ["node-1"],
            "actId": "act-1", "actPosition": "start",
            "status": "CONFIRMED",
        },
    ]
    (proj_root / "chapters" / "chapters.json").write_text(
        json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8",
    )

    # 两个 scene draft
    for idx in (1, 2):
        sd = {
            "id": f"scene-ep01-0{idx}",
            "projectId": "001",
            "chapterId": "ch-ep01",
            "beatId": f"beat-ch-ep01-0{idx}",
            "draftVersion": 1,
            "status": "DRAFT",
            "body": f"第 {idx} 场正文示例。" * 30,
            "wordCount": 240,
            "generatedAt": "2026-05-15T10:00:00Z",
        }
        (proj_root / "drafts" / "ch-ep01" / f"{sd['id']}.json").write_text(
            json.dumps(sd, ensure_ascii=False, indent=2), encoding="utf-8",
        )

    return ProjectConfig(
        id="001", title="测试小说", language="zh-CN",
        project_root=proj_root, raw={"lengthCategory": "short"},
    )


def test_persist_writes_manuscript_and_changes_status(
    project_with_confirmed_chapter, template_root,
):
    from runtime.config import GlobalConfig, RuntimeOptions
    from runtime.stages.persist import run as run_persist

    gcfg = GlobalConfig(
        template_root=template_root,
        providers={}, default_provider="deepseek",
        runtime=RuntimeOptions(),
    )

    result = run_persist(
        project=project_with_confirmed_chapter,
        global_config=gcfg, chapter_id="ch-ep01",
    )

    # 产物
    assert result["md_path"].exists()
    assert result["meta_path"].exists()
    assert result["word_count"] > 0
    assert result["scene_count"] == 2

    # markdown 内容含两个场景
    md = result["md_path"].read_text(encoding="utf-8")
    assert "新生入校" in md
    assert "第 1 场正文示例" in md
    assert "第 2 场正文示例" in md
    assert "◆ ◆ ◆" in md  # 场景分隔符

    # meta 元信息
    meta = json.loads(result["meta_path"].read_text(encoding="utf-8"))
    assert meta["wordCount"] > 0
    assert len(meta["scenes"]) == 2
    assert meta["scenes"][0]["id"] == "scene-ep01-01"

    # 状态变化
    ch = cs.get_chapter(project_with_confirmed_chapter.project_root, "ch-ep01")
    assert ch["status"] == "PERSISTED"
    assert "persistedAt" in ch

    # INDEX.md 也生成了
    idx_path = result["md_path"].parent / "INDEX.md"
    assert idx_path.exists()
    assert "ch-ep01" in idx_path.read_text(encoding="utf-8")


def test_persist_rejects_unconfirmed_chapter(
    project_with_confirmed_chapter, template_root,
):
    """status != CONFIRMED 时应拒绝 persist。"""
    from runtime.config import GlobalConfig, RuntimeOptions
    from runtime.errors import StageError
    from runtime.stages.persist import run as run_persist

    # 把 status 改成 DRAFTING_DONE
    cs.set_status(
        project_with_confirmed_chapter.project_root, "ch-ep01", "DRAFTING_DONE",
    )

    gcfg = GlobalConfig(
        template_root=template_root, providers={}, default_provider="deepseek",
        runtime=RuntimeOptions(),
    )

    with pytest.raises(StageError, match="必须为 CONFIRMED"):
        run_persist(
            project=project_with_confirmed_chapter,
            global_config=gcfg, chapter_id="ch-ep01",
        )


def test_persist_already_persisted_without_force_raises(
    project_with_confirmed_chapter, template_root,
):
    from runtime.config import GlobalConfig, RuntimeOptions
    from runtime.errors import StageError
    from runtime.stages.persist import run as run_persist

    gcfg = GlobalConfig(
        template_root=template_root, providers={}, default_provider="deepseek",
        runtime=RuntimeOptions(),
    )
    # 第一次 persist 成功
    run_persist(
        project=project_with_confirmed_chapter,
        global_config=gcfg, chapter_id="ch-ep01",
    )
    # 第二次（无 force）应被拒
    with pytest.raises(StageError, match="已是 PERSISTED"):
        run_persist(
            project=project_with_confirmed_chapter,
            global_config=gcfg, chapter_id="ch-ep01",
        )
    # 带 force 应通过
    result = run_persist(
        project=project_with_confirmed_chapter,
        global_config=gcfg, chapter_id="ch-ep01", force=True,
    )
    assert result["md_path"].exists()
