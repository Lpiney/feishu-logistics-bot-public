"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import re
from typing import Any

from bitable_client import BitableClient
from llm_parser import parse_internal_topic_reply
from active_inquiry_store import ActiveInquiryStore
from logistics_runtime.topic_routing import internal_topic_matches

from .context import field_json, field_text
from .notifications import deliver_notification
from .questions import track_internal_answer
from .create_inquiry import create_inquiry, create_transport_change_inquiry
from .inquiry_bindings import INQUIRY_BINDING_STAGES
from .supplier_reply import refresh_status
from .token_audit import runtime_ledger_token_audit
from .inquiry_audit import append_event
from .shadow_sqlite import append_branch_message
from .shadow_sqlite import runtime_lease
from .shadow_sqlite import store_price_anomaly_baseline
from .wecom_form_gateway import WecomFormGateway
from .wecom_form_closure import close_forms_for_inquiry
from .supplier_branches import effective_supplier_branches


INTERNAL_ACTION_STAGE = "内部话题后续动作"
MAX_INTERNAL_ACTION_ATTEMPTS = 4


def _update_internal_action(ledger: BitableClient, record_id: str, fields: dict[str, Any]) -> None:
    if record_id:
        ledger.update_record(record_id, fields)
from .quote_rules import number
from .internal_requirements import extract_internal_requirements, merge_internal_requirements


FINAL_PRICE_NUMERIC_FIELD = "最终价格（自动计算结果，非实际支付费用）"


def _summary_field_types(summary_table: Any) -> dict[str, int]:
    lister = getattr(summary_table, "list_fields", None)
    if not callable(lister):
        return {}
    try:
        return {
            str(item.get("field_name") or item.get("name") or ""): int(item.get("type") or 0)
            for item in lister()
            if str(item.get("field_name") or item.get("name") or "")
        }
    except Exception:
        return {}


def _summary_date_value(value: str, field_type: int) -> Any:
    if field_type != 5:
        return value
    match = re.search(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})", value)
    if not match:
        return value
    from datetime import datetime
    from zoneinfo import ZoneInfo

    moment = datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)), tzinfo=ZoneInfo("Asia/Shanghai"))
    return int(moment.timestamp() * 1000)


def _summary_quantity_value(value: str, field_type: int) -> Any:
    if field_type != 2:
        return value
    match = re.search(r"-?\d+(?:\.\d+)?", value)
    if not match:
        return value
    parsed = number(match.group(0))
    return int(parsed) if parsed is not None and float(parsed).is_integer() else parsed


def _summary_price_values(final_price: str, field_types: dict[str, int]) -> dict[str, Any]:
    parsed = number(final_price)
    values: dict[str, Any] = {}
    if FINAL_PRICE_NUMERIC_FIELD in field_types:
        values[FINAL_PRICE_NUMERIC_FIELD] = parsed if parsed is not None else final_price
    price_type = field_types.get("最终价格", 0)
    if price_type == 2:
        values["最终价格"] = parsed if parsed is not None else final_price
    elif "最终价格" in field_types or not field_types:
        values["最终价格"] = str(final_price or "")
    return values


def _followup_context(inquiry_id: str, main_fields: dict[str, Any], rows: list[dict[str, Any]], config: dict[str, Any], forwarded_suppliers: list[str], recent_internal_messages: list[str] | None = None) -> dict[str, Any]:
    """功能：执行“ followup context”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、main_fields、rows、config、forwarded_suppliers、recent_internal_messages；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {"inquiry_id": inquiry_id, "main": {"status": str(main_fields.get("状态") or ""), "shipping_method": str(main_fields.get("运输方式") or ""), "price_recommendation": str(main_fields.get("价格推荐") or ""), "time_recommendation": str(main_fields.get("时效推荐") or "")}, "suppliers": [{"supplier": field_text(row, "供应商名称"), "quote_status": field_text(row, "报价状态"), "missing_fields": field_text(row, "缺失字段"), "is_transport_change": field_text(row, "是否运输方式变更"), "original_shipping_method": field_text(row, "原运输方式"), "suggested_shipping_method": field_text(row, "供应商建议运输方式"), "shipping_method": field_text(row, "运输方式"), "is_anomaly": field_text(row, "是否异常")} for row in rows], "forwarded_suppliers": forwarded_suppliers, "known_suppliers": forwarded_suppliers, "supplier_aliases": config.get("supplier_aliases", {}), "recent_internal_messages": recent_internal_messages or []}


def _recent_internal_messages(ledger: BitableClient, inquiry_id: str, topic_id: str) -> list[str]:
    """功能：执行“ recent internal messages”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、inquiry_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    messages: list[str] = []
    finder = getattr(ledger, "find_records_by_field", None)
    records = finder("询价ID", inquiry_id) if callable(finder) else ledger.list_records(page_size=500)
    for record in records:
        if field_text(record, "询价ID") != inquiry_id or field_text(record, "群类型") != "内部群":
            continue
        if field_text(record, "internal_topic_id") != topic_id:
            continue
        raw = field_text(record, "原始消息内容").strip()
        if raw:
            messages.append(raw)
    return messages[-12:]


