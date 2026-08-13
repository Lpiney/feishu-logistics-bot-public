"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any, Callable

from .create_inquiry import recover_wecom_form_provisioning
from .wecom_form_ingestion import explicit_form_quote_facts, form_record_to_supplier_text, submission_time
from .wecom_form_ledger import form_plan, has_newer_processed_submission, mark_form_submission_result, pending_form_close_inquiries, ready_form_tasks, record_form_submission
from .wecom_form_closure import close_forms_for_inquiry
from .wecom_form_quote import apply_form_quote
from .context import field_json, field_text
from .notifications import deliver_notification


def _inquiry_facts(ledger: Any, inquiry_id: str) -> dict[str, Any]:
    """功能：执行“ inquiry facts”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    records = ledger.find_records_by_field("询价ID", inquiry_id) if hasattr(ledger, "find_records_by_field") else ledger.list_records(page_size=500)
    for record in records:
        facts = field_json(record, "LLM输出JSON")
        if facts and field_text(record, "询价ID") == inquiry_id:
            return facts
    return {}


def _manual_required_notice(*, clients: dict[str, Any], inquiry_id: str, operation: str, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """功能：执行“ manual required notice”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id、operation、tasks；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    plan = form_plan(inquiry_id)
    if not plan:
        return {"ok": False, "reason": "wecom_form_plan_missing"}
    topic = str(plan.get("source_message_id") or plan.get("internal_topic_id") or "")
    if not topic:
        return {"ok": False, "reason": "wecom_form_internal_topic_missing"}
    affected = [item for item in tasks if str(item.get("status") or "") == "HUMAN_REQUIRED"]
    if not affected:
        return {"ok": True, "skipped": True, "reason": "no_human_required_task"}
    suppliers = "、".join(str(item.get("supplier") or "") for item in affected if str(item.get("supplier") or ""))
    error = next((str(item.get("last_error") or item.get("error") or "") for item in affected if item.get("last_error") or item.get("error")), "")
    return deliver_notification(
        clients=clients,
        inquiry_id=inquiry_id,
        source_message_id=f"wecom-form-manual:{operation}:{inquiry_id}",
        target_chat_id=str(plan.get("internal_chat_id") or ""),
        root_message_id=topic,
        purpose="internal_wecom_form_manual_required",
        facts={"suppliers": suppliers, "operation": operation, "last_error": error, "internal_chat_id": str(plan.get("internal_chat_id") or "")},
    )


def process_form_record(
    *, clients: dict[str, Any], config: dict[str, Any], task: dict[str, Any], record: dict[str, Any],
    parse_quote: Callable[[str, str, dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    """功能：执行“process form record”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、task、record、parse_quote；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    record_id = str(record.get("record_id") or "")
    fields = record.get("fields") if isinstance(record.get("fields"), dict) else {}
    submitted_at = submission_time(fields)
    identity = {"inquiry_id": task["inquiry_id"], "supplier": task["supplier"], "record_id": record_id}
    if not record_id or not submitted_at:
        return {**identity, "ok": False, "reason": "form_record_missing_id_or_time"}
    if not record_form_submission(
        inquiry_id=task["inquiry_id"], supplier=task["supplier"], record_id=record_id,
        submitted_at=submitted_at, fields=fields,
    ):
        return {**identity, "ok": True, "ignored": True, "reason": "form_record_already_processed"}
    if has_newer_processed_submission(
        inquiry_id=task["inquiry_id"], supplier=task["supplier"], submitted_at=submitted_at, record_id=record_id,
    ):
        result = {"ok": True, "ignored": True, "reason": "superseded_by_newer_submission"}
        mark_form_submission_result(inquiry_id=task["inquiry_id"], supplier=task["supplier"], record_id=record_id, status="PROCESSED", result=result)
        return {**identity, **result}
    inquiry = _inquiry_facts(clients["runtime_ledger"], str(task["inquiry_id"]))
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        raw, no_service = form_record_to_supplier_text(fields)
        parsed = {"no_service": True} if no_service else parse_quote(task["supplier"], raw, inquiry)
        if not no_service and isinstance(parsed, dict):
            for name, value in explicit_form_quote_facts(fields).items():
                if parsed.get(name) in (None, ""):
                    parsed[name] = value
        result = apply_form_quote(
            clients=clients, config=config, inquiry_id=task["inquiry_id"], supplier=task["supplier"],
            record_id=record_id, raw_text=raw, parsed=parsed, raw_fields=fields,
        )
    except Exception as exc:
        result = {"ok": False, "reason": "wecom_form_submission_processing_failed", "error": str(exc)[:500]}
    mark_form_submission_result(
        inquiry_id=task["inquiry_id"], supplier=task["supplier"], record_id=record_id,
        status="PROCESSED" if result.get("ok") else "FAILED", result=result,
    )
    return {**identity, **result}


def process_wecom_forms(*, clients: dict[str, Any], config: dict[str, Any], gateway: Any, parse_quote: Callable[[str, str, dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    """功能：执行“process wecom forms”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、gateway、parse_quote；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    processed: list[dict[str, Any]] = []
    subscriptions: list[dict[str, Any]] = []
    provisioning = recover_wecom_form_provisioning(clients=clients, config=config)
    for item in provisioning:
        form_result = item.get("wecom_forms") if isinstance(item.get("wecom_forms"), dict) else {}
        tasks = form_result.get("tasks") if isinstance(form_result.get("tasks"), list) else []
        if any(str(task.get("status") or "") == "HUMAN_REQUIRED" for task in tasks if isinstance(task, dict)):
            item["manual_notice"] = _manual_required_notice(clients=clients, inquiry_id=str(item.get("inquiry_id") or ""), operation="公开表单创建", tasks=[task for task in tasks if isinstance(task, dict)])
    closures: list[dict[str, Any]] = []
    for inquiry_id in pending_form_close_inquiries():
        result = close_forms_for_inquiry(inquiry_id=inquiry_id, gateway=gateway)
        item = {"inquiry_id": inquiry_id, **result}
        human = result.get("human_required") if isinstance(result.get("human_required"), list) else []
        if human:
            item["manual_notice"] = _manual_required_notice(clients=clients, inquiry_id=inquiry_id, operation="公开表单关闭", tasks=[task for task in human if isinstance(task, dict)])
        closures.append(item)
    supplier_table = clients["supplier_table"]
    if hasattr(supplier_table, "ensure_fields"):
        supplier_table.ensure_fields()
    for task in ready_form_tasks():
        # 事件订阅只在建单 provision 时创建一次；轮询/恢复不再复查订阅状态，
        # 避免对全部历史 READY 副本每 5 分钟调用 get_subscribe 触发飞书限流。
        # 报价发现完全依赖下方 list_form_records 对账。
        records = gateway.list_form_records(copied_app_token=task["copied_app_token"], table_id=task["table_id"])
        ordered = sorted((item for item in records if isinstance(item, dict)), key=lambda item: (submission_time(item.get("fields") if isinstance(item.get("fields"), dict) else {}), str(item.get("record_id") or "")))
        for record in ordered:
            result = process_form_record(clients=clients, config=config, task=task, record=record, parse_quote=parse_quote)
            if result.get("reason") != "form_record_already_processed":
                processed.append(result)
    return {"ok": True, "provisioning": provisioning, "closures": closures, "subscriptions": subscriptions,
            "processed_count": len(processed), "processed": processed}
