"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any


# 配置常量 ROUTABLE_TOPIC_IDENTIFIER_FIELDS：值来自既有运行配置、官方接口约定或当前模块默认值。
ROUTABLE_TOPIC_IDENTIFIER_FIELDS = (
    "topic_id",
    "thread_id",
    "root_id",
    "root_message_id",
    "parent_id",
    "parent_message_id",
)

# 配置常量 LEGACY_ROUTE_MESSAGE_ID_FIELD：值来自既有运行配置、官方接口约定或当前模块默认值。
LEGACY_ROUTE_MESSAGE_ID_FIELD = "message_id"


def topic_identifier_matches(metadata: dict[str, Any], incoming_topic_id: str) -> bool:
    """功能：执行“topic identifier matches”对应的既有处理步骤，不改变调用约定。

关键参数：metadata、incoming_topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    incoming = str(incoming_topic_id or "")
    if not incoming:
        return False
    route_identifiers = {
        str(metadata.get(name, ""))
        for name in ROUTABLE_TOPIC_IDENTIFIER_FIELDS
        if str(metadata.get(name, ""))
    }
    if route_identifiers:
        return incoming in route_identifiers
    return incoming == str(metadata.get(LEGACY_ROUTE_MESSAGE_ID_FIELD, ""))


def supplier_topic_match(bindings: dict[str, Any], chat_id: str, topic_id: str) -> tuple[str, dict[str, Any]] | None:
    """功能：执行“supplier topic match”对应的既有处理步骤，不改变调用约定。

关键参数：bindings、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    supplier_topics = bindings.get("supplier_topics", {})
    if not isinstance(supplier_topics, dict):
        return None
    for company, metadata in supplier_topics.items():
        if not isinstance(metadata, dict):
            continue
        if str(metadata.get("chat_id", "")) == str(chat_id) and topic_identifier_matches(metadata, topic_id):
            return str(company), metadata
    return None


def internal_topic_matches(bindings: dict[str, Any], chat_id: str, topic_id: str) -> bool:
    """功能：执行“internal topic matches”对应的既有处理步骤，不改变调用约定。

关键参数：bindings、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    internal = bindings.get("internal_topic", {})
    return (
        isinstance(internal, dict)
        and str(internal.get("chat_id", "")) == str(chat_id)
        and topic_identifier_matches(internal, topic_id)
    )