def _explicitly_selected_final_suppliers(raw_text: str, candidates: list[str], aliases: dict[str, str]) -> list[str]:
    """功能：执行“ explicitly selected final suppliers”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text、candidates、aliases；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    selected: list[str] = []
    labels: list[tuple[str, str]] = [(company, company) for company in candidates]
    for alias, target in aliases.items():
        canonical = next((company for company in candidates if company.casefold() == str(target).casefold()), "")
        if canonical:
            labels.append((str(alias), canonical))
    for label, company in labels:
        if not label:
            continue
        pattern = rf"(?:^|[\s，,。；;、])确认选择\s*{re.escape(label)}(?=$|[\s，,。；;、])"
        if re.search(pattern, raw_text, flags=re.IGNORECASE) and company not in selected:
            selected.append(company)
    return selected


def _explicitly_confirmed_transport_changes(raw_text: str, pending: list[dict[str, Any]], aliases: dict[str, str]) -> list[tuple[str, str]]:
    """功能：执行“ explicitly confirmed transport changes”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text、pending、aliases；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    confirmed: list[tuple[str, str]] = []
    companies = list(dict.fromkeys(field_text(row, "供应商名称") for row in pending if field_text(row, "供应商名称")))
    labels: list[tuple[str, str]] = [(company, company) for company in companies]
    for alias, target in aliases.items():
        canonical = next((company for company in companies if company.casefold() == str(target).casefold()), "")
        if canonical:
            labels.append((str(alias), canonical))
    for row in pending:
        company = field_text(row, "供应商名称")
        method = field_text(row, "供应商建议运输方式") or field_text(row, "运输方式")
        if not company or not method:
            continue
        for label, canonical in labels:
            if canonical != company or not label:
                continue
            pattern = rf"(?:^|[\s，,。；;、])确认运输方式\s*{re.escape(label)}\s+{re.escape(method)}(?=$|[\s，,。；;、])"
            if re.search(pattern, raw_text, flags=re.IGNORECASE) and (company, method) not in confirmed:
                confirmed.append((company, method))
    return confirmed


def _normalize_followup_action(action: dict[str, Any], raw_text: str, rows: list[dict[str, Any]], config: dict[str, Any], forwarded_suppliers: list[str]) -> dict[str, Any]:
    """功能：执行“ normalize followup action”对应的既有处理步骤，不改变调用约定。

关键参数：action、raw_text、rows、config、forwarded_suppliers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    candidates = list(dict.fromkeys(item for item in forwarded_suppliers if item))
    aliases = config.get("supplier_aliases", {}) if isinstance(config.get("supplier_aliases"), dict) else {}
    explicitly_selected = _explicitly_selected_final_suppliers(raw_text, candidates, aliases)
    if len(explicitly_selected) == 1:
        company = explicitly_selected[0]
        return {**action, "action": "confirm_final_supplier", "company": company, "target_supplier": company, "reason": "explicit_internal_supplier_selection"}
    if len(explicitly_selected) > 1:
        return {**action, "action": "unclear", "reason": "multiple_explicit_final_supplier_selections"}
    pending = [row for row in rows if field_text(row, "是否运输方式变更") == "是"]
    explicitly_confirmed_transport = _explicitly_confirmed_transport_changes(raw_text, pending, aliases)
    if len(explicitly_confirmed_transport) == 1:
        company, method = explicitly_confirmed_transport[0]
        return {**action, "action": "confirm_transport_change", "company": company, "method": method, "reason": "explicit_internal_transport_confirmation"}
    if len(explicitly_confirmed_transport) > 1:
        return {**action, "action": "unclear", "reason": "multiple_explicit_transport_confirmations"}
    name = str(action.get("action") or "").strip()
    if name == "unclear" or str(action.get("confidence") or "").lower() == "low":
        return {**action, "action": "unclear"}
    names = list(dict.fromkeys([*candidates, *(field_text(row, "供应商名称") for row in rows if field_text(row, "供应商名称"))]))
    supplied = str(action.get("target_supplier") or action.get("company") or action.get("supplier") or "").strip()
    canonical = next((item for item in names if item.casefold() == supplied.casefold()), "")
    if not canonical and supplied:
        mapped = str(aliases.get(supplied) or aliases.get(supplied.casefold()) or "")
        canonical = next((item for item in names if item == mapped), "")
    if not canonical:
        mentioned = [item for item in names if item.casefold() in raw_text.casefold() or any(str(alias).casefold() in raw_text.casefold() and str(target) == item for alias, target in aliases.items())]
        if len(set(mentioned)) == 1: canonical = mentioned[0]
    if name == "confirm_final_supplier":
        return {**action, "action": "unclear", "reason": "final_selection_requires_confirm_command"}
    anomalous = [row for row in rows if field_text(row, "是否异常") == "是"]
    if not canonical and name in {"confirm_transport_change", "reject_transport_change", "ask_supplier_clarification"} and len({field_text(row, "供应商名称") for row in pending}) == 1:
        canonical = field_text(pending[0], "供应商名称")
    if not canonical and name in {"accept_anomalous_quote", "reject_anomalous_quote"} and len({field_text(row, "供应商名称") for row in anomalous}) == 1:
        canonical = field_text(anomalous[0], "供应商名称")
    if name in {"confirm_transport_change", "reject_transport_change"}:
        if name == "confirm_transport_change":
            return {**action, "action": "unclear", "reason": "transport_change_requires_confirm_command"}
        if not canonical: return {**action, "action": "unclear", "reason": "missing_supplier_for_transport_change"}
        row = next((item for item in reversed(pending) if field_text(item, "供应商名称") == canonical), None)
        method = str(action.get("method") or "").strip()
        if method in {"", "接受", "同意"}:
            method = field_text(row or {}, "供应商建议运输方式") or field_text(row or {}, "运输方式")
        return {**action, "action": name, "company": canonical, "method": method}
    if name == "ask_supplier_clarification":
        request = str(action.get("requested_next_step") or "").strip()
        if not canonical: return {**action, "action": "unclear", "reason": "missing_supplier_for_ask_supplier_clarification"}
        if not request: return {**action, "action": "unclear", "reason": "missing_requested_next_step_for_ask_supplier_clarification"}
        return {**action, "action": name, "company": canonical, "requested_next_step": request}
    if name in {"confirm_final_supplier", "accept_anomalous_quote", "reject_anomalous_quote"}:
        return {**action, "action": name, "company": canonical} if canonical else {**action, "action": "unclear", "reason": f"missing_supplier_for_{name}"}
    if name == "cancel_inquiry":
        return {**action, "action": name} if re.search(r"(?:^|[\s，,。；;])确认取消(?:询价)?(?:$|[\s，,。；;])", raw_text) else {**action, "action": "unclear", "reason": "cancel_requires_confirm_command"}
    return {**action, "action": "unclear"}


def _supplier_for_question(question: dict[str, Any], bindings: dict[str, Any]) -> str:
    """功能：执行“ supplier for question”对应的既有处理步骤，不改变调用约定。

