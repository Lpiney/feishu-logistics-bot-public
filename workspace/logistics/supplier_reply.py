"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from bitable_client import BitableClient
from llm_parser import parse_supplier_branch_history
from active_inquiry_store import ActiveInquiryStore
from logistics_runtime.topic_routing import supplier_topic_match

from .anomaly import detect_price_anomaly_against_baseline
from .context import field_json, field_text
from .inquiry_bindings import INQUIRY_BINDING_STAGES
from .quote_normalizer import normalize_quote, project_quote_for_supplier_text_table
from .quote_rules import transit_time_sort_days
from .questions import track_supplier_question
from .notifications import deliver_notification
from .token_audit import runtime_ledger_token_audit
from .inquiry_audit import append_event
from .shadow_sqlite import append_branch_message, branch_messages, record_branch_analysis
from .shadow_sqlite import runtime_lease
from .shadow_sqlite import price_anomaly_baseline, store_price_anomaly_baseline
from .supplier_branches import effective_supplier_branches
from .exchange_rates import rate_display


def _processing_date() -> date:
    """功能：执行“ processing date”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(ZoneInfo("Asia/Shanghai")).date()


def _binding(ledger: BitableClient, chat_id: str, topic_id: str) -> tuple[dict[str, Any], dict[str, Any], str] | None:
    """功能：执行“ binding”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    candidates = []
    finder = getattr(ledger, "find_binding_records", None)
    records = finder(chat_id, topic_id) if callable(finder) else ledger.list_records(page_size=500)
    for record in records:
        if field_text(record, "处理阶段") not in INQUIRY_BINDING_STAGES:
            continue
        bindings = field_json(record, "topic_binding_json")
        match = supplier_topic_match(bindings, chat_id, topic_id)
        if match:
            candidates.append((record, bindings, match[0]))
    candidates.sort(key=lambda item: (field_text(item[0], "脚本执行状态") != "success", field_text(item[0], "创建时间"), item[0].get("record_id", "")))
    return candidates[0] if candidates else None


