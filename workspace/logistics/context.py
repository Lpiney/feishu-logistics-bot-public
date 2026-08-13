"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
from typing import Any

from active_inquiry_store import ActiveInquiryStore
from bitable_client import BitableClient
from logistics_runtime.topic_routing import internal_topic_matches, supplier_topic_match

from .inquiry_bindings import INQUIRY_BINDING_STAGES
from .internal_requirements import supplier_requirement_lines
from .tables import group_config_table_client


# 配置常量 DEFAULT_CARGO_DECLARATION：值来自既有运行配置、官方接口约定或当前模块默认值。
DEFAULT_CARGO_DECLARATION = "不带电，不带磁"


def field_text(record: dict[str, Any], name: str) -> str:
    """功能：执行“field text”对应的既有处理步骤，不改变调用约定。

关键参数：record、name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    value = record.get("fields", {}).get(name, "")
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "".join(str(item.get("text") or item.get("name") or item.get("value") or item) if isinstance(item, dict) else str(item) for item in value)
    return "" if value is None else str(value)


def field_json(record: dict[str, Any], name: str) -> dict[str, Any]:
    """功能：执行“field json”对应的既有处理步骤，不改变调用约定。

关键参数：record、name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        value = json.loads(field_text(record, name))
    except (TypeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def supplier_topic_body(inquiry_id: str, clean_text: str, *, shipping_method: str = "", tax_payer: str = "", internal_requirements: Any = None) -> str:
    """功能：执行“supplier topic body”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、clean_text、shipping_method、tax_payer、internal_requirements；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    body = clean_text.strip()
    missing = [item for item in ("不带电", "不带磁") if item not in body]
    if missing:
        body = f"{body}\n{'，'.join(missing)}" if body else "，".join(missing)
    if shipping_method and shipping_method not in body:
        body = f"{body}\n运输方式：{shipping_method}" if body else f"运输方式：{shipping_method}"
    if tax_payer:
        tax_line = f"税费：{tax_payer}"
        if "税费：" not in body:
            body = f"{body}\n{tax_line}" if body else tax_line
    requirements = supplier_requirement_lines(internal_requirements)
    if requirements:
        requirement_line = "内部附加要求：" + "；".join(requirements)
        if requirement_line not in body:
            body = f"{body}\n{requirement_line}" if body else requirement_line
    return f"询价ID：{inquiry_id}\n\n{body}"


def _successful_bindings(ledger: BitableClient) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """功能：执行“ successful bindings”对应的既有处理步骤，不改变调用约定。

关键参数：ledger；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    matches = [
        (record, field_json(record, "topic_binding_json"))
        for record in ledger.list_records(page_size=500)
        if field_text(record, "处理阶段") in INQUIRY_BINDING_STAGES and field_json(record, "topic_binding_json")
    ]
    return sorted(matches, key=lambda item: (
        field_text(item[0], "脚本执行状态") != "success",
        field_text(item[0], "是否重复调用") == "是",
        field_text(item[0], "创建时间"),
        item[0].get("record_id", ""),
    ))


def _group_summary(record: dict[str, Any]) -> dict[str, str]:
    """功能：执行“ group summary”对应的既有处理步骤，不改变调用约定。

关键参数：record；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {
        "record_id": str(record.get("record_id") or ""),
        "group_name": field_text(record, "群名称"),
        "chat_id": field_text(record, "群ID"),
        "group_type": field_text(record, "群类型"),
        "chat_mode": field_text(record, "群聊模式"),
        "supplier_name": field_text(record, "供应商名称"),
        "enabled_text": field_text(record, "是否启用"),
    }


def _group_directory(config: dict[str, Any] | None) -> list[dict[str, str]]:
    """功能：执行“ group directory”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not config:
        return []
    client = group_config_table_client(config)
    if client is None:
        return []
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return [_group_summary(record) for record in client.list_records(page_size=500)]
    except Exception:
        return []


def build_context_view(clients: dict[str, BitableClient], chat_id: str, topic_id: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """功能：执行“build context view”对应的既有处理步骤，不改变调用约定。

关键参数：clients、chat_id、topic_id、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger = clients["runtime_ledger"]
    bound: tuple[dict[str, Any], dict[str, Any]] | None = None
    role, supplier = "supplier", ""
    for record, bindings in _successful_bindings(ledger):
        match = supplier_topic_match(bindings, chat_id, topic_id)
        if match:
            supplier = match[0]
            bound = record, bindings
            break
    if bound is None:
        role = "internal"
        for record, bindings in _successful_bindings(ledger):
            if internal_topic_matches(bindings, chat_id, topic_id):
                bound = record, bindings
                break
    if bound is None:
        return {"ok": False, "reason": "unbound_topic"}
    record, bindings = bound
    inquiry_id = field_text(record, "询价ID")
    main = clients["main_table"].find_one_by_field("id", inquiry_id) or {"fields": {}}
    supplier_table = clients["supplier_table"]
    finder = getattr(supplier_table, "find_records_by_field", None)
    supplier_rows = finder("询价ID", inquiry_id) if callable(finder) else [item for item in supplier_table.list_records(page_size=500) if field_text(item, "询价ID") == inquiry_id]
    parsed = field_json(record, "LLM输出JSON")
    internal_requirements = bindings.get("internal_requirements_json", {}) if isinstance(bindings, dict) else {}
    original = field_text(record, "原始消息内容")
    clean = str(parsed.get("clean_inquiry_text") or original).strip()
    supplier_topics = bindings.get("supplier_topics", {}) if isinstance(bindings.get("supplier_topics"), dict) else {}
    facts = {
        "inquiry_id": inquiry_id,
        "cargo": {key: field_text(main, key) for key in ("目的地", "数量", "单件重量KG", "体积尺寸CM", "运输方式", "税费归属")},
        "order": {key: field_text(main, key) for key in ("状态", "进度", "订单阶段", "订单状态说明")},
        "inquiry_request": {
            "original_text": original,
            "supplier_visible_text": supplier_topic_body(inquiry_id, clean, shipping_method=field_text(main, "运输方式"), tax_payer=field_text(main, "税费归属"), internal_requirements=internal_requirements),
            "cargo_declaration": DEFAULT_CARGO_DECLARATION,
            "requested_suppliers": list(parsed.get("requested_suppliers") or supplier_topics.keys()),
            "internal_requirements": internal_requirements,
        },
    }
    events = []
    for event_record in ledger.list_records(page_size=500):
        if field_text(event_record, "询价ID") != inquiry_id:
            continue
        event_chat = field_text(event_record, "群ID")
        event_supplier = next((name for name, meta in supplier_topics.items() if isinstance(meta, dict) and str(meta.get("chat_id") or "") == event_chat), "")
        events.append({"message_id": field_text(event_record, "消息ID"), "chat_id": event_chat, "supplier": event_supplier, "stage": field_text(event_record, "处理阶段"), "text": field_text(event_record, "原始消息内容"), "time": field_text(event_record, "创建时间")})
    graph = ActiveInquiryStore().refresh_context(inquiry_id, facts=facts, bindings=bindings, events=events)
    questions = list(graph.get("questions", []))
    group_directory = _group_directory(config)
    target = {"chat_id": chat_id, "topic_id": topic_id}
    if role == "supplier":
        row = next((item for item in supplier_rows if field_text(item, "供应商名称") == supplier), None)
        question_topic_ids = {str(supplier_topics.get(supplier, {}).get(key) or "") for key in ("topic_id", "root_message_id")}
        visible_groups = [item for item in group_directory if item.get("group_type") == "内部群" or item.get("supplier_name") == supplier]
        return {"ok": True, "scenario": "国际物流询价。当前为供应商话题；只讨论本供应商与内部群之间已关联的询价信息。", "inquiry_id": inquiry_id, "context_version": graph["context_version"], "role": role, "supplier": supplier, "facts": {"inquiry_id": inquiry_id, "cargo": facts["cargo"], "inquiry_request": {"original_text": original, "supplier_visible_text": facts["inquiry_request"]["supplier_visible_text"], "cargo_declaration": DEFAULT_CARGO_DECLARATION, "target_supplier": supplier}, "supplier_status": {key: field_text(row or {}, key) for key in ("报价状态", "缺失字段", "运输方式", "供应商建议运输方式")}}, "group_directory": visible_groups, "events": graph.get("channels", {}).get("suppliers", {}).get(supplier, {}).get("events", []), "bridges": graph.get("bridges", {}).get(supplier, []), "questions": [question for question in questions if str(question.get("question_topic_id") or "") in question_topic_ids], "target": target}
    return {"ok": True, "scenario": "国际物流询价。当前为内部询价话题；可协调被点名供应商的报价、资料、时效和问题。", "inquiry_id": inquiry_id, "context_version": graph["context_version"], "role": role, "facts": facts, "group_directory": group_directory, "supplier_summaries": [{"supplier": field_text(row, "供应商名称"), "status": field_text(row, "报价状态"), "missing": field_text(row, "缺失字段")} for row in supplier_rows], "events": graph.get("channels", {}).get("internal", {}).get("events", []), "bridges": graph.get("bridges", {}), "questions": questions, "target": target}