关键参数：question、bindings；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    topic_id = str(question.get("question_topic_id") or "")
    for company, meta in (bindings.get("supplier_topics", {}) or {}).items():
        if isinstance(meta, dict) and topic_id in {str(meta.get("topic_id") or ""), str(meta.get("root_message_id") or "")}:
            return str(company)
    return ""


def _point_internal_action(action: dict[str, Any], *, forwarded_suppliers: list[str], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ point internal action”对应的既有处理步骤，不改变调用约定。

关键参数：action、forwarded_suppliers、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    candidates = list(dict.fromkeys(item for item in forwarded_suppliers if item))
    if len(candidates) == 1:
        return {**action, "target_supplier": candidates[0]}
    supplied = str(action.get("target_supplier") or action.get("supplier") or action.get("company") or "").strip()
    aliases = config.get("supplier_aliases", {}) if isinstance(config.get("supplier_aliases"), dict) else {}
    mapped = str(aliases.get(supplied) or aliases.get(supplied.casefold()) or supplied)
    canonical = next((item for item in candidates if item.casefold() == mapped.casefold()), "")
    return {**action, "target_supplier": canonical}


def _supplier_clarification_text(*, request: str, requirements: list[dict[str, Any]], raw_text: str) -> str:
    """功能：执行“ supplier clarification text”对应的既有处理步骤，不改变调用约定。

关键参数：request、requirements、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    for item in requirements:
        if item.get("type") != "max_transit_days":
            continue
        days = item.get("max_transit_days")
        if not isinstance(days, (int, float)) or days <= 0:
            continue
        display = str(int(days)) if float(days).is_integer() else str(days)
        return f"请确认是否可以在 {display} 天内送达。"
    if request and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]*", request):
        return request
    original = raw_text.strip()
    return original or "请确认是否可以满足当前询价要求。"


def _binding(ledger: BitableClient, chat_id: str, topic_id: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """功能：执行“ binding”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    candidates = []
    finder = getattr(ledger, "find_binding_records", None)
    records = finder(chat_id, topic_id) if callable(finder) else ledger.list_records(page_size=500)
    for record in records:
        bindings = field_json(record, "topic_binding_json")
        if field_text(record, "处理阶段") in INQUIRY_BINDING_STAGES and internal_topic_matches(bindings, chat_id, topic_id):
            candidates.append((record, bindings))
    candidates.sort(key=lambda item: (field_text(item[0], "脚本执行状态") != "success", field_text(item[0], "创建时间"), item[0].get("record_id", "")))
    return candidates[0] if candidates else None


def _sync_final_summary(clients: dict[str, BitableClient], inquiry_id: str, main_fields: dict[str, Any], *, supplier: str, final_price: str, final_time: str, carrier: str) -> dict[str, Any]:
    """功能：执行“ sync final summary”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id、main_fields、supplier、final_price、final_time、carrier；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    summary_table = clients.get("final_summary_table")
    if summary_table is None:
        return {"ok": True, "skipped": True, "reason": "final_summary_table_not_configured"}
    try:
        summary_table.ensure_fields()
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:500], "fields": {}}
    field_types = _summary_field_types(summary_table)
    fields = {
        "询价ID": inquiry_id,
        "SKU": str(main_fields.get("SKU") or ""),
        "发起时间": _summary_date_value(str(main_fields.get("发起时间") or ""), field_types.get("发起时间", 0)),
        "发起具体时间": str(main_fields.get("发起具体时间") or ""),
        "数量": _summary_quantity_value(str(main_fields.get("数量") or ""), field_types.get("数量", 0)),
        "运输方式": str(main_fields.get("运输方式") or ""),
        "目的地": str(main_fields.get("目的地") or ""),
        "员工确认供应商": supplier,
        "最终时效": final_time,
        "区域": str(main_fields.get("区域") or ""),
        "税费归属": str(main_fields.get("税费归属") or ""),
        "最终物流公司": carrier,
    }
    fields.update(_summary_price_values(final_price, field_types))
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        record = summary_table.upsert_by_field("询价ID", inquiry_id, fields)
        return {"ok": True, "record_id": str(record.get("record_id") or ""), "fields": fields}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:500], "fields": fields}


def _record_internal_reply_unlocked(*, clients: dict[str, BitableClient], config: dict[str, Any], chat_id: str, topic_id: str, message_id: str, sender_id: str, sender_name: str, raw_text: str, parsed_json: str = "", pending_action_record_id: str = "") -> dict[str, Any]:
    """功能：执行“ record internal reply unlocked”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、chat_id、topic_id、message_id、sender_id、sender_name、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger, main, supplier = clients["runtime_ledger"], clients["main_table"], clients["supplier_table"]
    bound = _binding(ledger, chat_id, topic_id)
    if not bound:
        finder = getattr(ledger, "find_records_by_field", None)
        failed_records = finder("internal_topic_id", topic_id) if callable(finder) else ledger.list_records(page_size=500)
        failed = next((record for record in reversed(failed_records) if field_text(record, "处理阶段") == "内部话题建单解析" and field_text(record, "脚本执行状态") == "failed" and field_text(record, "群ID") == chat_id), None)
        if failed:
            root_message_id = field_text(failed, "internal_topic_message_id") or field_text(failed, "消息ID") or message_id
            original = field_text(failed, "原始消息内容")
            combined = "\n".join(part for part in (original, raw_text) if part.strip())
            return create_inquiry(clients=clients, config=config, chat_id=chat_id, topic_id=topic_id, message_id=root_message_id, sender_id=sender_id, sender_name=sender_name, raw_text=combined, parsed_json=parsed_json)
        return {"ok": False, "ignored": True, "reason": "unbound_internal_topic"}
    created, bindings = bound
    inquiry_id = field_text(created, "询价ID")
    key = f"internal_topic_reply:{message_id}"
    finder = getattr(ledger, "find_records_by_field", None)
    idempotency_records = finder("幂等键", key) if callable(finder) else ledger.list_records(page_size=500)
    if any(field_text(record, "幂等键") == key and field_text(record, "脚本执行状态") == "success" for record in idempotency_records):
        return {"ok": True, "idempotent": True, "inquiry_id": inquiry_id}
    main_row = main.find_one_by_field("id", inquiry_id)
    if not main_row:
        return {"ok": False, "ignored": True, "reason": "main_record_not_found", "inquiry_id": inquiry_id}
    if field_text(main_row, "订单阶段") == "CANCELED" or field_text(main_row, "状态") == "已取消":
        result = {"ok": True, "ignored": True, "reason": "inquiry_cancelled", "inquiry_id": inquiry_id}
        ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-internal-cancelled-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "发送人ID": sender_id, "发送人名称": sender_name, "原始消息内容": raw_text, "处理阶段": "已取消订单内部消息审计", "脚本执行状态": "success", "幂等键": key, "脚本输出摘要": result, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id})
        append_event(inquiry_id, event_key=key, operation="internal_reply", actor="internal", raw_text=raw_text, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "sender_id": sender_id})
        return result
    if field_text(main_row, "订单阶段") in {"SELECTED", "HUMAN_HANDOFF"}:
        result = {"ok": True, "ignored": True, "reason": "inquiry_human_handoff", "inquiry_id": inquiry_id}
        ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-internal-handoff-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "发送人ID": sender_id, "发送人名称": sender_name, "原始消息内容": raw_text, "处理阶段": "人工接手订单内部消息审计", "脚本执行状态": "success", "幂等键": key, "脚本输出摘要": result, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id})
        append_event(inquiry_id, event_key=key, operation="internal_reply", actor="internal", raw_text=raw_text, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "sender_id": sender_id})
        return result
    finder = getattr(supplier, "find_records_by_field", None)
    supplier_rows = finder("询价ID", inquiry_id) if callable(finder) else [row for row in supplier.list_records(page_size=500) if field_text(row, "询价ID") == inquiry_id]
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        action = json.loads(parsed_json) if parsed_json else None
        pending = ActiveInquiryStore().open_questions(inquiry_id, "internal")
        forwarded_suppliers = list(effective_supplier_branches(
            inquiry_id=inquiry_id,
            bindings=bindings,
            include_wecom_forms=bool(config.get("features", {}).get("wecom_inquiry_form")),
        ))
        pending_with_targets = [{**item, "supplier": _supplier_for_question(item, bindings)} for item in pending]
        if action is None:
            with runtime_ledger_token_audit(ledger, inquiry_id=inquiry_id, message_id=message_id, chat_id=chat_id, stage="内部话题统一解析"):
                action = parse_internal_topic_reply(raw_text, _followup_context(inquiry_id, main_row.get("fields", {}), supplier_rows, config, forwarded_suppliers, _recent_internal_messages(ledger, inquiry_id, topic_id)), pending_with_targets)
    except Exception as exc:
        return {"ok": False, "action": "needs_human", "reason": "llm_parse_failed", "error": str(exc)[:500], "inquiry_id": inquiry_id}
    _update_internal_action(ledger, pending_action_record_id, {"LLM输出JSON": action})
    action = _point_internal_action(action, forwarded_suppliers=forwarded_suppliers, config=config)
    if str(action.get("question_event") or "") == "question_answered":
        question = next((item for item in pending_with_targets if str(item.get("question_id") or "") == str(action.get("question_id") or "")), {})
        if not question or not str(action.get("target_supplier") or "") or str(question.get("supplier") or "") != str(action.get("target_supplier") or ""):
            action = {**action, "question_event": "no_event", "question_id": "", "answer_text": "", "reason": "ambiguous_or_mismatched_question_target"}
    question_tracking = track_internal_answer(inquiry_id=inquiry_id, message_id=message_id, chat_id=chat_id, topic_id=topic_id, bindings=bindings, parsed=action) if bool(config.get("features", {}).get("question_tracking")) else {"event": "disabled"}
    action = _normalize_followup_action(action, raw_text, supplier_rows, config, forwarded_suppliers)
    action_name = str(action.get("action") or "")
    question_delivery: dict[str, Any] | None = None
    question_supplier = ""
    if question_tracking.get("event") == "question_answered":
        supplier_name, supplier_meta = "", {}
        for company, meta in (bindings.get("supplier_topics", {}) or {}).items():
            if str(meta.get("topic_id") or "") == str(question_tracking.get("supplier_topic_id") or "") or str(meta.get("root_message_id") or "") == str(question_tracking.get("supplier_topic_id") or ""):
                supplier_name, supplier_meta = str(company), dict(meta)
                break
        if not supplier_meta:
            return {"ok": False, "action": "question_answered", "reason": "supplier_topic_not_found", "inquiry_id": inquiry_id, "question_tracking": question_tracking}
        target = {"chat_id": str(supplier_meta.get("chat_id") or ""), "topic_id": str(supplier_meta.get("topic_id") or supplier_meta.get("root_message_id") or "")}
        root = str(supplier_meta.get("root_message_id") or target["topic_id"])
        question_supplier = supplier_name
        question_delivery = deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=message_id, target_chat_id=target["chat_id"], root_message_id=root, purpose="supplier_question_answer", supplier=supplier_name, facts={"answer": question_tracking.get("answer_text", "")})
        if question_delivery.get("ok"):
            append_branch_message(inquiry_id, supplier_name, message_id=message_id, name="客户", content=str(question_tracking.get("answer_text") or ""), kind="internal_forwarded")

    def audit(stage: str, status: str, summary: dict[str, Any]) -> None:
        """功能：执行“audit”对应的既有处理步骤，不改变调用约定。

关键参数：stage、status、summary；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-internal-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "发送人ID": sender_id, "发送人名称": sender_name, "原始消息内容": raw_text, "处理阶段": stage, "LLM输出JSON": action, "脚本执行状态": status, "幂等键": key, "脚本输出摘要": summary, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id})
        append_event(inquiry_id, event_key=key, operation=stage, actor="internal", raw_text=raw_text, analysis=action, result={"status": status, "summary": summary}, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "sender_id": sender_id})

    def supplier_meta(company: str) -> dict[str, Any]:
        """功能：执行“supplier meta”对应的既有处理步骤，不改变调用约定。