def _main_updates(supplier_rows: list[dict[str, Any]], supplier_count: int) -> dict[str, str]:
    """功能：执行“ main updates”对应的既有处理步骤，不改变调用约定。

关键参数：supplier_rows、supplier_count；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    replied = {
        field_text(row, "供应商名称")
        for row in supplier_rows
        if field_text(row, "报价状态") in {"已报价", "无服务"}
    }
    timed_out = {
        field_text(row, "供应商名称")
        for row in supplier_rows
        if field_text(row, "报价状态") == "部分回复超时"
        or (
            field_text(row, "报价状态") == "供应商未回复"
            and field_text(row, "供应商状态码") == "TIMEOUT"
        )
    }
    partial = {
        field_text(row, "供应商名称")
        for row in supplier_rows
        if field_text(row, "报价状态") == "部分报价"
    }
    settled = replied | timed_out
    all_replied = supplier_count and len(replied) >= supplier_count
    all_settled = supplier_count and len(settled) >= supplier_count
    status = "已收齐" if all_replied else "已收口" if all_settled else "未完成"
    prices = [row for row in supplier_rows if field_text(row, "报价状态") == "已报价" and field_text(row, "计算总价") and field_text(row, "是否异常") != "是"]
    cheapest = min(prices, key=lambda row: float(field_text(row, "计算总价"))) if prices else None
    times = [row for row in prices if transit_time_sort_days(field_text(row, "时效")) is not None]
    fastest = min(times, key=lambda row: transit_time_sort_days(field_text(row, "时效")) or 999999) if times else None
    # 没有部分报价时保持员工已熟悉的进度文案；只有确实存在待补充的供应商，
    # 才额外展示该状态，避免把“收到回复”误解成“已经可比较的完整报价”。
    progress = (
        f"完整回复 {len(replied)}/{supplier_count}，待补充 {len(partial)}，已超时 {len(timed_out)}"
        if partial else f"已回复 {len(replied)}/{supplier_count}，已超时 {len(timed_out)}"
    )
    description = (
        "所有供应商已回复，等待选择最终方案"
        if status == "已收齐"
        else f"询价已按超时收口：{progress}；等待选择最终方案"
        if status == "已收口"
        else f"询价进行中：{progress}"
    )
    snapshots = [field_json(row, "汇率快照JSON") for row in supplier_rows if field_json(row, "汇率快照JSON")]
    snapshot = snapshots[-1] if snapshots else {}
    currencies = set((snapshot.get("rates_to_cny") or {}).keys()) if isinstance(snapshot, dict) else set()
    exchange_display = rate_display({"rates_to_cny": snapshot.get("rates_to_cny", {}), "fetched_at": snapshot.get("fetched_at", "")}, currencies) if currencies else ""
    overview = "；".join(
        f"{field_text(row, '供应商名称')}：{field_text(row, '报价状态') or '供应商未回复'}"
        for row in supplier_rows
        if field_text(row, "供应商名称")
    )
    methods = list(dict.fromkeys(field_text(row, "运输方式") or "未填运输方式" for row in prices))
    if len(methods) > 1:
        price_parts: list[str] = []
        time_parts: list[str] = []
        for method in methods:
            method_prices = [row for row in prices if (field_text(row, "运输方式") or "未填运输方式") == method]
            method_cheapest = min(method_prices, key=lambda row: float(field_text(row, "计算总价")))
            method_times = [row for row in method_prices if transit_time_sort_days(field_text(row, "时效")) is not None]
            price_parts.append(f"{method}：{field_text(method_cheapest, '供应商名称')} {field_text(method_cheapest, '计算总价')} RMB")
            if method_times:
                method_fastest = min(method_times, key=lambda row: transit_time_sort_days(field_text(row, "时效")) or 999999)
                time_parts.append(f"{method}：{field_text(method_fastest, '供应商名称')} {field_text(method_fastest, '时效')}")
        price_recommendation = "；".join(price_parts)
        time_recommendation = "；".join(time_parts)
        if status in {"已收齐", "已收口"}:
            description = f"{description}；不同运输方式已分别比价，请员工确认最终供应商"
    else:
        price_recommendation = f"{field_text(cheapest, '供应商名称')} {field_text(cheapest, '计算总价')} RMB" if cheapest else ""
        time_recommendation = f"{field_text(fastest, '供应商名称')}：{field_text(fastest, '时效')}" if fastest else ""
    return {"进度": progress, "状态": status, "订单阶段": "ALL_REPLIED" if status == "已收齐" else "ALL_CLOSED" if status == "已收口" else "QUOTING", "订单状态说明": description, "供应商状态概览": overview, "价格推荐": price_recommendation, "时效推荐": time_recommendation, "汇率显示": exchange_display}


def inquiry_rows_after_supplier_upsert(*, snapshot_rows: list[dict[str, Any]], inquiry_id: str, persisted_row: dict[str, Any], replaced_record_id: str | None) -> list[dict[str, Any]]:
    """功能：生成可用于主表汇总的最新供应商行集合。

    关键参数：snapshot_rows 是写入前快照；persisted_row 是本次 create 或 update 后的供应商行；replaced_record_id 标识被更新的旧行。

    可能的异常：输入记录缺少既有字段时，后续汇总函数可能传播原有数据格式异常。
    """
    # 汇总不能依赖适配器是否原地修改读取快照；只允许本次持久化后的行代表该供应商当前报价。
    rows = [item for item in snapshot_rows if field_text(item, "询价ID") == inquiry_id]
    # 当更新已有供应商行时，用最新持久化结果替换同 record_id 的旧快照，避免价格和时效倒退。
    if replaced_record_id:
        return [persisted_row if item.get("record_id") == replaced_record_id else item for item in rows]
    # 当供应商首次报价时，快照中没有该行，因此把新建行追加进汇总集合。
    return [*rows, persisted_row]


def _persisted_quote_as_parsed(row: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ persisted quote as parsed”对应的既有处理步骤，不改变调用约定。

关键参数：row；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    currencies = field_json(row, "费用币种JSON")
    return {"total_price": field_text(row, "整票价"), "unit_price": field_text(row, "报价单价"), "price_unit": field_text(row, "报价单位"), "transit_days": field_text(row, "时效"), "delivery_fee": field_text(row, "派送费"), "delivery_fee_currency": currencies.get("派送费", ""), "customs_fee": field_text(row, "报关费"), "customs_fee_currency": currencies.get("报关费", ""), "insurance_fee": field_text(row, "保险费"), "insurance_fee_currency": currencies.get("保险费", ""), "other_fee": field_text(row, "其他费用"), "other_fee_currency": currencies.get("其他费用", ""), "min_charge": field_text(row, "低消金额"), "min_charge_currency": currencies.get("低消", ""), "minimum_charge_weight_kg": field_text(row, "起重重量"), "volumetric_divisor": field_text(row, "抛重系数"), "volumetric_kg_per_cbm": field_text(row, "每方折算KG"), "service_name": field_text(row, "渠道名称"), "currency": field_text(row, "货币"), "shipping_method": field_text(row, "运输方式"), "carrier": field_text(row, "物流公司"), "is_alternative": field_text(row, "是否运输方式变更") == "是"}


def _has_complete_quote_update(parsed: dict[str, Any]) -> bool:
    """功能：执行“ has complete quote update”对应的既有处理步骤，不改变调用约定。

