"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from feishu_client import FeishuClient


# 配置常量 IDENTITY_COMMANDS：值来自既有运行配置、官方接口约定或当前模块默认值。
IDENTITY_COMMANDS = {"!我的ID", "!我的id", "!我的 ID", "!我的 id", "！我的ID", "！我的id", "！我的 ID", "！我的 id"}


def bind_private_chat(*, chat_id: str, message_id: str, sender_id: str, open_id: str, sender_name: str, raw_text: str) -> dict[str, object]:
    """功能：执行“bind private chat”对应的既有处理步骤，不改变调用约定。

关键参数：chat_id、message_id、sender_id、open_id、sender_name、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if raw_text and raw_text.strip() not in IDENTITY_COMMANDS:
        return {"ok": True, "ignored": True, "reason": "not_explicit_bind_command"}
    resolved = (open_id or sender_id or "").strip()
    if not resolved:
        raise ValueError("missing open_id or sender_id")
    sent: dict[str, object] = {}
    if message_id:
        name = sender_name.strip() or resolved or "同事"
        sent = FeishuClient().reply_text(message_id, f"{name}，这是你的 Openclaw 身份信息：\nopen_id：{resolved}\n私聊ID：{chat_id}\n请复制给管理员，由管理员在 Openclaw 授权用户表里维护。")
    return {"ok": True, "action": "show_private_identity", "open_id": resolved, "private_chat_id": chat_id, "reply_message_id": sent.get("message_id", "")}
