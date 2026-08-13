"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from feishu_client import FeishuClient


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
# 配置常量 HELP_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
HELP_PATH = WORKSPACE_ROOT / "skills" / "logistics-inquiry" / "references" / "command-help.md"


def command_help(*, chat_id: str, topic_id: str, message_id: str, group_type: str) -> dict[str, Any]:
    """功能：执行“command help”对应的既有处理步骤，不改变调用约定。

关键参数：chat_id、topic_id、message_id、group_type；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    text = HELP_PATH.read_text(encoding="utf-8").strip()
    client = FeishuClient()
    if group_type == "私聊":
        sent = client.reply_text(message_id, text)
    else:
        sent = client.reply_in_topic(message_id, text)
    return {"ok": True, "action": "command_help", "chat_id": chat_id, "topic_id": topic_id, "reply_message_id": str(sent.get("message_id") or "")}