关键参数：parsed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    price_fields = ("total_price", "total_amount", "整票价", "unit_price", "shipping_rate_per_kg", "freight_unit_price", "price", "报价单价")
    transit_fields = ("transit_days", "days", "时效")
    return (
        any(parsed.get(field) not in (None, "") for field in price_fields)
        and any(parsed.get(field) not in (None, "") for field in transit_fields)
    )


def _has_internal_business_update(previous: dict[str, Any] | None, current: dict[str, Any]) -> bool:
    """功能：执行“ has internal business update”对应的既有处理步骤，不改变调用约定。

关键参数：previous、current；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    previous_fields = previous.get("fields", {}) if isinstance(previous, dict) else {}
    useful_fields = (
        "计算总价", "整票价", "报价单价", "报价单位", "时效",
        "派送费", "报关费", "保险费", "其他费用", "低消金额",
        "起重重量", "抛重系数", "每方折算KG",
        "是否运输方式变更", "供应商建议运输方式",
    )
    if any(field_text({"fields": previous_fields}, name) != field_text({"fields": current}, name) for name in useful_fields):
        return True
    return current.get("报价状态") == "无服务" and field_text({"fields": previous_fields}, "报价状态") != "无服务"


def refresh_status(clients: dict[str, BitableClient], *, include_wecom_forms: bool = False) -> dict[str, Any]:
    """功能：执行“refresh status”对应的既有处理步骤，不改变调用约定。

关键参数：clients、include_wecom_forms；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    main, supplier, ledger = clients["main_table"], clients["supplier_table"], clients["runtime_ledger"]
    bindings_by_inquiry: dict[str, dict[str, Any]] = {}
    for record in ledger.list_records(page_size=500):
        inquiry_id = field_text(record, "询价ID")
        bindings = field_json(record, "topic_binding_json")
        if field_text(record, "处理阶段") in INQUIRY_BINDING_STAGES and inquiry_id and bindings:
            bindings_by_inquiry[inquiry_id] = bindings
    refreshed: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for row in main.list_records(page_size=500):
        inquiry_id = field_text(row, "id")
        if not inquiry_id:
            continue
        if field_text(row, "订单阶段") == "CANCELED" or field_text(row, "状态") == "已取消":
            skipped.append({"inquiry_id": inquiry_id, "reason": "inquiry_cancelled"})
            continue
        if field_text(row, "订单阶段") in {"SELECTED", "HUMAN_HANDOFF"}:
            skipped.append({"inquiry_id": inquiry_id, "reason": "inquiry_human_handoff"})
            continue
        bindings = bindings_by_inquiry.get(inquiry_id, {})
        branches = effective_supplier_branches(inquiry_id=inquiry_id, bindings=bindings, include_wecom_forms=include_wecom_forms)
        if not branches:
            skipped.append({"inquiry_id": inquiry_id, "reason": "missing_topic_binding"})
            continue
        finder = getattr(supplier, "find_records_by_field", None)
        rows = finder("询价ID", inquiry_id) if callable(finder) else [item for item in supplier.list_records(page_size=500) if field_text(item, "询价ID") == inquiry_id]
        updates = _main_updates(rows, len(branches))
        main.update_record(row["record_id"], updates)
        refreshed.append({"inquiry_id": inquiry_id, "updated": True, "progress": updates["进度"], "status": updates["状态"]})
    return {"ok": True, "refreshed_count": len(refreshed), "skipped_count": len(skipped), "refreshed": refreshed, "skipped": skipped}


