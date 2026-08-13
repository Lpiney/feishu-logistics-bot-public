"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import llm_parser


@contextmanager
def runtime_ledger_token_audit(runtime_ledger: Any, *, inquiry_id: str = "", message_id: str = "", chat_id: str = "", stage: str = "LLM 解析") -> Iterator[None]:
    """功能：执行“runtime ledger token audit”对应的既有处理步骤，不改变调用约定。

关键参数：runtime_ledger、inquiry_id、message_id、chat_id、stage；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ordinal = 0

    def sink(usage: dict[str, Any]) -> None:
        """功能：执行“sink”对应的既有处理步骤，不改变调用约定。

关键参数：usage；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        nonlocal ordinal
        ordinal += 1
        runtime_ledger.create_record({
            "技术记录ID": f"tech-token-{inquiry_id or 'pending'}-{message_id[-12:] or 'none'}-{ordinal}",
            "询价ID": inquiry_id,
            "消息ID": message_id,
            "群ID": chat_id,
            "处理阶段": "LLM Token 用量",
            "脚本执行状态": "success",
            "幂等键": f"token_usage:{stage}:{inquiry_id}:{message_id}:{ordinal}",
            "输入Token": usage.get("input_tokens"),
            "输出Token": usage.get("output_tokens"),
            "总Token": usage.get("total_tokens"),
            "脚本输出摘要": {"stage": stage, "time_utc8": usage.get("time_utc8"), "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"), "total_tokens": usage.get("total_tokens")},
        })

    token = llm_parser.TOKEN_USAGE_SINK.set(sink)
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        yield
    finally:
        llm_parser.TOKEN_USAGE_SINK.reset(token)
