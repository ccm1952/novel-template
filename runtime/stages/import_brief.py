# 该文件由 Cursor 自动生成
"""从 bible/author-brief.json 导入作者总表到 bible/* 与 chapters/chapters.json。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..validators import validate_against, validate_or_raise
from . import chapter_validate as ch_val


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    brief_path: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """读取 author-brief.json，展开写入各 bible 文件与 chapters。"""
    src = brief_path or (project.project_root / "bible" / "author-brief.json")
    if not src.exists():
        raise StageError(
            f"找不到 {src}。可复制 templates/author-brief.tmpl.json 到 bible/author-brief.json 后填写。"
        )

    payload = json.loads(src.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise StageError("author-brief.json 顶层必须是对象。")

    bible = project.project_root / "bible"
    written: list[str] = []
    sd = global_config.schemas_dir

    if "storyBrief" in payload:
        p = bible / "story-brief.json"
        if p.exists() and not force:
            raise StageError(f"{p.name} 已存在，用 --force 覆盖。")
        sb = payload["storyBrief"]
        sb.setdefault("projectId", project.id)
        validate_or_raise(sb, "StoryBrief", sd)
        _write_json(p, sb)
        written.append("bible/story-brief.json")

    if "world" in payload:
        p = bible / "world.json"
        if p.exists() and not force:
            raise StageError(f"{p.name} 已存在，用 --force 覆盖。")
        w = payload["world"]
        w.setdefault("projectId", project.id)
        validate_or_raise(w, "WorldSetting", sd)
        _write_json(p, w)
        written.append("bible/world.json")

    if "outline" in payload:
        p = bible / "outline.json"
        if p.exists() and not force:
            raise StageError(f"{p.name} 已存在，用 --force 覆盖。")
        o = payload["outline"]
        o.setdefault("projectId", project.id)
        validate_or_raise(o, "StoryOutline", sd)
        _write_json(p, o)
        written.append("bible/outline.json")

    if "style" in payload:
        p = bible / "style.json"
        if p.exists() and not force:
            raise StageError(f"{p.name} 已存在，用 --force 覆盖。")
        st = payload["style"]
        if isinstance(st, dict):
            st.setdefault("projectId", project.id)
            validate_or_raise(st, "StyleProfile", sd)
            _write_json(p, st)
            written.append("bible/style.json")

    chars = payload.get("characters")
    if chars:
        chars_dir = bible / "characters"
        if chars_dir.exists() and any(chars_dir.glob("*.json")) and not force:
            raise StageError("bible/characters/ 已有文件，用 --force 覆盖。")
        chars_dir.mkdir(parents=True, exist_ok=True)
        for c in chars:
            if not isinstance(c, dict) or not c.get("id"):
                raise StageError("characters[] 每项需含 id。")
            validate_or_raise(c, "Character", sd)
            _write_json(chars_dir / f"{c['id']}.json", c)
        written.append(f"bible/characters/（{len(chars)} 个）")

    rels = payload.get("relationships")
    if rels is not None:
        p = bible / "relationships.json"
        if p.exists() and not force:
            raise StageError(f"{p.name} 已存在，用 --force 覆盖。")
        if isinstance(rels, list):
            _write_json(p, {"items": rels})
        else:
            _write_json(p, rels)
        written.append("bible/relationships.json")

    chapters = payload.get("chapters")
    if chapters:
        ch_p = project.project_root / "chapters" / "chapters.json"
        if ch_p.exists() and not force:
            raise StageError("chapters/chapters.json 已存在，用 --force 覆盖。")
        if not isinstance(chapters, list):
            raise StageError("chapters 必须是数组。")
        for ch in chapters:
            ch.setdefault("projectId", project.id)
            ch.setdefault("status", "PLANNED")
            for err in validate_against(ch, "Chapter", sd):
                raise StageError(f"chapters[] 校验失败：{err}")
        _write_json(ch_p, chapters)
        written.append(f"chapters/chapters.json（{len(chapters)} 章）")

    # project 级字段合并（可选）
    proj_patch = payload.get("project") or {}
    if proj_patch:
        raw = dict(project.raw)
        for k in ("targetWords", "lengthCategory", "genre", "synopsis"):
            if k in proj_patch:
                raw[k] = proj_patch[k]
        if "runtime" in proj_patch:
            raw["runtime"] = {**(raw.get("runtime") or {}), **proj_patch["runtime"]}
        if "hitl" in proj_patch:
            raw["hitl"] = {**(raw.get("hitl") or {}), **proj_patch["hitl"]}
        _write_json(project.project_root / "project.json", raw)
        written.append("project.json（部分字段）")

    report = {"written": written, "source": str(src)}
    if chapters:
        report["chapterValidation"] = ch_val.run_validate(
            project=project, schemas_dir=sd,
        )
    return report
