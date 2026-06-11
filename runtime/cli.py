# 该文件由 Cursor 自动生成
"""novel-cli CLI 入口。

命令：
- init        交互式配置向导，写 .env
- doctor      检查 .env / providers 是否可用
- new         创建新小说项目（包装 scripts/new-novel.sh）
- intake      Stage 0：从用户文本生成 StoryBrief
- prepare     Stage 1：生成 World / Characters / Outline / Style
- snapshot    重放 events.jsonl 输出 WorldSnapshot
- events      查看最近的事件
- validate    校验项目内所有 JSON 是否符合 schema
- split       Stage 1.5：把 outline 拆成 Chapter[]（--author-only 校验手写章表）
- validate-chapters  校验 chapters/chapters.json（作者驱动）
- import-brief  从 bible/author-brief.json 导入作者总表
- chapter-batch  批量 beats → review-beats → chapter → persist
- window-audit   长篇滑动窗口一致性扫描
- beats       Stage 2：把指定章节拆成 Beat[]（完成后待 review-beats 确认）
- review-beats  Stage 2.A′：确认 Beat 规划（--accept / --revise / repl）
- chapter     Stage 3 + 3.5：写 SceneDraft 并跑 AI 自检（需 BEATS_READY）
- validate-chapter  单独跑章节 AI 自检（不写新草稿）
- review      Stage 3.6 HITL：人工审稿（repl / editor / stop / resume）
- revise      Stage 3.7：按 RevisionBrief 修订 scene，产出 draftVersion+1
- persist     Stage 3.8：把 CONFIRMED 章节落盘到 manuscript/<ch>.md

其余命令（qa / deliver）当前 stub，提示用户等下个 phase。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from .config import (
    ALL_PROVIDERS,
    GlobalConfig,
    ProjectConfig,
    ProviderId,
    load_global_config,
    load_project,
    write_env_file,
)
from .errors import NovelError, ProjectNotFoundError, ProviderNotConfiguredError

app = typer.Typer(
    name="novel-cli",
    help="novel-template 的可执行运行时：填好 key 即可让 AI 跑完整写作流水线。",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()


# ─────────────────────────────────────────────────────────────
# init
# ─────────────────────────────────────────────────────────────


PROVIDER_LABELS: dict[ProviderId, str] = {
    "deepseek":  "DeepSeek    （国内可直连、便宜、写作够用，推荐起步）",
    "qwen":      "通义 Qwen   （阿里、新用户大额免费 token）",
    "zhipu":     "智谱 GLM    （国内常见）",
    "moonshot":  "Moonshot    （Kimi，长上下文场景）",
    "openai":    "OpenAI      （GPT 系列，需翻墙）",
    "anthropic": "Anthropic   （Claude 系列，需翻墙）",
}


@app.command("init")
def init_cmd(
    yes: bool = typer.Option(False, "--yes", "-y", help="跳过 .env 已存在时的覆盖确认"),
) -> None:
    """交互式向导：选 provider、填 key，写入 .env。"""
    try:
        cfg = load_global_config()
    except NovelError as e:
        console.print(Panel(f"[red]配置加载失败：{e.message}", title="错误"))
        raise typer.Exit(1) from e

    env_path = cfg.template_root / ".env"
    if env_path.exists() and not yes:
        if not Confirm.ask(f"{env_path} 已存在，继续会覆盖其中的同名变量。继续？", default=True):
            console.print("[yellow]已取消。")
            raise typer.Exit(0)

    console.print(
        Panel(
            "本向导会让你选一个或多个 LLM provider 并填入 API key，结果写到项目根 [bold].env[/bold]。\n"
            "[dim]推荐起步：选 DeepSeek，去 https://platform.deepseek.com/ 注册拿 key（国内可直连、便宜）。",
            title="novel-cli init",
            border_style="cyan",
        )
    )

    # 选默认 provider
    table = Table(title="可选 provider", show_header=True, header_style="bold")
    table.add_column("序号", justify="right")
    table.add_column("ID")
    table.add_column("说明")
    for i, pid in enumerate(ALL_PROVIDERS, 1):
        table.add_row(str(i), pid, PROVIDER_LABELS[pid])
    console.print(table)

    default_choice = Prompt.ask(
        "请输入默认 provider 序号或 ID",
        default="deepseek",
        show_default=True,
    ).strip().lower()

    default_provider = _resolve_provider_choice(default_choice)
    if default_provider is None:
        console.print("[red]无效的 provider 选择。已取消。")
        raise typer.Exit(1)

    # 选要配置 key 的 provider 们
    console.print(
        "\n[bold]Step 2[/bold] 现在依次给 provider 填 key。直接回车 = 跳过该 provider。"
    )

    env_values: dict[str, str] = {
        "NOVEL_DEFAULT_PROVIDER": default_provider,
    }

    # 先问默认 provider（必填）
    key = Prompt.ask(f"[cyan]{default_provider.upper()}_API_KEY[/cyan]（必填）", password=True).strip()
    if not key:
        console.print("[red]默认 provider 的 key 必填。已取消。")
        raise typer.Exit(1)
    env_values[f"{default_provider.upper()}_API_KEY"] = key

    # 再依次问其他 provider
    for pid in ALL_PROVIDERS:
        if pid == default_provider:
            continue
        k = Prompt.ask(
            f"[dim]{pid.upper()}_API_KEY[/dim]（可选，直接回车跳过）",
            password=True,
            default="",
            show_default=False,
        ).strip()
        if k:
            env_values[f"{pid.upper()}_API_KEY"] = k

    # 写文件
    if not env_path.exists():
        # 从 .env.example 拷一份做底
        example = cfg.template_root / ".env.example"
        if example.exists():
            env_path.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")

    write_env_file(env_path, env_values)
    console.print(Panel(f"[green]✓ 已写入 {env_path}", title="完成"))
    console.print(
        "[dim]下一步：\n"
        "  novel-cli doctor                 # 验证 provider 可用\n"
        "  novel-cli new my-first-novel     # 创建第一部小说\n"
        "  novel-cli intake my-first-novel  # 跟 AI 聊故事种子"
    )


def _resolve_provider_choice(choice: str) -> ProviderId | None:
    if choice in ALL_PROVIDERS:
        return choice  # type: ignore[return-value]
    if choice.isdigit():
        idx = int(choice) - 1
        if 0 <= idx < len(ALL_PROVIDERS):
            return ALL_PROVIDERS[idx]
    return None


# ─────────────────────────────────────────────────────────────
# doctor
# ─────────────────────────────────────────────────────────────


@app.command("doctor")
def doctor_cmd() -> None:
    """检查 .env / providers 当前状态。不调用 LLM，只检查配置完整性。"""
    try:
        cfg = load_global_config()
    except NovelError as e:
        console.print(f"[red]✗ {e.message}")
        raise typer.Exit(1) from e

    console.print(Panel(f"模板根目录：[bold]{cfg.template_root}[/bold]", title="novel-cli doctor"))
    console.print(f"默认 provider：[bold cyan]{cfg.default_provider}[/bold cyan]")

    table = Table(title="Provider 状态", show_header=True, header_style="bold")
    table.add_column("Provider")
    table.add_column("协议")
    table.add_column("Key")
    table.add_column("Proxy")
    table.add_column("small")
    table.add_column("medium")
    table.add_column("large")

    for pid in ALL_PROVIDERS:
        p = cfg.providers[pid]
        key_status = "[green]✓ 已配置[/green]" if p.is_configured else "[dim]—[/dim]"
        proxy_status = "[yellow]走代理[/yellow]" if p.use_proxy else "[dim]直连[/dim]"
        table.add_row(
            pid,
            p.protocol,
            key_status,
            proxy_status,
            p.models["small"],
            p.models["medium"],
            p.models["large"],
        )
    console.print(table)

    configured = cfg.get_configured_providers()
    if not configured:
        console.print(
            Panel(
                "[red]当前没有任何 provider 配置了 key。\n"
                "请运行 [bold]novel-cli init[/bold] 进行配置。",
                title="警告",
                border_style="red",
            )
        )
        raise typer.Exit(1)
    else:
        console.print(f"[green]✓ 共 {len(configured)} 个 provider 可用。")

    # HITL / runtime 信息
    console.print(f"\nRuntime：trace_enabled={cfg.runtime.trace_enabled} "
                  f"hitl_mode={cfg.runtime.hitl_mode} "
                  f"timeout={cfg.runtime.llm_timeout}s "
                  f"max_retries={cfg.runtime.llm_max_retries}")


# ─────────────────────────────────────────────────────────────
# new
# ─────────────────────────────────────────────────────────────


@app.command("new")
def new_cmd(
    project_id: str = typer.Argument(..., help="项目 ID，仅允许字母/数字/_/-，长度 1-64"),
    title: str = typer.Argument("（未命名）", help="作品标题"),
) -> None:
    """创建新小说项目（包装 scripts/new-novel.sh）。"""
    cfg = load_global_config()
    script = cfg.template_root / "scripts" / "new-novel.sh"
    if not script.exists():
        console.print(f"[red]✗ 找不到脚本：{script}")
        raise typer.Exit(1)

    try:
        result = subprocess.run(
            ["bash", str(script), project_id, title],
            cwd=cfg.template_root,
            check=False,
        )
    except FileNotFoundError as e:
        console.print(f"[red]✗ 找不到 bash：{e}")
        raise typer.Exit(1) from e

    raise typer.Exit(result.returncode)


# ─────────────────────────────────────────────────────────────
# intake
# ─────────────────────────────────────────────────────────────


@app.command("intake")
def intake_cmd(
    project_id: str = typer.Argument(..., help="项目 ID"),
    text: str | None = typer.Option(
        None, "--text", "-t",
        help="故事种子文本；若不指定将进入多行编辑模式（Ctrl+D 提交）",
    ),
    text_file: Path | None = typer.Option(
        None, "--file", "-f",
        help="从指定文件读取故事种子文本",
    ),
) -> None:
    """Stage 0 Intake：把自由文本转成 StoryBrief。"""
    cfg, project = _load(project_id)
    raw_input = _collect_raw_input(text, text_file)
    if not raw_input.strip():
        console.print("[red]✗ 未提供故事种子文本。")
        raise typer.Exit(1)

    from .llm import LLMClient
    from .stages.intake import run as run_intake
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print(f"[cyan]→ 用 [bold]{cfg.default_provider}[/bold] 解析故事种子...")
    try:
        brief = run_intake(
            project=project,
            global_config=cfg,
            llm=llm,
            raw_input=raw_input,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    console.print(
        Panel(
            f"premise: {brief.get('premise', '')}\n"
            f"genre:   {brief.get('genre', '')}\n"
            f"length:  {brief.get('lengthCategory', '')}\n"
            f"themes:  {', '.join(brief.get('themes', []))}\n"
            f"写入:    {project.project_root}/bible/story-brief.json",
            title="✓ StoryBrief",
            border_style="green",
        )
    )
    console.print(
        "[dim]下一步：novel-cli prepare " + project_id
    )


def _collect_raw_input(text: str | None, text_file: Path | None) -> str:
    if text:
        return text
    if text_file:
        return text_file.read_text(encoding="utf-8")
    console.print("[dim]请输入故事种子文本（多行；输入完后按 Ctrl+D / Cmd+D 提交）：")
    return sys.stdin.read()


# ─────────────────────────────────────────────────────────────
# prepare
# ─────────────────────────────────────────────────────────────


@app.command("prepare")
def prepare_cmd(
    project_id: str = typer.Argument(...),
    skip: list[str] = typer.Option(
        [],
        "--skip", "-s",
        help="跳过哪些步骤（可重复）：world / characters / outline / style",
    ),
) -> None:
    """Stage 1 Preparation：world / characters / outline / style 一次跑完。"""
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.preparation import run as run_prep
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print(f"[cyan]→ 跑 Preparation Stage（跳过：{skip or '无'}）")
    try:
        result = run_prep(
            project=project,
            global_config=cfg,
            llm=llm,
            skip_steps=skip,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    chars = result["characters"]
    rels = result["relationships"]
    outline = result["outline"]
    style = result["style"]
    console.print(
        Panel(
            f"World:    {len(result['world'].get('places', []))} 个地点\n"
            f"Chars:    {len(chars)} 位角色\n"
            f"Rels:     {len(rels)} 条关系\n"
            f"Outline:  {len(outline.get('nodes', []))} 节点 / {len(outline.get('acts', []))} 幕\n"
            f"Style:    {style.get('extensionRef', '')}",
            title="✓ Preparation Done",
            border_style="green",
        )
    )
    console.print(
        "[bold yellow]下一步：人工 review Bible[/bold yellow]\n"
        f"  - {project.project_root}/bible/world.json\n"
        f"  - {project.project_root}/bible/characters/\n"
        f"  - {project.project_root}/bible/relationships.json\n"
        f"  - {project.project_root}/bible/outline.json\n"
        f"  - {project.project_root}/bible/style.json\n"
        "review 后跑：novel-cli split " + project_id + "（下个 phase 实装）"
    )


# ─────────────────────────────────────────────────────────────
# snapshot / events / validate
# ─────────────────────────────────────────────────────────────


@app.command("snapshot")
def snapshot_cmd(project_id: str = typer.Argument(...)) -> None:
    """重放 events.jsonl，输出 WorldSnapshot 到 state/current.json。"""
    cfg, project = _load(project_id)
    from .events import materialize_current_snapshot
    snap = materialize_current_snapshot(project.project_root)
    console.print(
        Panel(
            f"storyTime: {snap['storyTime']}\n"
            f"lastEventIndex: {snap['lastEventIndex']}\n"
            f"projectStatus: {snap['meta'].get('projectStatus', '')}\n"
            f"已写入: {project.project_root}/state/current.json",
            title="WorldSnapshot",
            border_style="cyan",
        )
    )


@app.command("events")
def events_cmd(
    project_id: str = typer.Argument(...),
    tail: int = typer.Option(10, "--tail", "-n", help="显示最后 N 条"),
) -> None:
    """查看 events.jsonl 最后 N 条。"""
    _cfg, project = _load(project_id)
    p = project.project_root / "state" / "events.jsonl"
    if not p.exists():
        console.print("[yellow]events.jsonl 不存在。")
        return
    lines = p.read_text(encoding="utf-8").splitlines()
    lines = [ln for ln in lines if ln.strip()]
    show = lines[-tail:]
    for line in show:
        ev = json.loads(line)
        console.print(
            f"[dim]#{ev.get('realIndex'):>4}[/dim] "
            f"[cyan]{ev.get('kind'):<22}[/cyan] "
            f"[dim]{ev.get('storyTime')}[/dim]  "
            f"{ev.get('summary', '')}"
        )


@app.command("validate")
def validate_cmd(project_id: str = typer.Argument(...)) -> None:
    """校验项目内所有 JSON 是否符合 schema。"""
    cfg, project = _load(project_id)
    from .validators import validate_against

    targets = [
        ("bible/story-brief.json", "StoryBrief"),
        ("bible/world.json", "WorldSetting"),
        ("bible/outline.json", "StoryOutline"),
        ("bible/style.json", "StyleProfile"),
    ]
    issues = 0
    for rel, schema in targets:
        p = project.project_root / rel
        if not p.exists():
            console.print(f"[dim]·[/dim] {rel}：未生成，跳过")
            continue
        payload = json.loads(p.read_text(encoding="utf-8"))
        errs = validate_against(payload, schema, cfg.schemas_dir)
        if errs:
            issues += len(errs)
            console.print(f"[red]✗ {rel}：{len(errs)} 处问题")
            for e in errs[:5]:
                console.print(f"    {e}")
        else:
            console.print(f"[green]✓ {rel}")

    # 角色目录
    char_dir = project.project_root / "bible" / "characters"
    if char_dir.exists():
        for f in sorted(char_dir.glob("*.json")):
            payload = json.loads(f.read_text(encoding="utf-8"))
            errs = validate_against(payload, "Character", cfg.schemas_dir)
            rel = f.relative_to(project.project_root)
            if errs:
                issues += len(errs)
                console.print(f"[red]✗ {rel}：{len(errs)} 处问题")
            else:
                console.print(f"[green]✓ {rel}")

    if issues == 0:
        console.print("[bold green]✓ 全部通过。")
    else:
        console.print(f"[bold red]共 {issues} 处问题。")
        raise typer.Exit(1)


# ─────────────────────────────────────────────────────────────
# 其余 stage stub
# ─────────────────────────────────────────────────────────────


_STUB_MESSAGE = (
    "[yellow]当前命令在 Phase 1 中尚未实装；将在下一阶段补齐。\n"
    "[dim]Phase 1 已实装：init / doctor / new / intake / prepare / snapshot / events / validate。\n"
    "Phase 2 计划实装：split / beats / chapter / review。\n"
    "Phase 3 计划实装：qa / deliver。\n"
    "如需立即跑通完整流水线，可让 AI 客户端（Cursor / Claude Code）按 AGENTS.md 接管。"
)


@app.command("split")
def split_cmd(
    project_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已有 chapters/chapters.json"),
    author_only: bool = typer.Option(
        False, "--author-only",
        help="仅校验已有 chapters/chapters.json（不调用 LLM；等同 authoringMode=author_driven）",
    ),
) -> None:
    """Stage 1.5：把 outline 拆成 Chapter[]，落盘 chapters/chapters.json。"""
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.chapter_split import run as run_split
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    label = "校验章表" if author_only or (project.runtime_options or {}).get("authoringMode") == "author_driven" else "拆章节"
    console.print(f"[cyan]→ {label}...")
    try:
        chapters = run_split(
            project=project, global_config=cfg, llm=llm, force=force,
            author_only=author_only,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    lines = [f"{i}. {c.get('id')}  {c.get('title','')}  "
             f"~{c.get('estimatedWords') or '?'} 字  "
             f"参与 {len(c.get('participantIds', []))} 人"
             for i, c in enumerate(chapters, 1)]
    console.print(
        Panel(
            "\n".join(lines) + f"\n\n写入: {project.project_root}/chapters/chapters.json",
            title=f"✓ Chapter Split ({len(chapters)} 章)",
            border_style="green",
        )
    )
    console.print(
        "[dim]下一步：novel-cli beats " + project_id + " <chapter-id>"
    )


@app.command("validate-chapters")
def validate_chapters_cmd(
    project_id: str = typer.Argument(...),
) -> None:
    """校验 chapters/chapters.json（作者驱动章表：章数、时间线、字数和、大纲覆盖）。"""
    cfg, project = _load(project_id)
    from .stages.chapter_validate import run_validate

    try:
        report = run_validate(project=project, schemas_dir=cfg.schemas_dir)
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    console.print(
        Panel(
            f"章节数：{report['chapterCount']}（区间 {report['bounds']}）\n"
            f"预估总字数：{report['totalEstimatedWords']} / target {report['targetWords']}\n"
            f"lengthCategory：{report['lengthCategory']}",
            title="✓ 章表校验通过",
            border_style="green",
        )
    )


@app.command("import-brief")
def import_brief_cmd(
    project_id: str = typer.Argument(...),
    file: str = typer.Option("", "--file", "-f", help="author-brief.json 路径（默认 bible/author-brief.json）"),
    force: bool = typer.Option(False, "--force", help="覆盖已有 bible / chapters 文件"),
) -> None:
    """从 bible/author-brief.json 导入作者总表（背景 / 人物 / 大纲 / 章表）。"""
    cfg, project = _load(project_id)
    from pathlib import Path as P
    from .stages.import_brief import run as run_import

    brief_path = P(file) if file else None
    try:
        result = run_import(
            project=project, global_config=cfg,
            brief_path=brief_path, force=force,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    lines = "\n".join(f"  - {w}" for w in result.get("written", []))
    extra = ""
    if cv := result.get("chapterValidation"):
        extra = f"\n\n章表：{cv['chapterCount']} 章，合计 ~{cv['totalEstimatedWords']} 字"
    console.print(
        Panel(
            lines + extra + "\n\n下一步：novel-cli split " + project_id + " --author-only",
            title="✓ 作者总表已导入",
            border_style="green",
        )
    )


@app.command("beats")
def beats_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已有 beats/<chapter>.json"),
) -> None:
    """Stage 2：把指定章节拆成 Beat[]，落盘 beats/<chapter>.json。"""
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.beat_planning import run as run_beats
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print(f"[cyan]→ 规划 {chapter_id} 的 beats...")
    try:
        beats = run_beats(
            project=project, global_config=cfg, llm=llm,
            chapter_id=chapter_id, force=force,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    lines = [f"{b.get('index'):>2}. {b.get('id')}  {b.get('title','')[:24]}  "
             f"~{b.get('expectedWords') or '?'} 字  "
             f"参与 {len(b.get('participantIds', []))} 人  "
             f"张力 {b.get('tensionLevel', '?')}"
             for b in beats]
    console.print(
        Panel(
            "\n".join(lines)
            + f"\n\n写入: {project.project_root}/beats/{chapter_id}.json",
            title=f"✓ Beats ({len(beats)} 个)",
            border_style="green",
        )
    )
    console.print(
        "[yellow]下一步：确认 Beat 规划[/yellow]\n"
        f"  novel-cli review-beats {project_id} {chapter_id} --accept\n"
        f"  或交互审稿：novel-cli review-beats {project_id} {chapter_id}\n"
        "[dim]确认后再跑：novel-cli chapter " + project_id + " " + chapter_id
    )


@app.command("review-beats")
def review_beats_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    accept: bool = typer.Option(False, "--accept", help="直接接受当前 Beat 规划"),
    revise: str = typer.Option("", "--revise", help="要求重规划 Beat（备注）"),
    mode: str = typer.Option(
        "repl", "--mode", "-m",
        help="审稿模式：repl（交互） / accept（同 --accept）",
    ),
    author: str = typer.Option("human", "--author", help="审稿人标识"),
) -> None:
    """Stage 2.A′：Beat 规划人工确认。accept 后章节进入 BEATS_READY，方可 novel-cli chapter。"""
    cfg, project = _load(project_id)
    from .stages.beat_review import run_accept, run_repl, run_request_revision

    try:
        if accept or mode.lower() == "accept":
            result = run_accept(
                project=project, global_config=cfg,
                chapter_id=chapter_id, author=author,
            )
            console.print(
                Panel(
                    f"已确认 {len(result.get('beats') or [])} 个 beat。\n"
                    f"章节状态 → BEATS_READY\n\n"
                    f"下一步：novel-cli chapter {project_id} {chapter_id}",
                    title="✓ Beat 规划已确认",
                    border_style="green",
                )
            )
            return
        if revise:
            result = run_request_revision(
                project=project, global_config=cfg,
                chapter_id=chapter_id, notes=revise, author=author,
            )
            console.print(
                Panel(
                    f"已记录修订意见：{result.get('notes', '')}\n"
                    f"beats 文件已删除，章节 → PLANNED\n\n"
                    f"请重跑：novel-cli beats {project_id} {chapter_id} --force",
                    title="↻ 要求重规划 Beat",
                    border_style="yellow",
                )
            )
            return
        result = run_repl(
            project=project, global_config=cfg,
            chapter_id=chapter_id, author=author,
            output_fn=console.print,
            input_fn=lambda prompt: typer.prompt(prompt),
        )
        kind = result.get("kind", "")
        if kind == "accept":
            console.print("[green]✓ Beat 规划已确认 → BEATS_READY[/green]")
        elif kind == "request_revision":
            console.print("[yellow]↻ 已要求重规划，请 novel-cli beats --force[/yellow]")
        else:
            console.print("[dim]已退出，状态保持 BEATS_AWAITING_HUMAN[/dim]")
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e


@app.command("chapter")
def chapter_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已有 SceneDraft 与 ai-validation.json"),
    skip_validation: bool = typer.Option(
        False, "--skip-validation", help="只写草稿，不接 AI 自检（节省 token）"
    ),
    skip_llm_checks: bool = typer.Option(
        False, "--no-llm-checks",
        help="自检阶段只跑确定性 skill（length / dialog ratio），跳过 ContinuityChecker / StyleAuditor LLM 调用",
    ),
) -> None:
    """Stage 3 Drafting（+ Stage 3.5 AI Validation）：对该章每个 beat 调 SceneWriter 产出 SceneDraft，
    然后默认接 ContinuityChecker / StyleAuditor / length_check / dialog_ratio_check 做章级自检。
    """
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.ai_validation import run as run_ai_validation
    from .stages.drafting import run as run_drafting
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print(f"[cyan]→ 写 {chapter_id} 的草稿...")
    try:
        drafts = run_drafting(
            project=project, global_config=cfg, llm=llm,
            chapter_id=chapter_id, force=force,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    total_words = sum(int(d.get("wordCount", 0) or 0) for d in drafts)
    lines = [
        f"  {d.get('id')}  {d.get('wordCount', 0)} 字  "
        f"intents={len(d.get('intents', []) or [])}"
        for d in drafts
    ]
    console.print(
        Panel(
            "\n".join(lines)
            + f"\n\n总字数: {total_words}"
            f"\n写入: {project.project_root}/drafts/{chapter_id}/  （.json + .draft.md 各一份）",
            title=f"✓ Drafts ({len(drafts)} 个场景)",
            border_style="green",
        )
    )

    if skip_validation:
        console.print(
            "[dim]已跳过 AI 自检（--skip-validation）。"
            f"\n如需补跑：novel-cli validate-chapter {project_id} {chapter_id}"
        )
        return

    drafts_dir = project.project_root / "drafts" / chapter_id
    val_path = drafts_dir / "ai-validation.json"
    if val_path.exists() and not force:
        console.print(
            "[dim]ai-validation.json 已存在，跳过自检。"
            "（用 --force 重跑，或单独：novel-cli validate-chapter ... --force）"
        )
        return

    console.print("\n[cyan]→ 跑 AI 自检（每场景 2 次 LLM + 2 个确定性 skill）...")
    try:
        gate = run_ai_validation(
            project=project, global_config=cfg, llm=llm,
            chapter_id=chapter_id, force=force, skip_llm_checks=skip_llm_checks,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    _print_gate(gate, drafts_dir)
    auto = gate.get("autoAccept") or {}
    if auto.get("autoAccepted"):
        console.print(
            Panel(
                f"策略：{auto.get('mode', '')}\n"
                f"原因：{auto.get('reason', '')}\n"
                f"状态：CONFIRMED（可 novel-cli persist {project_id} {chapter_id}）",
                title="✓ 已按 autoAcceptPolicy 自动接受",
                border_style="green",
            )
        )
    elif gate.get("pass"):
        console.print(
            "[yellow]待人工审稿：[/yellow]"
            f" novel-cli review {project_id} {chapter_id}"
            f"\n[dim]报告：{drafts_dir}/ai-validation.md"
        )
    else:
        console.print(
            "[yellow]自检未通过[/yellow]，请修订后重跑 validate-chapter 或 revise。"
        )


@app.command("validate-chapter")
def validate_chapter_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已有 ai-validation.json"),
    skip_llm_checks: bool = typer.Option(
        False, "--no-llm-checks",
        help="只跑确定性 skill，跳过 LLM 一致性 / 风格审校（适合快速预检）",
    ),
) -> None:
    """Stage 3.5：单独跑 AI 自检（drafts 已存在的情况下补一次）。"""
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.ai_validation import run as run_ai_validation
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print(f"[cyan]→ 跑 {chapter_id} AI 自检...")
    try:
        gate = run_ai_validation(
            project=project, global_config=cfg, llm=llm,
            chapter_id=chapter_id, force=force, skip_llm_checks=skip_llm_checks,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    drafts_dir = project.project_root / "drafts" / chapter_id
    _print_gate(gate, drafts_dir)


def _print_gate(gate: dict, drafts_dir: Path) -> None:
    passed = gate.get("pass")
    title = "✓ AI Validation 通过" if passed else "✗ AI Validation 未通过"
    style = "green" if passed else "red"
    score = gate.get("score") or {}
    overall = score.get("overall")
    overall_s = f"{overall:.2f}" if isinstance(overall, (int, float)) else "n/a"
    body = (
        f"chapterId: {gate.get('scope', {}).get('chapterId')}\n"
        f"风格综合分: {overall_s}\n"
        f"critical={gate.get('criticalCount', 0)}, "
        f"must={gate.get('mustCount', 0)}, "
        f"should={gate.get('shouldCount', 0)}, "
        f"nice={gate.get('niceCount', 0)}\n"
        f"nextAction: {gate.get('nextAction')}\n"
    )
    if gate.get("retryHint"):
        body += f"原因: {gate['retryHint']}\n"
    auto = gate.get("autoAccept") or {}
    if auto:
        body += f"autoAccept: {auto.get('autoAccepted')} ({auto.get('reason', auto.get('mode', ''))})\n"
    body += f"\n报告: {drafts_dir}/ai-validation.json\n      {drafts_dir}/ai-validation.md"
    console.print(Panel(body, title=title, border_style=style))


@app.command("review")
def review_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    mode: str = typer.Option(
        "repl", "--mode", "-m",
        help="HITL 模式：repl（命令行交互） / editor（启动 $EDITOR） / stop（写模板退出） / resume（从已编辑模板解析）",
    ),
    author: str = typer.Option("human", "--author", help="审稿人 ID（写入 session.messages.author）"),
) -> None:
    """Stage 3.6 HITL：人工 review 章节，产出 ReviewSession + RevisionBrief（如选 request_revision）。

    前置：必须先跑 novel-cli validate-chapter 生成 ai-validation.json。
    流程：
      1. 显示 AI 自检摘要；
      2. 人类做出决策（accept / request_revision / abort）；
      3. 落盘 session + brief（如有），事件 bible_revision；
      4. request_revision 后由 Reviser（2.F）接管修订。
    """
    cfg, project = _load(project_id)
    from .stages.review import run_editor, run_repl, run_resume, run_stop

    try:
        mode_lower = mode.lower()
        if mode_lower == "repl":
            result = run_repl(
                project=project, global_config=cfg,
                chapter_id=chapter_id, author=author,
            )
        elif mode_lower == "editor":
            result = run_editor(
                project=project, global_config=cfg,
                chapter_id=chapter_id, author=author,
            )
        elif mode_lower in ("stop", "stop-resume"):
            # stop 子命令：写模板退出
            stub = run_stop(
                project=project, global_config=cfg, chapter_id=chapter_id,
            )
            console.print(
                Panel(
                    f"已生成审稿模板：\n  {stub['form_path']}\n\n"
                    f"请在编辑器中改完后，跑：\n  "
                    f"[bold]novel-cli review {project_id} {chapter_id} --mode resume[/bold]",
                    title="✓ Form Written",
                    border_style="cyan",
                )
            )
            return
        elif mode_lower == "resume":
            result = run_resume(
                project=project, global_config=cfg,
                chapter_id=chapter_id, author=author,
            )
        else:
            console.print(f"[red]✗ 未知模式：{mode}。可选 repl / editor / stop / resume。")
            raise typer.Exit(1)
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    _print_review_result(result, project, chapter_id)


def _print_review_result(result: dict, project, chapter_id: str) -> None:
    kind = result.get("kind", "")
    session = result.get("session") or {}
    if kind == "interrupted" or kind == "quit":
        console.print(
            Panel(
                f"已保存进度。state={session.get('state')}\n"
                f"可继续：novel-cli review {project.id} {chapter_id} --mode repl",
                title="审稿暂停",
                border_style="yellow",
            )
        )
        return
    style = {
        "accept": ("green", "✓ 章节通过（CONFIRMED）"),
        "request_revision": ("yellow", "⚠ 要求修订（HUMAN_REQUESTED_REVISION）"),
        "abort": ("red", "✗ 已放弃本章"),
    }.get(kind, ("dim", f"完成（{kind}）"))
    brief = result.get("brief")
    body_lines = [
        f"session: {session.get('id')}",
        f"state: {session.get('state')}",
        f"chapter: {chapter_id}",
    ]
    if brief:
        body_lines.append(f"brief: {brief.get('id')}（{len(brief.get('items') or [])} 个修订项）")
        body_lines.append(f"next: novel-cli revise {project.id} {chapter_id}")
    elif kind == "accept":
        body_lines.append(f"next: novel-cli persist {project.id} {chapter_id}")
    console.print(Panel("\n".join(body_lines), title=style[1], border_style=style[0]))


@app.command("revise")
def revise_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    brief_id: str | None = typer.Option(
        None, "--brief", "-b",
        help="指定要用的 RevisionBrief ID（默认取最新一份）",
    ),
    granularity: str = typer.Option(
        "auto", "--granularity", "-g",
        help="修订粒度：auto / minor_fix / scene_rewrite",
    ),
) -> None:
    """Stage 3.7 Revision：按 RevisionBrief 修订章节内被指向的 scene，产出 draftVersion+1。

    前置：先跑 novel-cli review ... 选 request_revision，产出 RevisionBrief。
    完成后会自动删除旧 ai-validation.json，提醒你重新跑 validate-chapter 验收新版。
    """
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.revision import run as run_revision
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print(
        f"[cyan]→ 跑 {chapter_id} Revision（granularity={granularity}, "
        f"brief={brief_id or '最新'}）..."
    )
    try:
        result = run_revision(
            project=project, global_config=cfg, llm=llm,
            chapter_id=chapter_id, brief_id=brief_id,
            granularity_mode=granularity,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    revised = result["revised_scenes"]
    skipped = result["skipped_scenes"]
    brief = result["brief"]

    lines = [
        f"brief: {brief['id']}（{len(brief.get('items', []))} 个修订项，"
        f"overallIntent={brief.get('overallIntent')}）",
        "",
        "修订完成的场景：",
    ] + [
        f"  ✓ {d.get('id')}  → v{d.get('draftVersion')}  {d.get('wordCount', 0)} 字"
        for d in revised
    ]
    if skipped:
        lines.append("")
        lines.append("跳过（target.ref 无法定位）：")
        lines += [f"  · {sid}" for sid in skipped]
    lines.append("")
    lines.append("旧 ai-validation.json 已删除（避免引用过期）。")
    lines.append(
        f"下一步：novel-cli validate-chapter {project_id} {chapter_id} --force"
    )

    console.print(
        Panel(
            "\n".join(lines),
            title=f"✓ Revision Done ({len(revised)} 个场景)",
            border_style="green",
        )
    )


@app.command("persist")
def persist_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已存在的 manuscript/<ch>.md"),
) -> None:
    """Stage 3.8 Persist：把 CONFIRMED 状态的章节落盘到 manuscript/<chapter>.md。

    前置：先跑 novel-cli review ... 选 accept，让 chapter.status=CONFIRMED。
    会同时重建 manuscript/INDEX.md（全书章节索引）。
    """
    cfg, project = _load(project_id)
    from .stages.persist import run as run_persist

    console.print(f"[cyan]→ 落盘 {chapter_id} → manuscript/...")
    try:
        result = run_persist(
            project=project, global_config=cfg,
            chapter_id=chapter_id, force=force,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    md = result["md_path"].relative_to(project.project_root)
    meta = result["meta_path"].relative_to(project.project_root)
    console.print(
        Panel(
            f"chapter:    {result['chapter_id']}\n"
            f"scenes:     {result['scene_count']}\n"
            f"wordCount:  {result['word_count']}\n"
            f"manuscript: {md}\n"
            f"meta:       {meta}\n"
            f"index:      manuscript/INDEX.md  （已重建）\n"
            f"status:     CONFIRMED → PERSISTED",
            title="✓ Chapter Persisted",
            border_style="green",
        )
    )
    wa = result.get("windowAudit")
    if wa and not wa.get("skipped"):
        style = "green" if wa.get("pass") else "yellow"
        console.print(
            Panel(
                f"window 审计：critical={wa.get('criticalCount', 0)}，"
                f"issues={wa.get('issueCount', 0)}\n"
                f"报告：{wa.get('reportPath', '')}",
                title="长篇 window 扫描",
                border_style=style,
            )
        )


@app.command("window-audit")
def window_audit_cmd(
    project_id: str = typer.Argument(...),
    chapter_id: str = typer.Argument(...),
    window_size: int = typer.Option(0, "--window-size", help="窗口章数（0=用 project.runtime.longformWindowSize）"),
) -> None:
    """长篇 window 模式：扫描截至该章的最近 N 章，报告写入 qa/window-reports/。"""
    cfg, project = _load(project_id)
    from .stages.window_audit import run as run_window

    ws = window_size if window_size > 0 else None
    try:
        result = run_window(
            project=project, global_config=cfg,
            chapter_id=chapter_id, window_size=ws,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    if result.get("skipped"):
        console.print(f"[dim]跳过：{result.get('reason')}")
        return

    style = "green" if result.get("pass") else "red"
    console.print(
        Panel(
            f"critical={result.get('criticalCount')} issues={result.get('issueCount')}\n"
            f"报告：{result.get('reportPath')}",
            title="✓ Window 审计完成" if result.get("pass") else "✗ Window 审计有问题",
            border_style=style,
        )
    )


@app.command("chapter-batch")
def chapter_batch_cmd(
    project_id: str = typer.Argument(...),
    from_chapter: str = typer.Option("", "--from", help="起始章节 ID"),
    to_chapter: str = typer.Option("", "--to", help="结束章节 ID"),
    all_chapters: bool = typer.Option(
        False, "--all", help="处理区间内全部章节（默认仅 PLANNED）",
    ),
    accept_beats: bool = typer.Option(
        True, "--accept-beats/--no-accept-beats",
        help="自动 accept Beat 规划",
    ),
    auto_persist: bool = typer.Option(
        True, "--auto-persist/--no-auto-persist",
        help="CONFIRMED 后自动 persist",
    ),
    stop_on_fail: bool = typer.Option(True, "--stop-on-fail/--continue-on-fail"),
    force: bool = typer.Option(False, "--force", "-f"),
) -> None:
    """批量跑 beats → review-beats → chapter → persist（适合长篇 + autoAcceptPolicy）。"""
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.chapter_batch import run as run_batch
    from .trace import install_tracer_if_enabled

    llm = LLMClient(cfg)
    install_tracer_if_enabled(llm, cfg, project)

    console.print("[cyan]→ 批量章节流水线...")
    try:
        result = run_batch(
            project=project, global_config=cfg, llm=llm,
            from_chapter=from_chapter or None,
            to_chapter=to_chapter or None,
            only_planned=not all_chapters,
            auto_accept_beats=accept_beats,
            auto_persist=auto_persist,
            stop_on_fail=stop_on_fail,
            force=force,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    lines = []
    for r in result.get("results", []):
        mark = "✓" if r.get("ok") else "✗"
        lines.append(
            f"{mark} {r.get('chapterId')}  "
            f"{' → '.join(r.get('steps') or [])}  "
            f"{r.get('finalStatus', r.get('error', ''))}"
        )
    console.print(
        Panel(
            "\n".join(lines)
            + f"\n\n成功 {result.get('succeeded')}/{result.get('processed')}",
            title="批量章节结果",
            border_style="green" if result.get("succeeded") == result.get("processed") else "yellow",
        )
    )


@app.command("backfill-events")
def backfill_events_cmd(
    project_id: str = typer.Argument(...),
    dry_run: bool = typer.Option(
        False, "--dry-run",
        help="只诊断 + 预览即将追加的事件，不写入 events.jsonl 也不重建 snapshot",
    ),
) -> None:
    """一次性补齐跨章 metadata 事件（character_introduced / chapter 完成 milestone / arc 推进 / foreshadow 关闭）。

    适用于早期 runtime 没产元数据事件的项目（例如 ch-ep01/02/03 PERSISTED 但 snapshot 仍空）。
    新事件 append 到 events.jsonl 末尾，旧事件**不动**（按 spec 不可变约束）。
    跑完自动重建 state/current.json。
    """
    cfg, project = _load(project_id)
    from .stages.backfill import run as run_backfill

    console.print("[cyan]→ 扫描事件流缺口...")
    try:
        result = run_backfill(
            project=project, global_config=cfg,
            dry_run=dry_run,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    diag = result["diagnose"]
    lines = ["诊断结果："]
    lines.append(f"  charactersMissing:      {diag['charactersMissing'] or '∅'}")
    lines.append(f"  chaptersMissing:        {diag['chaptersMissing'] or '∅'}")
    lines.append(
        f"  outlineNodesMissing:    "
        f"{[f'{c}:{n}' for c, n in diag['outlineNodesMissing']] or '∅'}"
    )
    lines.append(f"  arcProgressMissing:     {diag['arcProgressMissing'] or '∅'}")
    lines.append(f"  foreshadowToClose:      {diag['foreshadowToClose'] or '∅'}")
    lines.append("")

    if result["dry_run"]:
        lines.append(f"待追加事件（dry-run 预览，共 {len(result['to_append_preview'])} 条）：")
        for ev in result["to_append_preview"]:
            lines.append(f"  + {ev['kind']:<28} {ev['summary']}")
        lines.append("")
        lines.append("取消 --dry-run 再跑一次即可应用。")
        console.print(Panel("\n".join(lines), title="✓ Backfill Dry-Run", border_style="cyan"))
        return

    appended = result["appended"]
    if appended == 0:
        lines.append("无需补齐：事件流已经完备。")
    else:
        lines.append(f"已追加 **{appended}** 条 backfill 事件，并重建 state/current.json。")
    snap = result["snapshot"]
    lines.append("")
    lines.append("新 snapshot 摘要：")
    lines.append(f"  characters:                {snap['characters'] or '[]'}")
    lines.append(f"  completedChapterIds:       {snap['completedChapterIds'] or '[]'}")
    lines.append(f"  completedOutlineNodeIds:   {snap['completedOutlineNodeIds'] or '[]'}")
    lines.append(f"  lastEventIndex:            {snap['lastEventIndex']}")
    lines.append("")
    lines.append("下一步：novel-cli qa <project> --force")
    console.print(
        Panel("\n".join(lines), title="✓ Backfill Applied", border_style="green")
    )


@app.command("qa")
def qa_cmd(
    project_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已存在的 qa/final-qa.json"),
    use_llm_director: bool = typer.Option(
        False, "--use-llm-director",
        help="启用 LLM Director Agent 覆写 retryHint/nextAction（额外 1 次 large 调用）",
    ),
    deep: bool = typer.Option(
        False, "--deep",
        help="启用全文 LLM 跨章一致性扫描（额外 1 次 large 调用）",
    ),
    longform_llm: bool = typer.Option(
        False, "--longform-llm",
        help="长篇（novella/novel）在程序化 longform skill 后再调 LLM 补漏（额外 1 次 large）",
    ),
) -> None:
    """Stage 5 QA：全文终审（程序化判官 + 可选 LLM Director / Deep 扫描）。

    前置：所有章节 status ∈ {CONFIRMED, PERSISTED}。
    产出：qa/final-qa.json（GateDecision）+ qa/final-qa.md（人读报告）。
    通过条件：critical=0 AND overall ≥ NOVEL_QA_THRESHOLD（默认 0.80）AND 结局闭合。
    """
    cfg, project = _load(project_id)
    from .llm import LLMClient
    from .stages.qa import run as run_qa
    from .trace import install_tracer_if_enabled

    llm: LLMClient | None = None
    if use_llm_director or deep or longform_llm:
        llm = LLMClient(cfg)
        install_tracer_if_enabled(llm, cfg, project)

    console.print("[cyan]→ 跑全文终审...")
    try:
        gate = run_qa(
            project=project, global_config=cfg, llm=llm,
            force=force, use_llm_director=use_llm_director, deep=deep,
            longform_llm=longform_llm,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    passed = gate.get("pass", False)
    overall = gate["score"]["overall"]
    counts = (gate["criticalCount"], gate["mustCount"], gate["shouldCount"], gate["niceCount"])
    threshold = _resolve_qa_threshold(project)

    border = "green" if passed else "red"
    title = "✓ QA 通过" if passed else "✗ QA 未通过"
    lines = [
        f"projectId:   {gate['projectId']}",
        f"overall:     {overall:.3f}（阈值 {threshold:.2f}）",
        f"counts:      critical={counts[0]}, must={counts[1]}, "
        f"should={counts[2]}, nice={counts[3]}",
        f"nextAction:  {gate['nextAction']}",
        f"deep:        {'on' if deep else 'off'}    "
        f"LLM Director: {'on' if use_llm_director else 'off'}    "
        f"longform LLM: {'on' if longform_llm else 'off'}",
        "",
        f"报告: {(project.project_root / 'qa' / 'final-qa.json').relative_to(project.project_root)}",
        f"      {(project.project_root / 'qa' / 'final-qa.md').relative_to(project.project_root)}",
    ]
    if not passed and gate.get("retryHint"):
        lines.append("")
        lines.append(f"retryHint: {gate['retryHint']}")
    if passed:
        lines.append("")
        lines.append(f"下一步：novel-cli deliver {project_id}")

    console.print(Panel("\n".join(lines), title=title, border_style=border))


@app.command("deliver")
def deliver_cmd(
    project_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已存在的 delivery/*"),
    skip_qa_check: bool = typer.Option(
        False, "--skip-qa-check",
        help="跳过 qa 通过校验（不推荐；只在 qa 暂时未通过、但想先看交付样貌时用）",
    ),
) -> None:
    """Stage 6 Delivery：生成 4 个交付产物。

    前置：所有章节 PERSISTED + qa pass=true（除非 --skip-qa-check）。
    产出：delivery/story.md / character-sheet.md / timeline.md / relationship-graph.md
    """
    cfg, project = _load(project_id)
    from .stages.deliver import run as run_deliver

    console.print("[cyan]→ 生成交付产物...")
    try:
        result = run_deliver(
            project=project, global_config=cfg,
            force=force, skip_qa_check=skip_qa_check,
        )
    except NovelError as e:
        _print_error(e)
        raise typer.Exit(1) from e

    lines = [
        f"chapter_count: {result['chapter_count']}",
        f"word_count:    {result['word_count']}",
        f"qa_passed:     {result['qa_passed']}",
        "",
        "files:",
    ]
    for _name, p in result["files"].items():
        lines.append(f"  ✓ {p}")
    lines.append("")
    lines.append("delivery 已生成。可分发或归档。")

    console.print(Panel("\n".join(lines), title="✓ Delivery Done", border_style="green"))


def _resolve_qa_threshold(project) -> float:
    """复刻 qa stage 的阈值取值，仅用于 CLI 展示。"""
    import os as _os
    env_val = _os.environ.get("NOVEL_QA_THRESHOLD")
    if env_val:
        try:
            return max(0.0, min(1.0, float(env_val)))
        except ValueError:
            pass
    pv = (project.raw.get("runtime") or {}).get("qaThreshold")
    if isinstance(pv, (int, float)):
        return max(0.0, min(1.0, float(pv)))
    return 0.80


# ─────────────────────────────────────────────────────────────
# 公共
# ─────────────────────────────────────────────────────────────


def _load(project_id: str) -> tuple[GlobalConfig, ProjectConfig]:
    try:
        cfg = load_global_config()
        project = load_project(project_id, global_config=cfg)
    except ProjectNotFoundError as e:
        console.print(f"[red]✗ {e.message}")
        raise typer.Exit(1) from e
    except ProviderNotConfiguredError as e:
        console.print(f"[red]✗ {e.message}\n[dim]建议运行：novel-cli init")
        raise typer.Exit(1) from e
    except NovelError as e:
        console.print(f"[red]✗ {e.message}")
        raise typer.Exit(1) from e
    return cfg, project


def _print_error(e: NovelError) -> None:
    body = f"[red]{e.code}[/red]：{_escape(e.message)}"
    extra = []
    if hasattr(e, "validation_errors") and e.validation_errors:
        extra.append("\n[dim]schema 问题：")
        for err in e.validation_errors[:8]:
            extra.append(f"  - {_escape(str(err))}")
    if hasattr(e, "triggered_categories") and e.triggered_categories:
        extra.append(f"\n触发类别：{_escape(str(e.triggered_categories))}")
    console.print(Panel(body + "\n".join(extra), title="错误", border_style="red"))


def _escape(text: str) -> str:
    """转义 rich markup，避免错误信息里的 `[a-zA-Z0-9_-]` 等被当 rich 标签吞掉。"""
    from rich.markup import escape
    return escape(text)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