def _record_supplier_reply_unlocked(*, clients: dict[str, BitableClient], config: dict[str, Any], chat_id: str, topic_id: str, message_id: str, sender_id: str, sender_name: str, raw_text: str, parsed_json: str = "") -> dict[str, Any]:
    """功能：执行“ record supplier reply unlocked”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、chat_id、topic_id、message_id、sender_id、sender_name、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger, supplier_table, main = clients["runtime_ledger"], clients["supplier_table"], clients["main_table"]
    binding = _binding(ledger, chat_id, topic_id)
    if not binding:
        return {"ok": False, "reason": "unbound_supplier_topic"}
    create_record, bindings, company = binding
    inquiry_id = field_text(create_record, "询价ID")
    main_before = main.find_one_by_field("id", inquiry_id)
    idempotency = f"supplier_reply:{chat_id}:{message_id}"
    finder = getattr(ledger, "find_records_by_field", None)
    idempotency_records = finder("幂等键", idempotency) if callable(finder) else ledger.list_records(page_size=500)
    for record in idempotency_records:
        if field_text(record, "幂等键") == idempotency and field_text(record, "脚本执行状态") == "success":
            result = {"ok": True, "idempotent": True, "inquiry_id": inquiry_id, "company": company}
            append_event(inquiry_id, event_key=idempotency, operation="supplier_reply", actor="supplier", raw_text=raw_text, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "supplier": company})
            return result
    if main_before and (field_text(main_before, "订单阶段") == "CANCELED" or field_text(main_before, "状态") == "已取消"):
        result = {"ok": True, "ignored": True, "reason": "inquiry_cancelled", "inquiry_id": inquiry_id, "company": company}
        ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-supplier-cancelled-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "供应商群", "发送人ID": sender_id, "发送人名称": sender_name, "原始消息内容": raw_text, "处理阶段": "已取消订单供应商消息审计", "脚本执行状态": "success", "幂等键": idempotency, "脚本输出摘要": result})
        append_event(inquiry_id, event_key=idempotency, operation="supplier_reply", actor="supplier", raw_text=raw_text, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "supplier": company})
        return result
    if main_before and field_text(main_before, "订单阶段") in {"SELECTED", "HUMAN_HANDOFF"}:
        result = {"ok": True, "ignored": True, "reason": "inquiry_human_handoff", "inquiry_id": inquiry_id, "company": company}
        ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-supplier-handoff-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "供应商群", "原始消息内容": raw_text, "处理阶段": "人工接手订单供应商消息审计", "脚本执行状态": "success", "幂等键": idempotency, "脚本输出摘要": result})
        append_event(inquiry_id, event_key=idempotency, operation="supplier_reply", actor="supplier", raw_text=raw_text, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "supplier": company})
        return result
    append_branch_message(inquiry_id, company, message_id=message_id, name=company, content=raw_text, kind="supplier_reply")
    history = branch_messages(inquiry_id, company)
    inquiry = field_json(create_record, "LLM输出JSON")
    inquiry["internal_requirements"] = bindings.get("internal_requirements_json", {}) if isinstance(bindings, dict) else {}

    def request_internal_help(missing_fields: list[str] | tuple[str, ...] | str) -> dict[str, Any] | None:
        """功能：执行“request internal help”对应的既有处理步骤，不改变调用约定。