关键参数：company；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        value = (bindings.get("supplier_topics") or {}).get(company, {})
        return value if isinstance(value, dict) else {}

    def internal_target() -> dict[str, str]:
        """功能：执行“internal target”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        internal = bindings.get("internal_topic", {}) if isinstance(bindings.get("internal_topic"), dict) else {}
        return {"chat_id": str(internal.get("chat_id") or chat_id), "topic_id": str(internal.get("root_message_id") or internal.get("topic_id") or topic_id)}

    def internal_intent(purpose: str, company: str = "", facts: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """功能：执行“internal intent”对应的既有处理步骤，不改变调用约定。

关键参数：purpose、company、facts；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return []

    if action_name == "cancel_inquiry":
        workflow = ActiveInquiryStore().transition_workflow(inquiry_id, event="cancel_inquiry", inquiry_state="CANCELED", suppliers=[field_text(row, "供应商名称") for row in supplier_rows])
        if not workflow.get("ok"):
            return {"ok": False, "ignored": True, "reason": workflow.get("reason", "invalid_workflow_transition"), "inquiry_id": inquiry_id}
        main.update_record(main_row["record_id"], {
            "状态": "已取消", "订单阶段": "CANCELED", "订单状态说明": "已由内部员工取消询价",
            "价格推荐": "", "时效推荐": "", "员工确认供应商": "", "最终价格": "", "最终时效": "", "最终物流公司": "",
        })
        cancelled_suppliers: list[str] = []
        for row in supplier_rows:
            supplier.update_record(row["record_id"], {"供应商状态码": "CANCELED", "报价状态": "询价已取消"})
            cancelled_suppliers.append(field_text(row, "供应商名称"))
        store_result = ActiveInquiryStore().cancel_inquiry(inquiry_id)
        form_closure = close_forms_for_inquiry(inquiry_id=inquiry_id, gateway=WecomFormGateway(main.feishu)) if bool(config.get("features", {}).get("wecom_inquiry_form")) else {"ok": True, "skipped": True}
        internal = bindings.get("internal_topic", {}) if isinstance(bindings.get("internal_topic"), dict) else {}
        deliveries: list[dict[str, Any]] = []
        internal_root = str(internal.get("root_message_id") or internal.get("topic_id") or "")
        if internal_root:
            deliveries.append(deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=message_id, target_chat_id=str(internal.get("chat_id") or chat_id), root_message_id=internal_root, purpose="internal_inquiry_cancelled", facts={"internal_chat_id": str(internal.get("chat_id") or chat_id)}))
        for company, meta in (bindings.get("supplier_topics", {}) or {}).items():
            if not isinstance(meta, dict):
                continue
            root = str(meta.get("root_message_id") or meta.get("topic_id") or "")
            if not root:
                continue
            delivery = deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=message_id, target_chat_id=str(meta.get("chat_id") or ""), root_message_id=root, purpose="supplier_inquiry_cancelled", supplier=str(company), facts={"internal_chat_id": str(internal.get("chat_id") or chat_id)})
            deliveries.append(delivery)
            if delivery.get("ok"):
                append_branch_message(inquiry_id, str(company), message_id=message_id, name="客户", content="本次询价已取消，请勿继续报价。", kind="internal_forwarded")
        summary = {"cancelled_suppliers": cancelled_suppliers, "store": store_result, "deliveries": deliveries, "form_closure": form_closure}
        audit("内部话题员工取消询价", "success", summary)
        return {"ok": True, "inquiry_id": inquiry_id, "action": action_name, **summary}

    if action_name == "confirm_transport_change":
        company = str(action.get("company") or "")
        pending = next((row for row in reversed(supplier_rows) if field_text(row, "供应商名称") == company and field_text(row, "是否运输方式变更") == "是"), None)
        method = str(action.get("method") or field_text(pending or {}, "供应商建议运输方式") or field_text(pending or {}, "运输方式") or "")
        if not method or (not pending and not (question_delivery and company == question_supplier)):
            return {"ok": False, "ignored": True, "reason": "transport_change_not_found", "inquiry_id": inquiry_id, "company": company}
        branch = effective_supplier_branches(
            inquiry_id=inquiry_id,
            bindings=bindings,
            include_wecom_forms=bool(config.get("features", {}).get("wecom_inquiry_form")),
        ).get(company, {})
        if branch.get("kind") == "wecom_form":
            branches = effective_supplier_branches(
                inquiry_id=inquiry_id,
                bindings=bindings,
                include_wecom_forms=True,
            )
            if len(branches) == 1:
                action_name = "confirm_final_supplier"
                action = {**action, "action": action_name, "company": company}
            else:
                updates = refresh_status(clients, include_wecom_forms=True)
                target = internal_target()
                comparison_rows = []
                for row in supplier_rows:
                    shipping_method = field_text(row, "供应商建议运输方式") if field_text(row, "是否运输方式变更") == "是" else field_text(row, "运输方式")
                    quote_status = field_text(row, "报价状态") or "待报价"
                    anomaly = field_text(row, "是否异常") == "是"
                    comparison_rows.append({
                        "supplier": field_text(row, "供应商名称") or "未知供应商",
                        "shipping_method": shipping_method or "未填写",
                        "total_price": (field_text(row, "标准价") or field_text(row, "计算总价") or "待补充") + (" RMB" if field_text(row, "标准价") or field_text(row, "计算总价") else ""),
                        "transit": field_text(row, "时效") or "待补充",
                        "status": "报价异常，需先确认" if anomaly else quote_status,
                    })
                delivery = deliver_notification(
                    clients=clients, inquiry_id=inquiry_id, source_message_id=message_id,
                    target_chat_id=target["chat_id"], root_message_id=target["topic_id"],
                    purpose="internal_wecom_transport_change_comparison",
                    facts={"supplier": company, "shipping_method": method, "comparison_rows": comparison_rows, "internal_chat_id": target["chat_id"]},
                ) if target["topic_id"] else {"ok": False, "reason": "internal_topic_missing"}
                summary = {"company": company, "confirmed_method": method, "channel": "wecom_form", "main_update": updates, "comparison_delivery": delivery, "question_tracking": question_tracking, "question_delivery": question_delivery}
                audit("内部话题确认企业微信替代方案并等待比价", "success", summary)
                return {"ok": True, "inquiry_id": inquiry_id, "action": "wecom_transport_change_accepted_for_comparison", **summary}
        if branch.get("kind") != "wecom_form":
            new_order = create_transport_change_inquiry(clients=clients, config=config, source_binding={"parsed": field_json(created, "LLM输出JSON"), "bindings": bindings}, source_inquiry_id=inquiry_id, company=company, shipping_method=method, source_message_id=message_id, sender_id=sender_id, sender_name=sender_name, raw_text=raw_text)
            if not new_order.get("ok"):
                return {"ok": False, "reason": new_order.get("reason", "transport_change_create_failed"), "inquiry_id": inquiry_id, "company": company}
            intents: list[dict[str, Any]] = []
            summary = {"company": company, "confirmed_method": method, "new_inquiry": new_order, "question_tracking": question_tracking, "question_delivery": question_delivery, "speech_intents": intents}
            audit("内部话题员工确认运输方式", "success", summary)
            return {"ok": True, "inquiry_id": inquiry_id, "action": "transport_change_inquiry_created", **summary}

    if question_delivery is not None:
        summary = {**question_tracking, "supplier": question_supplier, "delivery": question_delivery}
        audit("内部回答供应商问题", "success", summary)
        return {"ok": True, "action": "question_answered", "inquiry_id": inquiry_id, "question_tracking": question_tracking, "delivery": question_delivery}

    if action_name in {"reject_transport_change", "ask_supplier_clarification"}:
        company = str(action.get("company") or "")
        meta = supplier_meta(company); target = {"chat_id": str(meta.get("chat_id") or ""), "topic_id": str(meta.get("topic_id") or meta.get("root_message_id") or "")}
        if not target["topic_id"]:
            branch = effective_supplier_branches(
                inquiry_id=inquiry_id,
                bindings=bindings,
                include_wecom_forms=bool(config.get("features", {}).get("wecom_inquiry_form")),
            ).get(company, {})
            if branch.get("kind") == "wecom_form":
                reason = "wecom_supplier_requires_manual_followup" if action_name == "ask_supplier_clarification" else "wecom_transport_change_rejected_internally"
                summary = {"company": company, "channel": "wecom_form", "reason": reason, "outbound": []}
                audit("企业微信供应商人工跟进" if action_name == "ask_supplier_clarification" else "内部话题拒绝企业微信替代方案", "success", summary)
                return {"ok": True, "inquiry_id": inquiry_id, "action": reason, **summary}
            return {"ok": False, "ignored": True, "reason": "supplier_topic_not_found", "inquiry_id": inquiry_id, "company": company}
        purpose = "supplier_transport_change_rejection" if action_name == "reject_transport_change" else "supplier_clarification_request"
        request = str(action.get("requested_next_step") or "").strip()
        requirements = extract_internal_requirements(raw_text) if action_name == "ask_supplier_clarification" else []
        if requirements:
            bindings["internal_requirements_json"] = merge_internal_requirements(bindings.get("internal_requirements_json"), requirements)
            ledger.update_record(created["record_id"], {"topic_binding_json": json.dumps(bindings, ensure_ascii=False)})
        method = str(action.get("method") or "")
        intents: list[dict[str, Any]] = []
        outbound = []
        if not intents:
            body = (
                f"内部暂不接受{method or '该运输方式'}，请{request or '提供其他可行方案'}。"
                if action_name == "reject_transport_change"
                else _supplier_clarification_text(request=request, requirements=requirements, raw_text=raw_text)
            )
            text = f"询价ID：{inquiry_id}\n{body}"
            sent = main.feishu.reply_in_topic(str(meta.get("root_message_id") or target["topic_id"]), text); outbound = [{"supplier": company, "message_id": str(sent.get("message_id") or "")}]
            append_branch_message(inquiry_id, company, message_id=message_id, name="客户", content=text.split("\n", 1)[-1], kind="internal_forwarded")
        summary = {"company": company, "requested_next_step": request, "internal_requirements": requirements, "supplier_followup_message_id": outbound[0]["message_id"] if outbound else "", "speech_intents": intents, "outbound": outbound}
        audit("内部话题员工拒绝运输方式变更" if action_name == "reject_transport_change" else "内部话题员工要求供应商补充", "success", summary)
        return {"ok": True, "inquiry_id": inquiry_id, "action": action_name, **summary}

    if action_name == "accept_anomalous_quote":
        company = str(action.get("company") or ""); chosen = next((row for row in supplier_rows if field_text(row, "供应商名称") == company), None)
        if not chosen:
            return {"ok": False, "ignored": True, "reason": "supplier_row_not_found", "inquiry_id": inquiry_id, "company": company}
        supplier.update_record(chosen["record_id"], {"是否异常": "无", "异常原因": f"已由{sender_name or sender_id or '未知员工'}人工接受异常报价：{field_text(chosen, '异常原因')}"})
        store_price_anomaly_baseline({**chosen.get("fields", {}), "询价ID": inquiry_id})
        update = refresh_status(clients, include_wecom_forms=bool(config.get("features", {}).get("wecom_inquiry_form")))
        price = field_text(chosen, "标准价") or field_text(chosen, "计算总价")
        intents = internal_intent("internal_anomaly_accepted", company, {"standard_price": price})
        summary = {"company": company, "accepted_anomaly": True, "standard_price": price, "main_update": update, "speech_intents": intents}
        audit("内部话题员工接受异常报价", "success", summary)
        return {"ok": True, "inquiry_id": inquiry_id, "action": action_name, **summary}

    if action_name == "reject_anomalous_quote":
        company = str(action.get("company") or ""); chosen = next((row for row in reversed(supplier_rows) if field_text(row, "是否异常") == "是" and (not company or field_text(row, "供应商名称") == company)), None)
        if not chosen:
            return {"ok": False, "ignored": True, "reason": "anomalous_quote_not_found", "inquiry_id": inquiry_id, "company": company}
        company = company or field_text(chosen, "供应商名称"); summary = {"company": company, "standard_price": field_text(chosen, "标准价") or field_text(chosen, "计算总价"), "anomaly_reason": field_text(chosen, "异常原因"), "speech_intents": internal_intent("internal_anomaly_rejected", company, {"anomaly_reason": field_text(chosen, "异常原因")})}
        audit("内部话题员工拒绝异常报价", "success", summary)
        return {"ok": True, "inquiry_id": inquiry_id, "action": action_name, **summary}

    if action_name != "confirm_final_supplier":
        return {"ok": False, "ignored": True, "reason": "unsupported_internal_action", "inquiry_id": inquiry_id, "action": action.get("action", "")}
    company = str(action.get("company") or action.get("supplier") or "")
    chosen = next((row for row in supplier_rows if field_text(row, "供应商名称") == company), None)
    if not chosen:
        return {"ok": False, "ignored": True, "reason": "supplier_row_not_found", "inquiry_id": inquiry_id, "company": company}
    if field_text(chosen, "报价状态") != "已报价":
        return {"ok": False, "ignored": True, "reason": "supplier_quote_not_ready", "inquiry_id": inquiry_id, "company": company, "quote_status": field_text(chosen, "报价状态")}
    if field_text(chosen, "是否异常") == "是":
        accepted_by = sender_name or sender_id or "未知员工"
        supplier.update_record(chosen["record_id"], {"是否异常": "无", "异常原因": f"已由{accepted_by}人工接受异常报价：{field_text(chosen, '异常原因')}"})
        store_price_anomaly_baseline({**chosen.get("fields", {}), "询价ID": inquiry_id})
        chosen = {"record_id": chosen["record_id"], "fields": {**chosen.get("fields", {}), "是否异常": "无"}}
    final_price = field_text(chosen, "计算总价") or field_text(chosen, "整票价") or field_text(chosen, "标准价")
    final_time, carrier = field_text(chosen, "时效"), field_text(chosen, "物流公司")
    workflow = ActiveInquiryStore().transition_workflow(inquiry_id, event="final_selection", inquiry_state="HUMAN_HANDOFF", suppliers=[field_text(row, "供应商名称") for row in supplier_rows])
    if not workflow.get("ok"):
        return {"ok": False, "ignored": True, "reason": workflow.get("reason", "invalid_workflow_transition"), "inquiry_id": inquiry_id}
    main.update_record(main_row["record_id"], {"状态": "已完成", "订单阶段": "HUMAN_HANDOFF", "订单状态说明": f"已选择最终供应商 {company}，已转人工接手", "员工确认供应商": company, "最终价格": final_price, "最终时效": final_time, "最终物流公司": carrier})
    form_closure = close_forms_for_inquiry(inquiry_id=inquiry_id, gateway=WecomFormGateway(main.feishu)) if bool(config.get("features", {}).get("wecom_inquiry_form")) else {"ok": True, "skipped": True}
    summary_sync = _sync_final_summary(clients, inquiry_id, main_row.get("fields", {}), supplier=company, final_price=final_price, final_time=final_time, carrier=carrier)
    target = internal_target()
    completion_delivery = deliver_notification(
        clients=clients, inquiry_id=inquiry_id, source_message_id=message_id,
        target_chat_id=target["chat_id"], root_message_id=target["topic_id"],
        purpose="internal_inquiry_completed", facts={
            "supplier": company, "final_price": final_price, "final_time": final_time,
            "carrier": carrier, "internal_chat_id": target["chat_id"],
        },
    ) if target["topic_id"] else {"ok": False, "reason": "internal_topic_missing"}
    intents: list[dict[str, Any]] = []
    ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-internal-final-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "发送人ID": sender_id, "发送人名称": sender_name, "原始消息内容": raw_text, "处理阶段": "内部话题员工确认最终供应商", "LLM输出JSON": action, "字段完整性": "完整", "脚本执行状态": "success", "幂等键": key, "脚本输出摘要": {"company": company, "final_price": final_price, "final_time": final_time, "final_carrier": carrier, "final_summary_sync": summary_sync, "completion_delivery": completion_delivery, "speech_intents": intents}, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id})
    return {"ok": True, "inquiry_id": inquiry_id, "action": "confirm_final_supplier", "company": company, "final_price": final_price, "final_time": final_time, "final_carrier": carrier, "final_summary_sync": summary_sync, "completion_delivery": completion_delivery, "form_closure": form_closure, "speech_intents": intents}


