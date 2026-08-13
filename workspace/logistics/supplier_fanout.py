"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from .context import field_json
from .shadow_sqlite import (
    claim_inquiry_fanout_task, fail_inquiry_fanout_task, finish_inquiry_fanout_task,
    inquiry_fanout_plan, prepare_inquiry_fanout, set_inquiry_fanout_binding, append_branch_message,
)


def prepare_supplier_fanout(*, source_key: str, inquiry_id: str, internal_chat_id: str, internal_topic_id: str, main_fields: dict[str, Any], suppliers: dict[str, dict[str, str]]) -> dict[str, Any]:
    """功能：执行“prepare supplier fanout”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、inquiry_id、internal_chat_id、internal_topic_id、main_fields、suppliers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return prepare_inquiry_fanout(source_key=source_key, inquiry_id=inquiry_id, internal_chat_id=internal_chat_id, internal_topic_id=internal_topic_id, main_fields=main_fields, suppliers=suppliers)


def _main_fields_for_projection(fields: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ main fields for projection”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    projected = dict(fields)
    if "单件重量KG" in projected:
        projected["单件重量KG"] = str(projected["单件重量KG"] or "")
    if "体积尺寸CM" in projected:
        projected["体积尺寸CM"] = str(projected["体积尺寸CM"] or "")
    return projected


def _binding_record(ledger: Any, plan: dict[str, Any]) -> dict[str, Any] | None:
    """功能：执行“ binding record”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、plan；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    record_id = str(plan.get("binding_record_id") or "")
    if not record_id:
        return None
    return next((item for item in ledger.list_records(page_size=500) if str(item.get("record_id") or "") == record_id), None)


def deliver_supplier_fanout(*, clients: dict[str, Any], source_key: str, quote_window_hours: int) -> dict[str, Any]:
    """功能：执行“deliver supplier fanout”对应的既有处理步骤，不改变调用约定。

关键参数：clients、source_key、quote_window_hours；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    plan = inquiry_fanout_plan(source_key)
    if not plan:
        return {"ok": False, "reason": "fanout_plan_missing"}
    ledger, main = clients["runtime_ledger"], clients["main_table"]
    if not main.find_one_by_field("id", plan["inquiry_id"]):
        main.create_record(_main_fields_for_projection(plan["main_fields"]))
    binding_record = _binding_record(ledger, plan)
    if not binding_record:
        return {"ok": False, "reason": "fanout_binding_missing", "inquiry_id": plan["inquiry_id"]}
    bindings = field_json(binding_record, "topic_binding_json")
    supplier_topics = bindings.setdefault("supplier_topics", {})
    delivered: dict[str, Any] = {}
    for task in plan["tasks"]:
        if task["status"] == "SENT":
            delivered[task["supplier"]] = task["result"]
            continue
        while True:
            claimed = claim_inquiry_fanout_task(source_key, task["supplier"])
            if not claimed:
                break
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                from .create_inquiry import _anchor
                anchor = _anchor(main.feishu, claimed["chat_id"], claimed["body"], plan["inquiry_id"], claimed["chat_mode"])
                from .create_inquiry import _now
                now = _now()
                anchor["delivered_at"] = now.isoformat()
                anchor["reply_deadline_at"] = (now + timedelta(hours=quote_window_hours)).isoformat()
                finish_inquiry_fanout_task(source_key, task["supplier"], anchor)
                supplier_topics[task["supplier"]] = anchor
                ledger.update_record(binding_record["record_id"], {"topic_binding_json": json.dumps(bindings, ensure_ascii=False), "脚本执行状态": "processing"})
                append_branch_message(plan["inquiry_id"], task["supplier"], message_id=f"outbound:{plan['inquiry_id']}:{task['supplier']}:{anchor.get('root_message_id') or anchor.get('topic_id')}", name="客户", content=claimed["body"], kind="outbound_inquiry")
                delivered[task["supplier"]] = anchor
                break
            except Exception as exc:
                failed = fail_inquiry_fanout_task(source_key, task["supplier"], str(exc))
                if failed["status"] != "FAILED":
                    break
    plan = inquiry_fanout_plan(source_key) or plan
    all_sent = all(task["status"] == "SENT" for task in plan["tasks"])
    if all_sent:
        ledger.update_record(binding_record["record_id"], {"脚本执行状态": "success"})
        deadlines = [str(task["result"].get("reply_deadline_at") or "") for task in plan["tasks"]]
        latest = max((datetime.fromisoformat(item) for item in deadlines if item), default=None)
        if latest:
            from .create_inquiry import _date_display, _time_display
            record = main.find_one_by_field("id", plan["inquiry_id"])
            if record:
                main.update_record(record["record_id"], {"截止时间": _date_display(latest), "截止具体时间": _time_display(latest), "订单状态说明": "询价已发出，等待供应商报价"})
    return {"ok": all_sent, "inquiry_id": plan["inquiry_id"], "forwarded": delivered, "tasks": plan["tasks"], "all_sent": all_sent}


def attach_fanout_binding(*, source_key: str, ledger: Any, fields: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“attach fanout binding”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、ledger、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    record = ledger.create_record(fields)
    set_inquiry_fanout_binding(source_key, str(record.get("record_id") or ""))
    return record
