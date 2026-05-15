"""校验 examples/short-story-001 整个 Project 的每个数据文件都通过对应 schema。"""
from __future__ import annotations

import re
from pathlib import Path

import yaml  # type: ignore

from utils import (
    EXAMPLE_DIR,
    fail,
    load_json,
    load_jsonl,
    ok,
    relpath,
    section,
    validate,
)


def parse_md_frontmatter_and_body(p: Path) -> dict:
    text = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not m:
        raise AssertionError(f"{p}: 无法解析 frontmatter")
    fm = yaml.safe_load(m.group(1))
    fm["body"] = m.group(2).strip()
    return fm


def run_one(schema_name: str, instance, where: str) -> int:
    errors = validate(schema_name, instance)
    if not errors:
        ok(f"{schema_name}: {where}")
        return 0
    for e in errors:
        fail(f"{schema_name}: {where} :: {list(e.path)} :: {e.message}")
    return 1


def run() -> int:
    failed = 0

    section("project.json")
    failed += run_one("Project", load_json(EXAMPLE_DIR / "project.json"), "project.json")

    section("bible/*")
    failed += run_one("WorldSetting", load_json(EXAMPLE_DIR / "bible/world.json"), "bible/world.json")
    failed += run_one("StoryOutline", load_json(EXAMPLE_DIR / "bible/outline.json"), "bible/outline.json")
    failed += run_one("StyleProfile", load_json(EXAMPLE_DIR / "bible/style.json"), "bible/style.json")
    for cf in sorted((EXAMPLE_DIR / "bible/characters").glob("*.json")):
        failed += run_one("Character", load_json(cf), relpath(cf))
    rels = load_json(EXAMPLE_DIR / "bible/relationships.json")
    for i, r in enumerate(rels):
        failed += run_one("Relationship", r, f"bible/relationships.json[{i}]")

    section("chapters / beats")
    chapters = load_json(EXAMPLE_DIR / "chapters/chapters.json")
    for i, c in enumerate(chapters):
        failed += run_one("Chapter", c, f"chapters/chapters.json[{i}]")
    for bf in sorted((EXAMPLE_DIR / "beats").glob("*.json")):
        beats = load_json(bf)
        for i, b in enumerate(beats):
            failed += run_one("Beat", b, f"{relpath(bf)}[{i}]")

    section("drafts/* （SceneDraft frontmatter）")
    for sf in sorted((EXAMPLE_DIR / "drafts").rglob("*.draft.md")):
        scene = parse_md_frontmatter_and_body(sf)
        failed += run_one("SceneDraft", scene, relpath(sf))

    section("state/")
    failed += run_one("WorldSnapshot", load_json(EXAMPLE_DIR / "state/current.json"), "state/current.json")
    for sp in sorted((EXAMPLE_DIR / "state/snapshots").glob("*.json")):
        failed += run_one("WorldSnapshot", load_json(sp), relpath(sp))
    events = load_jsonl(EXAMPLE_DIR / "state/events.jsonl")
    for i, e in enumerate(events):
        failed += run_one("Event", e, f"state/events.jsonl[L{i+1}]")
    for gd in sorted((EXAMPLE_DIR / "state/decisions").glob("*.json")):
        failed += run_one("GateDecision", load_json(gd), relpath(gd))

    section("reviews/")
    for rs in sorted((EXAMPLE_DIR / "reviews").rglob("session.json")):
        failed += run_one("ReviewSession", load_json(rs), relpath(rs))
    for rb in sorted((EXAMPLE_DIR / "reviews").rglob("rb-*.json")):
        failed += run_one("RevisionBrief", load_json(rb), relpath(rb))

    section("交叉一致性检查（示例自身）")
    # 1. events.jsonl 中 realIndex 单调
    events = load_jsonl(EXAMPLE_DIR / "state/events.jsonl")
    for i in range(len(events) - 1):
        if events[i + 1]["realIndex"] != events[i]["realIndex"] + 1:
            fail(f"events.jsonl realIndex 不连续：第 {i+1} 行 -> 第 {i+2} 行")
            failed += 1
            break
    else:
        ok("events.jsonl realIndex 单调递增")

    # 2. chapters.json 中 status=PERSISTED 的章节都在 current.json.completedChapterIds 中
    chapters = load_json(EXAMPLE_DIR / "chapters/chapters.json")
    cur = load_json(EXAMPLE_DIR / "state/current.json")
    persisted = {c["id"] for c in chapters if c["status"] == "PERSISTED"}
    completed = set(cur.get("completedChapterIds", []))
    if persisted == completed:
        ok(f"chapters.PERSISTED 与 current.completedChapterIds 一致：{sorted(persisted)}")
    else:
        fail(f"chapters.PERSISTED={sorted(persisted)} 与 current.completedChapterIds={sorted(completed)} 不一致")
        failed += 1

    # 3. outline 中 keyNode 在 current.json.completedOutlineNodeIds 中
    outline = load_json(EXAMPLE_DIR / "bible/outline.json")
    key_nodes = {n["id"] for n in outline["nodes"] if n.get("isKeyNode")}
    done_nodes = set(cur.get("completedOutlineNodeIds", []))
    missing = key_nodes - done_nodes
    if not missing:
        ok(f"全部 keyNode 已完成（{len(key_nodes)}/{len(key_nodes)}）")
    else:
        fail(f"未完成的 keyNode：{sorted(missing)}")
        failed += 1

    # 4. 每个 chapter 的 beatIds 都能在 beats/<chapterId>.json 中找到
    for c in chapters:
        bp = EXAMPLE_DIR / "beats" / f"{c['id']}.json"
        if not bp.exists():
            fail(f"缺少 beats/{c['id']}.json")
            failed += 1
            continue
        beat_ids = {b["id"] for b in load_json(bp)}
        for bid in c.get("beatIds", []):
            if bid not in beat_ids:
                fail(f"chapter {c['id']}.beatIds 含未知 beat {bid}")
                failed += 1
        ok(f"chapter {c['id']} 的 beatIds 全部对齐")

    # 5. 每个 chapter.sceneIds 都有对应 draft 文件
    for c in chapters:
        for sid in c.get("sceneIds", []):
            matches = list((EXAMPLE_DIR / "drafts" / c["id"]).glob(f"{sid}.draft.md"))
            if not matches:
                fail(f"chapter {c['id']} sceneId {sid} 没有对应 draft 文件")
                failed += 1
        ok(f"chapter {c['id']} 的 sceneIds 全部有 draft")

    # 6. ReviewSession 引用的 RevisionBrief 与 GateDecision 都存在
    for rs_path in (EXAMPLE_DIR / "reviews").rglob("session.json"):
        rs = load_json(rs_path)
        chapter_dir = rs_path.parent
        for rb_id in rs.get("revisionBriefs", []):
            rb_file = chapter_dir / f"{rb_id}.json"
            if not rb_file.exists():
                fail(f"{relpath(rs_path)} 引用 RevisionBrief {rb_id} 不存在")
                failed += 1
        for gd_id in rs.get("gateDecisionsAtRound", []):
            gd_file = EXAMPLE_DIR / "state/decisions" / f"{gd_id}.json"
            if not gd_file.exists():
                fail(f"{relpath(rs_path)} 引用 GateDecision {gd_id} 不存在")
                failed += 1
        ok(f"{relpath(rs_path)} 的引用全部对齐")

    return failed


if __name__ == "__main__":
    raise SystemExit(run())