关键参数：missing_fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        internal = bindings.get("internal_topic", {}) if isinstance(bindings.get("internal_topic"), dict) else {}
        internal_chat = str(internal.get("chat_id") or "")
        internal_root = str(internal.get("root_message_id") or internal.get("topic_id") or "")
        if not internal_root:
            return None
        missing_text = "、".join(missing_fields) if isinstance(missing_fields, (list, tuple)) else str(missing_fields)
        return deliver_notification(
            clients=clients, inquiry_id=inquiry_id, source_message_id=message_id,
            target_chat_id=internal_chat, root_message_id=internal_root,
            purpose="internal_supplier_help", supplier=company,
            facts={"internal_chat_id": internal_chat, "missing_fields": missing_text, "raw_text": raw_text},
        )

    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        if parsed_json:
            parsed = json.loads(parsed_json)
            # 公开入口的预解析 JSON 与 LLM 输出使用同一字段契约，不能绕过校验。
            from llm_parser import _normalize_supplier_payload
            parsed = _normalize_supplier_payload(parsed, config.get("carrier_aliases", {}))
            branch_analysis = {"parser_status": "compatibility_parsed_json"}
        else:
            processing_date = _processing_date()
            parser_context = {
                **inquiry,
                "current_date": processing_date.isoformat(),
            }
            with runtime_ledger_token_audit(ledger, inquiry_id=inquiry_id, message_id=message_id, chat_id=chat_id, stage="供应商话题回复解析"):
                parsed, branch_analysis = parse_supplier_branch_history(
                    company, history, raw_text, parser_context,
                    carrier_aliases=config.get("carrier_aliases", {}),
                )
        if parsed.get("parser_status") == "needs_human":
            raise ValueError(str(parsed.get("parser_error") or "branch_history_parse_failed"))
    except Exception as exc:
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-supplier-{message_id[-8:]}", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "供应商群", "原始消息内容": raw_text, "处理阶段": "供应商话题回复解析", "脚本执行状态": "failed", "幂等键": idempotency, "错误信息": str(exc)[:500]})
        except Exception:
            return {"ok": False, "action": "storage_unavailable", "reason": "storage_unavailable", "inquiry_id": inquiry_id}
        help_delivery = request_internal_help(["模型解析失败"])
        result = {"ok": False, "action": "needs_human", "reason": "parser_failed", "inquiry_id": inquiry_id, "help_delivery": help_delivery}
        append_event(inquiry_id, event_key=idempotency, operation="supplier_reply", actor="supplier", raw_text=raw_text, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "supplier": company})
        return result
    analysis_stored = record_branch_analysis(inquiry_id, company, message_id, branch_analysis)
    incoming_raw_text = raw_text
    incoming_parsed = dict(parsed)
    finder = getattr(supplier_table, "find_records_by_field", None)
    inquiry_rows = finder("询价ID", inquiry_id) if callable(finder) else supplier_table.list_records(page_size=500)
    existing = next((row for row in inquiry_rows if field_text(row, "询价ID") == inquiry_id and field_text(row, "供应商名称") == company), None)
    previous_quote = {"fields": dict(existing.get("fields", {}))} if existing else None
    if existing:
        history_raw_text = "\n---补充---\n".join(part for part in (field_text(existing, "原始回复内容"), incoming_raw_text) if part.strip())
        parsed = {**_persisted_quote_as_parsed(existing), **incoming_parsed}
        normalization_raw_text = incoming_raw_text if _has_complete_quote_update(incoming_parsed) else history_raw_text
    else:
        history_raw_text = incoming_raw_text
        normalization_raw_text = incoming_raw_text
    fields, missing = normalize_quote(parsed=parsed, inquiry=inquiry, config=config, message_id=message_id, chat_id=chat_id, topic_id=topic_id, raw_text=normalization_raw_text, company=company, reference_date=processing_date if not parsed_json else _processing_date())
    fields["原始回复内容"] = history_raw_text
    fields["询价ID"], fields["报价ID"] = inquiry_id, f"{inquiry_id}-{company}"
    anomaly = detect_price_anomaly_against_baseline(fields, price_anomaly_baseline(fields))
    if anomaly.get("is_anomaly"):
        fields["是否异常"] = "是"
        fields["异常原因"] = anomaly["reason"]
        fields["历史对比询价ID"] = anomaly["history_inquiry_id"]
    table_fields = project_quote_for_supplier_text_table(fields)
    if existing:
        supplier_table.update_record(existing["record_id"], table_fields)
        row = {"record_id": existing["record_id"], "fields": {**existing.get("fields", {}), **table_fields}}
    else:
        row = supplier_table.create_record(table_fields)
    if fields.get("是否异常") != "是":
        store_price_anomaly_baseline(fields)
    all_rows = inquiry_rows_after_supplier_upsert(
        snapshot_rows=inquiry_rows,
        inquiry_id=inquiry_id,
        persisted_row=row,
        replaced_record_id=str(existing["record_id"]) if existing else None,
    )
    main_record = main.find_one_by_field("id", inquiry_id)
    main_update = _main_updates(all_rows, len(bindings.get("supplier_topics", {})))
    if fields.get("报价状态") == "已报价":
        transition = ActiveInquiryStore().transition_workflow(
            inquiry_id, event="supplier_quote_recorded", supplier=company, supplier_state="REPLIED",
            inquiry_state=str(main_update.get("订单阶段") or "QUOTING"), suppliers=list((bindings.get("supplier_topics") or {}).keys()),
        )
        if not transition.get("ok"):
            return {"ok": False, "ignored": True, "reason": transition.get("reason", "invalid_workflow_transition"), "inquiry_id": inquiry_id}
    if main_record:
        main.update_record(main_record["record_id"], main_update)
    question_tracking = track_supplier_question(inquiry_id=inquiry_id, message_id=message_id, topic_id=topic_id, bindings=bindings, parsed=parsed) if bool(config.get("features", {}).get("question_tracking")) else {"event": "disabled"}
    internal = bindings.get("internal_topic", {}) if isinstance(bindings.get("internal_topic"), dict) else {}
    internal_chat = str(internal.get("chat_id") or "")
    internal_root = str(internal.get("root_message_id") or internal.get("topic_id") or "")
    supplier_meta = (bindings.get("supplier_topics", {}) or {}).get(company, {})
    supplier_root = str(supplier_meta.get("root_message_id") or supplier_meta.get("topic_id") or topic_id)
    deliveries = [deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=message_id, target_chat_id=chat_id, root_message_id=supplier_root, purpose="supplier_question_ack" if question_tracking.get("event") == "question_created" else "supplier_ack", supplier=company, facts={"quote_id": fields["报价ID"]})]
    if internal_root:
        if (question_tracking.get("event") != "question_created" or fields.get("是否运输方式变更") == "是") and _has_internal_business_update(previous_quote, fields):
            deliveries.append(deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=message_id, target_chat_id=internal_chat, root_message_id=internal_root, purpose="internal_supplier_update", facts={
                "supplier": company, "main_status": main_update.get("状态", ""), "internal_chat_id": internal_chat,
                "main_progress": main_update.get("进度", ""),
                "total_price": fields.get("计算总价"), "quote_currency": fields.get("货币", ""),
                "unit_price": fields.get("报价单价"), "price_unit": fields.get("报价单位"), "ticket_price": fields.get("整票价"),
                "minimum_charge": fields.get("低消金额"), "calculation_summary": fields.get("计算过程摘要"),
                "transit": fields.get("时效", ""), "standard_price": fields.get("标准价", ""),
                "quote_status": fields.get("报价状态", ""),
                "is_anomaly": fields.get("是否异常", ""), "anomaly_reason": fields.get("异常原因", ""),
                "price_recommendation": main_update.get("价格推荐", ""), "time_recommendation": main_update.get("时效推荐", ""),
                "is_transport_change": fields.get("是否运输方式变更", ""),
                "original_shipping_method": fields.get("原运输方式", ""),
                "suggested_shipping_method": fields.get("供应商建议运输方式", ""),
            }))
        if question_tracking.get("event") == "question_created":
            deliveries.append(deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=message_id, target_chat_id=internal_chat, root_message_id=internal_root, purpose="internal_supplier_question", facts={"supplier": company, "question": question_tracking.get("question_text", ""), "internal_chat_id": internal_chat}))
        if question_tracking.get("event") != "question_created" and any("报价" in item for item in missing) and not str(fields.get("时效") or "").strip():
            help_delivery = request_internal_help(missing)
            if help_delivery:
                deliveries.append(help_delivery)
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-supplier-{message_id[-8:]}", "询价ID": inquiry_id, "报价ID": fields["报价ID"], "消息ID": message_id, "群ID": chat_id, "群类型": "供应商群", "发送人ID": sender_id, "发送人名称": sender_name, "原始消息内容": incoming_raw_text, "处理阶段": "供应商话题回复记录", "LLM输出JSON": parsed, "字段完整性": "完整" if not missing else "缺字段", "缺失字段": "、".join(missing), "脚本执行状态": "success", "幂等键": idempotency, "脚本输出摘要": {"company": company, "quote_status": fields["报价状态"], "question_tracking": question_tracking, "deliveries": deliveries}})
    except Exception:
        return {"ok": False, "action": "storage_unavailable", "reason": "storage_unavailable", "inquiry_id": inquiry_id}
    result = {"ok": True, "inquiry_id": inquiry_id, "quote_id": fields["报价ID"], "company": company, "quote": fields, "missing_fields": missing, "main_update": main_update, "question_tracking": question_tracking, "deliveries": deliveries, "storage_degraded": not analysis_stored}
    append_event(inquiry_id, event_key=idempotency, operation="supplier_reply", actor="supplier", raw_text=incoming_raw_text, analysis={"parser_output": incoming_parsed, "normalized_input": parsed, "calculation": fields.get("计算过程摘要", "")}, result=result, context={"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "supplier": company})
    return result


def record_supplier_reply(**kwargs: Any) -> dict[str, Any]:
    """功能：执行“record supplier reply”对应的既有处理步骤，不改变调用约定。

关键参数：**kwargs；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    bound = _binding(kwargs["clients"]["runtime_ledger"], str(kwargs.get("chat_id") or ""), str(kwargs.get("topic_id") or ""))
    if not bound:
        return _record_supplier_reply_unlocked(**kwargs)
    inquiry_id = field_text(bound[0], "询价ID")
    with runtime_lease(f"inquiry:{inquiry_id}") as lease:
        if not lease["acquired"]:
            return {"ok": False, "ignored": True, "reason": "inquiry_busy", "inquiry_id": inquiry_id}
        return _record_supplier_reply_unlocked(**kwargs)