def record_internal_reply(**kwargs: Any) -> dict[str, Any]:
    """功能：执行“record internal reply”对应的既有处理步骤，不改变调用约定。

关键参数：**kwargs；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    clients = kwargs["clients"]
    ledger = clients["runtime_ledger"]
    recovery_record_id = str(kwargs.pop("_recovery_record_id", "") or "")
    bound = _binding(ledger, str(kwargs.get("chat_id") or ""), str(kwargs.get("topic_id") or ""))
    if not bound:
        return _record_internal_reply_unlocked(**kwargs)
    inquiry_id = field_text(bound[0], "询价ID")
    message_id = str(kwargs.get("message_id") or "")
    key = f"internal_topic_reply:{message_id}"
    pending_record_id = recovery_record_id
    if not pending_record_id:
        finder = getattr(ledger, "find_records_by_field", None)
        prior = finder("幂等键", key) if callable(finder) else ledger.list_records(page_size=500)
        if any(field_text(record, "幂等键") == key and field_text(record, "脚本执行状态") == "success" for record in prior):
            return {"ok": True, "idempotent": True, "inquiry_id": inquiry_id}
        pending = ledger.create_record({
            "技术记录ID": f"tech-{inquiry_id}-internal-pending-{message_id[-8:]}", "询价ID": inquiry_id,
            "消息ID": message_id, "群ID": str(kwargs.get("chat_id") or ""), "群类型": "内部群",
            "发送人ID": str(kwargs.get("sender_id") or ""), "发送人名称": str(kwargs.get("sender_name") or ""),
            "原始消息内容": str(kwargs.get("raw_text") or ""), "处理阶段": INTERNAL_ACTION_STAGE,
            "脚本执行状态": "PENDING", "幂等键": key, "恢复尝试次数": 0,
            "internal_topic_id": str(kwargs.get("topic_id") or ""), "internal_topic_message_id": message_id,
            "internal_topic_chat_id": str(kwargs.get("chat_id") or ""),
        })
        pending_record_id = str(pending.get("record_id") or "")
    try:
        with runtime_lease(f"inquiry:{inquiry_id}") as lease:
            if not lease["acquired"]:
                return {"ok": False, "ignored": True, "reason": "inquiry_busy", "inquiry_id": inquiry_id}
            result = _record_internal_reply_unlocked(**kwargs, pending_action_record_id=pending_record_id)
    except Exception as exc:
        result = {"ok": False, "reason": "internal_action_execution_failed", "error": str(exc)[:500], "inquiry_id": inquiry_id}
    # A busy inquiry is transient: preserve PENDING so process_recovery can retry it.
    if result.get("ignored") and result.get("reason") == "inquiry_busy":
        return result
    if result.get("ok") or result.get("ignored"):
        _update_internal_action(ledger, pending_record_id, {"脚本执行状态": "success" if result.get("ok") else "ignored", "脚本输出摘要": result})
        return result
    source = next((record for record in ledger.list_records(page_size=500) if str(record.get("record_id") or "") == pending_record_id), {})
    attempts = int(field_text(source, "恢复尝试次数") or 0) + 1
    _update_internal_action(ledger, pending_record_id, {"脚本执行状态": "HUMAN_REQUIRED" if attempts >= MAX_INTERNAL_ACTION_ATTEMPTS else "FAILED", "恢复尝试次数": attempts, "错误信息": str(result.get("error") or result.get("reason") or "internal_action_failed")[:500], "脚本输出摘要": result})
    return result
