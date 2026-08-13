"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from typing import Any
from zoneinfo import ZoneInfo

from active_inquiry_store import ActiveInquiryStore
from bitable_client import BitableClient

from .context import field_json, field_text
from .admin_cache import archive_and_reset_sessions
from .notifications import deliver_notification, is_invalid_reply_anchor, recover_outbox_notification
from .supplier_reply import _main_updates
from .supplier_fanout import deliver_supplier_fanout
from .shadow_sqlite import archive_human_required_outbox_tasks, outbox_recovery_tasks, pending_inquiry_fanout_sources, runtime_lease
from .workflow_projection import migrate_missing_workflow_states, process_workflow_projections
from .wecom_form_ledger import extend_form_deadline, pending_form_close_inquiries, ready_form_tasks
from .wecom_form_closure import close_forms_for_inquiry
from .internal_reply import INTERNAL_ACTION_STAGE, MAX_INTERNAL_ACTION_ATTEMPTS, record_internal_reply
from .wecom_form_gateway import WecomFormGateway
from .supplier_branches import effective_supplier_branches


def _records_by_field(table: Any, field_name: str, value: str) -> list[dict[str, Any]]:
    """功能：执行“ records by field”对应的既有处理步骤，不改变调用约定。

关键参数：table、field_name、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    finder = getattr(table, "find_records_by_field", None)
    if callable(finder):
        return finder(field_name, value)
    return [row for row in table.list_records(page_size=500) if field_text(row, field_name) == value]


def archive_orders(clients: dict[str, BitableClient]) -> dict[str, Any]:
    """功能：执行“archive orders”对应的既有处理步骤，不改变调用约定。

关键参数：clients；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    main, ledger = clients["main_table"], clients["runtime_ledger"]
    store_result = ActiveInquiryStore().archive_all()
    binding_rows = [row for row in ledger.list_records(page_size=500) if field_text(row, "询价ID") and field_json(row, "topic_binding_json")]
    inquiry_ids = {field_text(row, "询价ID") for row in binding_rows}
    archived_main = archived_bindings = 0
    for inquiry_id in sorted(inquiry_ids):
        row = main.find_one_by_field("id", inquiry_id)
        if row:
            main.update_record(row["record_id"], {"状态": "已归档", "订单状态说明": "V0.7.1 重构前历史订单已归档"})
            archived_main += 1
        for technical_row in binding_rows:
            if field_text(technical_row, "询价ID") == inquiry_id and field_json(technical_row, "topic_binding_json"):
                ledger.update_record(technical_row["record_id"], {"脚本执行状态": "archived", "错误信息": "V0.7.1 archive-orders: binding detached"})
                archived_bindings += 1
    session_reset = archive_and_reset_sessions()
    return {"ok": True, "action": "archive_orders", **store_result, "archived_main": archived_main, "archived_bindings": archived_bindings, "session_reset": session_reset}


