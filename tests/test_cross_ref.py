"""跨文件引用一致性。

校验项：
1. spec/agents/*.md 的 promptTemplate 路径存在
2. spec/agents/*.md 中 skills 引用的 skill 都存在
3. spec/agents/*.md 中 rules 引用的 rule 都存在
4. extensions/*/manifest.json 中的 dependsOn / conflictsWith ID 都存在
5. extensions/*/manifest.json 中 provides.skills / provides.rules 等指向的目录存在
6. spec/rules/*.yaml 的 id 与文件名一致
7. spec/skills/*/SKILL.md 的 id 与目录名一致
8. spec/agents/*.md 的 id 与文件名一致
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml  # type: ignore

from utils import (
    EXTENSIONS_DIR,
    SPEC_DIR,
    fail,
    load_json,
    ok,
    relpath,
    section,
)


def parse_frontmatter(p: Path) -> dict | None:
    text = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return None
    try:
        return yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        return None


def collect_agents() -> dict[str, dict]:
    agents = {}
    for p in sorted((SPEC_DIR / "agents").glob("*.md")):
        if p.name.startswith("_"):
            continue
        fm = parse_frontmatter(p)
        if fm is None or not isinstance(fm, dict):
            fail(f"无法解析 frontmatter: {relpath(p)}")
            continue
        fm["_path"] = p
        agents[fm.get("id", p.stem)] = fm
    return agents


def collect_skills() -> dict[str, dict]:
    skills = {}
    for sk_dir in sorted((SPEC_DIR / "skills").iterdir()):
        if not sk_dir.is_dir():
            continue
        md = sk_dir / "SKILL.md"
        if not md.exists():
            continue
        fm = parse_frontmatter(md)
        if fm is None or not isinstance(fm, dict):
            fail(f"无法解析 frontmatter: {relpath(md)}")
            continue
        fm["_path"] = md
        fm["_dir"] = sk_dir.name
        skills[fm.get("id", sk_dir.name)] = fm
    return skills


def collect_rules() -> dict[str, dict]:
    rules = {}
    for kind_dir in ("hard", "soft"):
        for p in sorted((SPEC_DIR / "rules" / kind_dir).glob("*.yaml")):
            try:
                data = yaml.safe_load(p.read_text(encoding="utf-8"))
            except yaml.YAMLError:
                fail(f"无法解析 YAML: {relpath(p)}")
                continue
            data["_path"] = p
            rules[data.get("id", p.stem)] = data
    return rules


def collect_extensions() -> dict[str, dict]:
    exts = {}
    for p in sorted(EXTENSIONS_DIR.glob("*/manifest.json")):
        data = load_json(p)
        data["_path"] = p
        exts[data["id"]] = data
    return exts


def run() -> int:
    failed = 0
    agents = collect_agents()
    skills = collect_skills()
    rules = collect_rules()
    exts = collect_extensions()

    # 1. Agent.promptTemplate 路径存在
    section("Agent.promptTemplate 路径")
    for aid, a in agents.items():
        pt = a.get("promptTemplate")
        if not pt:
            ok(f"{aid}: 无 promptTemplate（跳过）")
            continue
        target = (SPEC_DIR / pt).resolve()
        if target.exists():
            ok(f"{aid} -> {pt}")
        else:
            fail(f"{aid} -> {pt} 文件不存在")
            failed += 1

    # 2/3. Agent.skills / Agent.rules 引用存在
    section("Agent.skills / Agent.rules 引用")
    for aid, a in agents.items():
        for s in a.get("skills", []) or []:
            if isinstance(s, dict):
                s = s.get("id")
            if not s:
                continue
            if s in skills:
                ok(f"{aid} skill -> {s}")
            else:
                fail(f"{aid} 引用不存在的 skill: {s}")
                failed += 1
        for r in a.get("rules", []) or []:
            if isinstance(r, dict):
                r = r.get("id")
            if not r:
                continue
            if r in rules:
                ok(f"{aid} rule -> {r}")
            else:
                fail(f"{aid} 引用不存在的 rule: {r}")
                failed += 1

    # 4. extension dependsOn / conflictsWith
    section("extension dependsOn / conflictsWith")
    for eid, e in exts.items():
        for d in e.get("dependsOn", []) or []:
            did = d.get("id") if isinstance(d, dict) else d
            if did in exts:
                ok(f"{eid} depends -> {did}")
            else:
                fail(f"{eid} dependsOn 未找到: {did}")
                failed += 1
        for c in e.get("conflictsWith", []) or []:
            if c not in exts:
                ok(f"{eid} conflictsWith {c}（目标当前不存在，正常）")
            else:
                ok(f"{eid} conflictsWith {c}（双方都存在；运行时按场景拒绝）")

    # 5. extension provides 引用的 schema_patch / styleProfile / 等文件存在
    section("extension provides 路径")
    for eid, e in exts.items():
        provides = e.get("provides", {})
        for key in ("schemaPatch", "styleProfile", "exampleSnippets", "promptHooks", "promptOverride"):
            v = provides.get(key)
            if not v:
                continue
            if isinstance(v, str):
                paths = [v]
            elif isinstance(v, list):
                paths = v
            elif isinstance(v, dict):
                paths = list(v.values())
            else:
                paths = []
            ext_dir = e["_path"].parent
            for pp in paths:
                if not isinstance(pp, str):
                    continue
                target = (ext_dir / pp).resolve()
                if target.exists():
                    ok(f"{eid}.{key} -> {pp}")
                else:
                    fail(f"{eid}.{key} -> {pp} 文件不存在")
                    failed += 1

    # 6. rule id 与文件名一致
    section("rule id 与文件名一致")
    for rid, r in rules.items():
        if r["_path"].stem != rid:
            fail(f"rule id {rid} 与文件名 {r['_path'].stem} 不一致")
            failed += 1
        else:
            ok(f"{rid}")

    # 7. skill id 与目录名一致
    section("skill id 与目录名一致")
    for sid, s in skills.items():
        if s["_dir"] != sid:
            fail(f"skill id {sid} 与目录名 {s['_dir']} 不一致")
            failed += 1
        else:
            ok(f"{sid}")

    # 8. agent id 与文件名一致
    section("agent id 与文件名一致")
    for aid, a in agents.items():
        if a["_path"].stem != aid:
            fail(f"agent id {aid} 与文件名 {a['_path'].stem} 不一致")
            failed += 1
        else:
            ok(f"{aid}")

    return failed


if __name__ == "__main__":
    raise SystemExit(run())
