# 该文件由 Cursor 自动生成
"""novel-template 可执行运行时。

提供 `novel-cli` 命令，让作者填好 LLM key 之后能够调用本仓库的 spec
规范跑完整流水线（intake → preparation → chapter → HITL → qa → delivery）。

设计原则：
- 不修改 spec/ / extensions/ / templates/ / examples/ 任何内容；
- 严格遵守 spec/llm-contract.md 的 chat / embed 接口签名；
- 严格遵守 spec/orchestrator/ 下定义的 stage 状态机与事件回放语义；
- Project 级强隔离：只读写 my-novels/<project>/ 下的文件；
- 每次 LLM 调用都按 spec/llm-contract.md 第八节做归一化的 trace（可关）。
"""
from __future__ import annotations

__version__ = "0.1.0"
__spec_version__ = "0.1.0"  # 兼容的 novel-template spec 版本