def trace_inquiry(clients: dict[str, BitableClient], inquiry_id: str) -> dict[str, Any]:
    """功能：执行“trace inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    main = clients["main_table"].find_one_by_field("id", inquiry_id)
    supplier_table = clients["supplier_table"]
    suppliers = _records_by_field(supplier_table, "询价ID", inquiry_id)
    runtime_ledger = clients["runtime_ledger"]
    finder = getattr(runtime_ledger, "find_records_by_field", None)
    ledger = finder("询价ID", inquiry_id) if callable(finder) else [row for row in runtime_ledger.list_records(page_size=500) if field_text(row, "询价ID") == inquiry_id]
    if not main and not suppliers and not ledger:
        return {"ok": False, "reason": "inquiry_not_found", "inquiry_id": inquiry_id}
    return {"ok": True, "inquiry_id": inquiry_id, "main": main or {}, "suppliers": suppliers, "ledger": ledger}


def trace_report(clients: dict[str, BitableClient], inquiry_id: str) -> dict[str, Any]:
    """功能：执行“trace report”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = trace_inquiry(clients, inquiry_id)
    main = (raw.get("main") or {}).get("fields", {}) if raw.get("ok") else {}
    suppliers = [row.get("fields", {}) for row in raw.get("suppliers", [])]
    stages = [row.get("fields", {}) for row in raw.get("ledger", [])]
    binding = next((field_json(row, "topic_binding_json") for row in raw.get("ledger", []) if field_json(row, "topic_binding_json")), {})
    incomplete: list[str] = []
    if not main: incomplete.append("主表记录不存在")
    if not str(main.get("员工确认供应商") or ""): incomplete.append("未确认最终供应商")
    if not str(main.get("最终价格") or ""): incomplete.append("未确认最终价格")
    if not str(main.get("最终时效") or ""): incomplete.append("未确认最终时效")
    has_confirm = any(str(stage.get("处理阶段") or "") == "内部话题员工确认最终供应商" for stage in stages)
    if not has_confirm: incomplete.append("未找到最终确认技术记录")
    return {"inquiry_id": inquiry_id, "generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(), "main": main, "suppliers": suppliers, "technical_stages": stages, "topic_binding": binding, "completion_checks": {"has_main_row": bool(main), "has_final_supplier": bool(main.get("员工确认供应商")), "has_final_price": bool(main.get("最终价格")), "has_final_time": bool(main.get("最终时效")), "has_final_confirmation_stage": has_confirm, "incomplete_reasons": incomplete}}


def trace_report_markdown(report: dict[str, Any]) -> str:
    """功能：执行“trace report markdown”对应的既有处理步骤，不改变调用约定。

关键参数：report；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    main = report.get("main", {})
    lines = [f"# 询价 {report.get('inquiry_id', '')} Trace", "", f"- 生成时间：{report.get('generated_at', '')}", f"- 主表状态：{main.get('状态', '') or '未找到'}", f"- 进度：{main.get('进度', '') or '未找到'}", f"- 目的地/区域：{main.get('目的地', '') or '未填'} / {main.get('区域', '') or '未填'}", f"- 运输方式：{main.get('运输方式', '') or '未填'}", f"- 价格推荐：{main.get('价格推荐', '') or '暂无'}", f"- 时效推荐：{main.get('时效推荐', '') or '暂无'}", f"- 最终确认：{main.get('员工确认供应商', '') or '未确认'} / {main.get('最终价格', '') or '无'} / {main.get('最终时效', '') or '无'}", "", "## 完成度检查"]
    checks = report.get("completion_checks", {})
    lines.extend(f"- {key}: {'是' if checks.get(key) else '否'}" for key in ["has_main_row", "has_final_supplier", "has_final_price", "has_final_time", "has_final_confirmation_stage"])
    lines.extend(f"- 未完成原因：{reason}" for reason in checks.get("incomplete_reasons", []))
    lines.extend(["", "## 供应商报价"])
    if not report.get("suppliers"): lines.append("- 未找到供应商报价行")
    for supplier in report.get("suppliers", []):
        lines.extend([f"### {supplier.get('供应商名称', '') or '未知供应商'}", f"- 状态：{supplier.get('报价状态', '')} / {supplier.get('供应商状态码', '')}", f"- 报价类型：{supplier.get('报价类型', '')}", f"- 价格：单价 {supplier.get('报价单价', '')}{supplier.get('报价单位', '')}，整票价 {supplier.get('整票价', '')}，总价 {supplier.get('计算总价', '')}，标准价 {supplier.get('标准价', '')}", f"- 费用：报关 {supplier.get('报关费', '')}，保险 {supplier.get('保险费', '')}，派送 {supplier.get('派送费', '')}，其他 {supplier.get('其他费用', '')}", f"- 时效：{supplier.get('时效', '') or '未填'}", f"- 运输方式：{supplier.get('运输方式', '') or '未填'}；变更：{supplier.get('是否运输方式变更', '') or '无'} {supplier.get('原运输方式', '')}->{supplier.get('供应商建议运输方式', '')}", f"- 异常：{supplier.get('是否异常', '') or '无'} {supplier.get('异常原因', '')}"])
        if supplier.get("计算过程摘要"): lines.append(f"- 计算过程：{supplier['计算过程摘要']}")
    lines.extend(["", "## 技术阶段"])
    if not report.get("technical_stages"): lines.append("- 未找到技术表记录")
    for index, stage in enumerate(report.get("technical_stages", []), 1):
        lines.append(f"{index}. {stage.get('处理阶段', '') or '未知阶段'} / {stage.get('脚本执行状态', '') or '未知状态'} / {stage.get('创建时间', '')}")
        if stage.get("缺失字段"): lines.append(f"   - 缺失字段：{stage['缺失字段']}")
        if stage.get("错误信息"): lines.append(f"   - 错误信息：{stage['错误信息']}")
        if stage.get("脚本输出摘要"): lines.append(f"   - 输出摘要：{stage['脚本输出摘要']}")
    if report.get("topic_binding"):
        lines.extend(["", "## Topic Binding", "```json", json.dumps(report["topic_binding"], ensure_ascii=False, indent=2), "```"])
    return "\n".join(lines) + "\n"


def check_config(config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“check config”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    groups = config.get("groups", {}) if isinstance(config.get("groups"), dict) else {}
    internal_groups = groups.get("internals") if isinstance(groups.get("internals"), list) else []
    if not internal_groups and groups.get("internal"):
        internal_groups = [groups.get("internal")]
    bitable = config.get("bitable", {}) if isinstance(config.get("bitable"), dict) else {}
    persistence = config.get("persistence", {}) if isinstance(config.get("persistence"), dict) else {}
    business_facts = persistence.get("business_facts", {}) if isinstance(persistence.get("business_facts"), dict) else {}
    runtime_ledger = persistence.get("runtime_ledger", {}) if isinstance(persistence.get("runtime_ledger"), dict) else {}
    operator = bitable.get("operator_auth_table") or config.get("operator_auth_table") or {}
    operator = operator if isinstance(operator, dict) else {}
    return {"ok": True, "config": {"version": config.get("version", ""), "mode": config.get("mode", ""), "internal_group": groups.get("internal", ""), "internal_groups": internal_groups, "supplier_count": len(groups.get("suppliers", {})), "suppliers": sorted(groups.get("suppliers", {})), "group_config_status": config.get("group_config_status", {"source": "local"}), "operator_auth_status": {"configured": bool(str(operator.get("table_id") or "").strip()), "table_id": str(operator.get("table_id") or "").strip()}, "business_facts": {"authority": business_facts.get("authority", ""), "tables": business_facts.get("tables", [])}, "runtime_ledger": {"authority": runtime_ledger.get("authority", ""), "path_env": runtime_ledger.get("path_env", "")}, "tables": {"main": bitable.get("main_table", {}).get("table_id", ""), "supplier": bitable.get("supplier_table", {}).get("table_id", ""), "final_summary": bitable.get("final_summary_table", {}).get("table_id", "")}}}


def check_bitable(clients: dict[str, BitableClient]) -> dict[str, Any]:
    """功能：执行“check bitable”对应的既有处理步骤，不改变调用约定。

关键参数：clients；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    result: dict[str, Any] = {"ok": True, "tables": {}}
    for name, client in clients.items():
        result["tables"][name] = {"field_count": len(client.list_fields()), "record_count": len(client.list_records(page_size=500))}
    return result


def ensure_bitable_fields(clients: dict[str, BitableClient]) -> dict[str, Any]:
    """功能：执行“ensure bitable fields”对应的既有处理步骤，不改变调用约定。

关键参数：clients；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    for client in clients.values():
        client.ensure_fields()
    return {"ok": True}


def _parse_display(value: str) -> datetime | None:
    """功能：执行“ parse display”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return datetime.strptime(value, "%Y.%m.%d-%I:%M%p").replace(tzinfo=ZoneInfo("Asia/Shanghai"))
    except ValueError:
        return None


def _order_deadline(order: dict[str, Any]) -> datetime | None:
    """功能：执行“ order deadline”对应的既有处理步骤，不改变调用约定。

关键参数：order；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    date_text, time_text = field_text(order, "截止时间"), field_text(order, "截止具体时间")
    if date_text and time_text:
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            return datetime.strptime(f"{date_text} {time_text}", "%Y/%m/%d %H:%M").replace(tzinfo=ZoneInfo("Asia/Shanghai"))
        except ValueError:
            pass
    return _parse_display(date_text)


def _display(value: datetime) -> str:
    """功能：执行“ display”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    local = value.astimezone(ZoneInfo("Asia/Shanghai"))
    return f"{local.year}.{local.month}.{local.day}-{local.hour % 12 or 12}:{local.minute:02d}{'AM' if local.hour < 12 else 'PM'}"


def _reply_deadline(meta: dict[str, Any], fallback: datetime | None) -> datetime | None:
    """功能：执行“ reply deadline”对应的既有处理步骤，不改变调用约定。

关键参数：meta、fallback；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        value = datetime.fromisoformat(str(meta.get("reply_deadline_at") or ""))
        return value.astimezone(ZoneInfo("Asia/Shanghai")) if value.tzinfo else value.replace(tzinfo=ZoneInfo("Asia/Shanghai"))
    except ValueError:
        return fallback


def _process_deadlines_unlocked(clients: dict[str, BitableClient], config: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """功能：执行“ process deadlines unlocked”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、now；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    main, supplier, ledger = clients["main_table"], clients["supplier_table"], clients["runtime_ledger"]
    window = int(config.get("defaults", {}).get("quote_window_hours", 24))
    now = now.astimezone(ZoneInfo("Asia/Shanghai")) if now else datetime.now(ZoneInfo("Asia/Shanghai"))
    processed: list[dict[str, Any]] = []
    if bool((config.get("features") or {}).get("wecom_inquiry_form")):
        for task in ready_form_tasks():
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                deadline = datetime.fromisoformat(str(task.get("deadline_at") or ""))
                deadline = deadline.astimezone(ZoneInfo("Asia/Shanghai")) if deadline.tzinfo else deadline.replace(tzinfo=ZoneInfo("Asia/Shanghai"))
            except ValueError:
                continue
            if deadline > now:
                continue
            inquiry_id, company = str(task["inquiry_id"]), str(task["supplier"])
            row = next((item for item in _records_by_field(supplier, "询价ID", inquiry_id) if field_text(item, "供应商名称") == company), None)
            if row and (field_text(row, "供应商状态码") == "TIMEOUT" or field_text(row, "报价状态") not in {"供应商未回复", "部分报价"}):
                continue
            if row and field_text(row, "报价状态") == "部分报价" and field_text(row, "供应商状态码") != "PARTIAL_DEADLINE_EXTENDED":
                new_deadline = deadline + timedelta(hours=window)
                if extend_form_deadline(inquiry_id=inquiry_id, supplier=company, expected_deadline_at=str(task.get("deadline_at") or ""), deadline_at=new_deadline.isoformat()):
                    supplier.update_record(row["record_id"], {"供应商状态码": "PARTIAL_DEADLINE_EXTENDED"})
                    processed.append({"inquiry_id": inquiry_id, "action": "wecom_form_deadline_extended", "supplier_actions": [{"supplier": company, "action": "extend_deadline", "reply_deadline_at": _display(new_deadline)}]})
                continue
            if row:
                supplier.update_record(row["record_id"], {"报价状态": "部分回复超时" if field_text(row, "报价状态") == "部分报价" else "供应商未回复", "供应商状态码": "TIMEOUT", "缺失字段": field_text(row, "缺失字段") or "报价"})
            else:
                supplier.create_record({"询价ID": inquiry_id, "报价ID": f"{inquiry_id}-{company}", "供应商名称": company, "供应商群ID": "", "供应商话题ID": "", "报价状态": "供应商未回复", "供应商状态码": "TIMEOUT", "缺失字段": "报价", "报价来源": "飞书公开表单（企业微信转发）"})
            order = main.find_one_by_field("id", inquiry_id)
            binding = next((item for item in _records_by_field(ledger, "询价ID", inquiry_id) if field_json(item, "topic_binding_json")), None)
            bindings = field_json(binding or {}, "topic_binding_json")
            branches = effective_supplier_branches(inquiry_id=inquiry_id, bindings=bindings, include_wecom_forms=True)
            if order and branches:
                main.update_record(order["record_id"], _main_updates(_records_by_field(supplier, "询价ID", inquiry_id), len(branches)))
            processed.append({"inquiry_id": inquiry_id, "action": "wecom_form_timeout", "supplier_actions": [{"supplier": company, "action": "no_reply_timeout"}]})
    for order in main.list_records(page_size=500):
        inquiry_id = field_text(order, "id")
        if not inquiry_id or field_text(order, "状态") == "已完成":
            continue
        legacy_deadline = _order_deadline(order)
        binding_record = next((row for row in _records_by_field(ledger, "询价ID", inquiry_id) if field_json(row, "topic_binding_json")), None)
        bindings = field_json(binding_record or {}, "topic_binding_json")
        supplier_topics = bindings.get("supplier_topics", {}) if isinstance(bindings.get("supplier_topics"), dict) else {}
        if not supplier_topics:
            continue
        rows = _records_by_field(supplier, "询价ID", inquiry_id)
        rows_by_company = {field_text(row, "供应商名称"): row for row in rows}
        actions: list[dict[str, str]] = []
        binding_changed = False
        for company, meta in supplier_topics.items():
            if not isinstance(meta, dict):
                continue
            deadline = _reply_deadline(meta, legacy_deadline)
            if not deadline or deadline > now:
                continue
            row = rows_by_company.get(str(company))
            if row and field_text(row, "供应商状态码") == "TIMEOUT":
                continue
            status = field_text(row or {}, "报价状态")
            if status == "部分报价" and not meta.get("partial_deadline_extended_at"):
                new_deadline = deadline + timedelta(hours=window)
                meta["reply_deadline_at"] = new_deadline.isoformat()
                meta["partial_deadline_extended_at"] = now.isoformat()
                binding_changed = True
                actions.append({"supplier": str(company), "action": "extend_deadline", "reply_deadline_at": _display(new_deadline)})
            elif status == "部分报价":
                transition = ActiveInquiryStore().transition_workflow(inquiry_id, event="supplier_timeout", supplier=str(company), supplier_state="TIMEOUT", suppliers=list(supplier_topics))
                if not transition.get("ok"):
                    continue
                supplier.update_record(row["record_id"], {"报价状态": "部分回复超时", "供应商状态码": "TIMEOUT"})
                actions.append({"supplier": str(company), "action": "partial_timeout"})
            elif status in {"", "供应商未回复"}:
                transition = ActiveInquiryStore().transition_workflow(inquiry_id, event="supplier_timeout", supplier=str(company), supplier_state="TIMEOUT", suppliers=list(supplier_topics))
                if not transition.get("ok"):
                    continue
                if row:
                    supplier.update_record(row["record_id"], {"报价状态": "供应商未回复", "供应商状态码": "TIMEOUT", "缺失字段": "报价"})
                else:
                    supplier.create_record({"询价ID": inquiry_id, "报价ID": f"{inquiry_id}-{company}", "供应商名称": company, "供应商群ID": meta.get("chat_id", ""), "供应商话题ID": meta.get("topic_id", ""), "报价状态": "供应商未回复", "供应商状态码": "TIMEOUT", "缺失字段": "报价"})
                actions.append({"supplier": str(company), "action": "no_reply_timeout"})
        if not actions:
            continue
        if binding_changed and binding_record:
            ledger.update_record(binding_record["record_id"], {"topic_binding_json": json.dumps(bindings, ensure_ascii=False)})
        rows = _records_by_field(supplier, "询价ID", inquiry_id)
        branches = effective_supplier_branches(inquiry_id=inquiry_id, bindings=bindings, include_wecom_forms=bool((config.get("features") or {}).get("wecom_inquiry_form")))
        updates = _main_updates(rows, len(branches))
        transition = ActiveInquiryStore().transition_workflow(inquiry_id, event="deadline_summary", inquiry_state=str(updates.get("订单阶段") or "QUOTING"), suppliers=list(supplier_topics))
        if not transition.get("ok"):
            continue
        main.update_record(order["record_id"], updates)
        processed.append({"inquiry_id": inquiry_id, "action": "process_supplier_deadlines", "supplier_actions": actions, "progress": updates.get("进度", ""), "status": updates.get("状态", "")})
        ledger.create_record({"技术记录ID": f"deadline-{inquiry_id}-{int(now.timestamp())}", "询价ID": inquiry_id, "处理阶段": "报价截止处理", "脚本执行状态": "success", "脚本输出摘要": processed[-1]})
    from .questions import remind_unanswered_questions
    reminders = remind_unanswered_questions(clients=clients, config=config, now=now)
    return {"ok": True, "processed_count": len(processed), "processed": processed, "question_reminders": reminders}


def _process_recovery_unlocked(clients: dict[str, BitableClient], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ process recovery unlocked”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger, main = clients["runtime_ledger"], clients["main_table"]
    records = ledger.list_records(page_size=500)
    processed: list[dict[str, Any]] = []
    migration = migrate_missing_workflow_states(clients)
    processed.append({"kind": "workflow_state_migration", **migration})
    projection = process_workflow_projections(clients)
    processed.extend({"kind": "workflow_projection", **item} for item in projection["processed"])
    for source_key in pending_inquiry_fanout_sources():
        recovered = deliver_supplier_fanout(clients=clients, source_key=source_key, quote_window_hours=int(config.get("defaults", {}).get("quote_window_hours", 24)))
        processed.append({"kind": "supplier_fanout", "task_key": source_key, "result": recovered})
    for task in outbox_recovery_tasks():
        result = recover_outbox_notification(clients=clients, task=task)
        processed.append({"kind": "notification_outbox", "task_key": task["task_key"], "status_before": task["status"], "result": result})
    for source in records:
        if field_text(source, "处理阶段") != INTERNAL_ACTION_STAGE or field_text(source, "脚本执行状态") not in {"PENDING", "FAILED"}:
            continue
        attempts = int(field_text(source, "恢复尝试次数") or 0)
        action = field_json(source, "LLM输出JSON")
        if not action:
            if source.get("record_id"):
                ledger.update_record(source["record_id"], {"脚本执行状态": "HUMAN_REQUIRED", "错误信息": "internal_action_missing_parsed_json"})
            processed.append({"kind": "internal_action", "source_record_id": str(source.get("record_id") or ""), "result": {"ok": False, "reason": "internal_action_missing_parsed_json"}})
            continue
        if attempts >= MAX_INTERNAL_ACTION_ATTEMPTS:
            continue
        result = record_internal_reply(
            clients=clients, config=config, chat_id=field_text(source, "群ID"), topic_id=field_text(source, "internal_topic_id"),
            message_id=field_text(source, "消息ID"), sender_id=field_text(source, "发送人ID"), sender_name=field_text(source, "发送人名称"),
            raw_text=field_text(source, "原始消息内容"), parsed_json=json.dumps(action, ensure_ascii=False), _recovery_record_id=str(source.get("record_id") or ""),
        )
        processed.append({"kind": "internal_action", "source_record_id": str(source.get("record_id") or ""), "result": result})
    features = config.get("features", {}) if isinstance(config.get("features"), dict) else {}
    if features.get("wecom_inquiry_form"):
        gateway = WecomFormGateway(main.feishu)
        for inquiry_id in pending_form_close_inquiries():
            processed.append({"kind": "wecom_form_close", "inquiry_id": inquiry_id, "result": close_forms_for_inquiry(inquiry_id=inquiry_id, gateway=gateway)})
    done_sources = {str((field_json(row, "脚本输出摘要") or {}).get("source_record_id") or "") for row in records if field_text(row, "处理阶段") == "恢复任务" and field_text(row, "脚本执行状态") == "success"}
    for source in records:
        if field_text(source, "脚本执行状态") != "failed" or str(source.get("record_id") or "") in done_sources:
            continue
        stage = field_text(source, "处理阶段")
        inquiry_id = field_text(source, "询价ID")
        if stage == "内部话题建单解析":
            missing = [part for part in field_text(source, "缺失字段").replace("，", "、").split("、") if part]
            text = f"新询价已解析，缺 {'、'.join(missing or ['关键信息'])}。\n请直接在本话题继续补充。"
            target_chat, target_topic = field_text(source, "群ID"), field_text(source, "internal_topic_id") or field_text(source, "消息ID")
            purpose = "internal_inquiry_parse_failure"
        elif stage in {"供应商回复同步内部话题", "提醒员工选择最终供应商", "异常通知内部话题"}:
            binding = next((field_json(row, "topic_binding_json") for row in records if field_text(row, "询价ID") == inquiry_id and field_json(row, "topic_binding_json")), {})
            internal = binding.get("internal_topic", {}) if isinstance(binding, dict) else {}
            text, target_chat, target_topic = field_text(source, "原始消息内容"), str(internal.get("chat_id") or ""), str(internal.get("root_message_id") or internal.get("topic_id") or "")
            purpose = "internal_recovery_notice"
        elif stage == "Runtime模板投递" and str((field_json(source, "脚本输出摘要") or {}).get("purpose") or "") == "internal_inquiry_completed":
            binding = next((field_json(row, "topic_binding_json") for row in records if field_text(row, "询价ID") == inquiry_id and field_json(row, "topic_binding_json")), {})
            internal = binding.get("internal_topic", {}) if isinstance(binding, dict) else {}
            selected = main.find_one_by_field("id", inquiry_id) or {"fields": {}}
            target_chat, target_topic = str(internal.get("chat_id") or ""), str(internal.get("root_message_id") or internal.get("topic_id") or "")
            if not target_topic:
                continue
            delivery = deliver_notification(
                clients=clients, inquiry_id=inquiry_id, source_message_id=field_text(source, "消息ID"),
                target_chat_id=target_chat, root_message_id=target_topic, purpose="internal_inquiry_completed",
                facts={"supplier": field_text(selected, "员工确认供应商"), "final_price": field_text(selected, "最终价格"), "final_time": field_text(selected, "最终时效"), "carrier": field_text(selected, "最终物流公司"), "internal_chat_id": target_chat},
            )
            result = {"recovered": bool(delivery.get("ok")), "message_id": str(delivery.get("message_id") or ""), "target_message_id": target_topic, "delivery": delivery}
            if delivery.get("ok"):
                ledger.create_record({"技术记录ID": f"recovery-{source.get('record_id')}", "询价ID": inquiry_id, "处理阶段": "恢复任务", "脚本执行状态": "success", "脚本输出摘要": {"source_record_id": str(source.get("record_id") or ""), **result}})
            processed.append({"source_record_id": str(source.get("record_id") or ""), **result})
            continue
        else:
            continue
        if not target_topic or not text:
            continue
        if is_invalid_reply_anchor(target_topic):
            # 旧失败记录可能把 omt_ 话题 ID 存成回复锚点；不重试外发，
            # 写恢复终态记录让后续扫描跳过。
            ledger.create_record({"技术记录ID": f"recovery-{source.get('record_id')}", "询价ID": inquiry_id, "处理阶段": "恢复任务", "脚本执行状态": "success", "脚本输出摘要": {"source_record_id": str(source.get("record_id") or ""), "recovered": False, "reason": "invalid_message_anchor"}})
            processed.append({"source_record_id": str(source.get("record_id") or ""), "recovered": False, "reason": "invalid_message_anchor"})
            continue
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            sent = main.feishu.reply_in_topic(target_topic, text)
            result = {"recovered": True, "message_id": str(sent.get("message_id") or ""), "target_message_id": target_topic}
            ledger.create_record({"技术记录ID": f"recovery-{source.get('record_id')}", "询价ID": inquiry_id, "处理阶段": "恢复任务", "脚本执行状态": "success", "脚本输出摘要": {"source_record_id": str(source.get("record_id") or ""), **result}})
            processed.append({"source_record_id": str(source.get("record_id") or ""), **result})
        except Exception as exc:
            processed.append({"source_record_id": str(source.get("record_id") or ""), "recovered": False, "error": str(exc)[:500]})
    return {"ok": True, "processed_count": len(processed), "processed": processed}


def process_deadlines(clients: dict[str, BitableClient], config: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """功能：执行“process deadlines”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、now；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with runtime_lease("operations:deadlines") as lease:
        if not lease["acquired"]:
            return {"ok": False, "ignored": True, "reason": "inquiry_busy", "processed_count": 0, "processed": []}
        return _process_deadlines_unlocked(clients, config, now=now)


def process_recovery(clients: dict[str, BitableClient], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“process recovery”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with runtime_lease("operations:recovery") as lease:
        if not lease["acquired"]:
            return {"ok": False, "ignored": True, "reason": "inquiry_busy", "processed_count": 0, "processed": []}
        return _process_recovery_unlocked(clients, config)


def migrate_optional_transit_time(clients: dict[str, BitableClient], inquiry_id: str = "") -> dict[str, Any]:
    """功能：执行“migrate optional transit time”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    supplier = clients["supplier_table"]
    changed: list[dict[str, Any]] = []
    rows = _records_by_field(supplier, "询价ID", inquiry_id) if inquiry_id else supplier.list_records(page_size=500)
    for row in rows:
        fields = row.get("fields", {})
        row_inquiry = field_text(row, "询价ID")
        if inquiry_id and row_inquiry != inquiry_id:
            continue
        missing = [item for item in field_text(row, "缺失字段").split("、") if item]
        has_price = bool(field_text(row, "标准价") or field_text(row, "计算总价") or field_text(row, "整票价"))
        if field_text(row, "报价状态") != "部分报价" or not has_price or set(missing) != {"时效"}:
            continue
        supplier.update_record(row["record_id"], {"报价状态": "已报价", "供应商状态码": "REPLIED", "缺失字段": ""})
        changed.append({"inquiry_id": row_inquiry, "supplier": field_text(row, "供应商名称"), "record_id": row["record_id"]})
    return {"ok": True, "changed_count": len(changed), "changed": changed, "skipped": []}
