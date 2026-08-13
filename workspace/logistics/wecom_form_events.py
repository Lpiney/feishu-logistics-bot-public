"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any, Callable

from .wecom_form_ledger import (
    claim_form_event,
    enqueue_form_event,
    mark_form_event_result,
    ready_form_task_for_resource,
)
from .wecom_form_polling import process_form_record


# 配置常量 RECORD_ADDED：值来自既有运行配置、官方接口约定或当前模块默认值。
RECORD_ADDED = "record_added"


def _text(value: Any) -> str:
    """功能：执行“ text”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return str(value or "").strip()


def event_identity(payload: dict[str, Any]) -> dict[str, str]:
    """功能：执行“event identity”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return next(iter(event_identities(payload)), {"event_id": "", "event_type": "", "action": "", "app_token": "", "table_id": "", "record_id": ""})


def event_identities(payload: dict[str, Any]) -> list[dict[str, str]]:
    """功能：执行“event identities”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    header = payload.get("header") if isinstance(payload.get("header"), dict) else {}
    event = payload.get("event") if isinstance(payload.get("event"), dict) else payload
    resource = event.get("resource") if isinstance(event.get("resource"), dict) else event
    source_event_id = _text(header.get("event_id") or payload.get("event_id"))
    base = {
        "event_type": _text(header.get("event_type") or payload.get("event_type")),
        "app_token": _text(event.get("file_token") or resource.get("app_token") or resource.get("base_id")),
        "table_id": _text(event.get("table_id") or resource.get("table_id")),
    }
    actions = event.get("action_list")
    if isinstance(actions, list):
        result: list[dict[str, str]] = []
        for item in actions:
            if not isinstance(item, dict):
                continue
            record_id = _text(item.get("record_id"))
            if not record_id:
                continue
            result.append({**base, "event_id": f"{source_event_id}:{record_id}" if source_event_id else "", "record_id": record_id, "action": _text(item.get("action"))})
        return result
    return [{**base, "event_id": source_event_id, "record_id": _text(resource.get("record_id")), "action": _text(event.get("action") or resource.get("action"))}]


def accept_form_record_event(payload: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“accept form record event”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    identities = event_identities(payload)
    if not identities:
        return {"ok": False, "reason": "bitable_event_missing_identity"}
    if identities[0]["event_type"] and identities[0]["event_type"] != "drive.file.bitable_record_changed_v1":
        return {"ok": True, "ignored": True, "reason": "unexpected_event_type"}
    results: list[dict[str, Any]] = []
    for identity in identities:
        if identity["action"] != RECORD_ADDED:
            results.append({"ignored": True, "reason": "not_record_added"})
            continue
        if not all(identity[key] for key in ("event_id", "app_token", "table_id", "record_id")):
            results.append({"ok": False, "reason": "bitable_event_missing_identity"})
            continue
        if not ready_form_task_for_resource(app_token=identity["app_token"], table_id=identity["table_id"]):
            results.append({"ignored": True, "reason": "unmanaged_form_resource"})
            continue
        inserted = enqueue_form_event(payload=payload, **{key: identity[key] for key in ("event_id", "app_token", "table_id", "record_id", "action")})
        results.append({"queued": inserted, "duplicate": not inserted})
    failures = [item for item in results if item.get("ok") is False]
    queued = sum(1 for item in results if item.get("queued"))
    if failures:
        return {"ok": False, "reason": failures[0]["reason"], "queued": queued, "results": results}
    first_reason = next((str(item["reason"]) for item in results if item.get("reason")), "")
    return {"ok": True, "queued": queued, "duplicate": bool(results) and all(item.get("duplicate") for item in results),
            "ignored": bool(results) and queued == 0 and not any(item.get("duplicate") for item in results), "reason": first_reason, "results": results}


def process_pending_form_events(
    *, clients: dict[str, Any], config: dict[str, Any], gateway: Any,
    parse_quote: Callable[[str, str, dict[str, Any]], dict[str, Any]], max_events: int = 100,
) -> list[dict[str, Any]]:
    """功能：执行“process pending form events”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、gateway、parse_quote、max_events；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    processed: list[dict[str, Any]] = []
    supplier_table = clients["supplier_table"]
    if hasattr(supplier_table, "ensure_fields"):
        supplier_table.ensure_fields()
    for _ in range(max(0, max_events)):
        event = claim_form_event()
        if event is None:
            break
        task = ready_form_task_for_resource(app_token=event["app_token"], table_id=event["table_id"])
        if task is None:
            mark_form_event_result(event_id=event["event_id"], status="IGNORED", error="form_task_not_ready")
            processed.append({"event_id": event["event_id"], "ok": True, "ignored": True, "reason": "form_task_not_ready"})
            continue
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            record = gateway.get_form_record(
                copied_app_token=event["app_token"], table_id=event["table_id"], record_id=event["record_id"],
            )
            result = process_form_record(clients=clients, config=config, task=task, record=record, parse_quote=parse_quote)
        except Exception as exc:
            result = {"ok": False, "reason": "wecom_form_event_processing_failed", "error": str(exc)[:500]}
        mark_form_event_result(
            event_id=event["event_id"], status="PROCESSED" if result.get("ok") else "FAILED",
            error=str(result.get("error") or result.get("reason") or ""),
        )
        processed.append({"event_id": event["event_id"], **result})
    return processed
