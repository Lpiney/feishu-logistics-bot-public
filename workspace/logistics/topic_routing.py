"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
from typing import Any

from bitable_client import BitableClient
from logistics_runtime.topic_routing import internal_topic_matches, supplier_topic_match

from .inquiry_bindings import is_live_inquiry_binding, is_supplier_branch_binding
from .models import InboundTopic, RouteResult


def _field_text(record: dict[str, Any], field_name: str) -> str:
    """功能：执行“ field text”对应的既有处理步骤，不改变调用约定。

关键参数：record、field_name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    value = record.get("fields", {}).get(field_name, "")
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "".join(str(item.get("text") or item.get("name") or item.get("value") or item) if isinstance(item, dict) else str(item) for item in value)
    return "" if value is None else str(value)


def _field_json(record: dict[str, Any], field_name: str) -> dict[str, Any]:
    """功能：执行“ field json”对应的既有处理步骤，不改变调用约定。

关键参数：record、field_name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = _field_text(record, field_name)
    if not raw:
        return {}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


class TopicRoutingService:
    """Resolve routes exclusively from successful, persisted topic bindings."""

    def __init__(self, runtime_ledger: BitableClient, config: dict[str, Any] | None = None):
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、runtime_ledger、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._runtime_ledger = runtime_ledger
        self._config = config or {}

    def _group_context(self, chat_id: str) -> tuple[str, bool]:
        """功能：执行“ group context”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        groups = self._config.get("groups", {})
        if not isinstance(groups, dict):
            return "unknown", False
        internals = groups.get("internals")
        internal_ids = [str(value).strip() for value in internals] if isinstance(internals, list) else []
        if not internal_ids and groups.get("internal"):
            internal_ids = [str(groups.get("internal")).strip()]
        if chat_id in internal_ids:
            return "internal", True
        suppliers = groups.get("suppliers")
        supplier_ids = {str(value).strip() for value in suppliers.values()} if isinstance(suppliers, dict) else set()
        if chat_id in supplier_ids:
            return "supplier", True
        return "unknown", False

    def _binding_candidates(self, chat_id: str, topic_id: str) -> list[dict[str, Any]]:
        """功能：执行“ binding candidates”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        finder = getattr(self._runtime_ledger, "find_binding_records", None)
        if callable(finder):
            return finder(chat_id, topic_id)
        return self._runtime_ledger.list_records(page_size=500)

    def resolve(self, inbound: InboundTopic) -> RouteResult:
        """功能：执行“resolve”对应的既有处理步骤，不改变调用约定。

关键参数：self、inbound；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        group_role, group_configured = self._group_context(inbound.chat_id)
        candidates = self._binding_candidates(inbound.chat_id, inbound.topic_id)
        for record in candidates:
            bindings = _field_json(record, "topic_binding_json")
            if not is_supplier_branch_binding(_field_text(record, "处理阶段")):
                continue
            supplier = supplier_topic_match(bindings, inbound.chat_id, inbound.topic_id)
            if supplier:
                company, _ = supplier
                return RouteResult("supplier_reply", inquiry_id=_field_text(record, "询价ID"), company=company, group_role=group_role, group_configured=group_configured)
        for record in candidates:
            bindings = _field_json(record, "topic_binding_json")
            if not is_live_inquiry_binding(_field_text(record, "处理阶段"), _field_text(record, "脚本执行状态")):
                continue
            if not internal_topic_matches(bindings, inbound.chat_id, inbound.topic_id):
                continue
            supplier_topics = bindings.get("supplier_topics", {})
            targets = tuple(
                {
                    "company": str(company),
                    "chat_id": str(meta.get("chat_id") or ""),
                    "topic_id": str(meta.get("topic_id") or meta.get("root_message_id") or ""),
                }
                for company, meta in supplier_topics.items()
                if isinstance(meta, dict)
            ) if isinstance(supplier_topics, dict) else ()
            return RouteResult("internal_followup", inquiry_id=_field_text(record, "询价ID"), supplier_targets=targets, group_role=group_role, group_configured=group_configured)
        return RouteResult("unbound_topic", group_role=group_role, group_configured=group_configured)
