"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import sqlite3
import json
from datetime import datetime
from typing import Any

from active_inquiry_store import ActiveInquiryStore

from .shadow_sqlite import runtime_database_summary, shadow_sqlite_path


def build_runtime_status() -> dict[str, Any]:
    """功能：执行“build runtime status”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    contexts = ActiveInquiryStore().all_active_contexts()
    waiting_internal = sum(
        1 for order in contexts.values() for question in order.get("questions", [])
        if isinstance(question, dict) and question.get("status") == "awaiting_answer"
        and question.get("expected_responder_role") == "internal"
    )
    latest: dict[str, str] = {}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with sqlite3.connect(shadow_sqlite_path(), timeout=5) as connection:
            row = connection.execute(
                "SELECT inquiry_id, timestamp, operation, context_json FROM audit_events ORDER BY timestamp DESC, event_key DESC LIMIT 1"
            ).fetchone()
        if row:
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                context = json.loads(str(row[3]))
            except json.JSONDecodeError:
                context = {}
            latest = {"inquiry_id": str(row[0]), "timestamp": str(row[1]), "operation": str(row[2]), "context": context if isinstance(context, dict) else {}}
    except sqlite3.Error:
        latest = {}
    database = runtime_database_summary()
    healthy = database.get("integrity") == "ok"
    outbox = database.get("outbox") if isinstance(database.get("outbox"), dict) else {}
    return {
        "ok": healthy,
        "active_inquiries": len(contexts),
        "waiting_internal": waiting_internal,
        "latest": latest,
        "database": database,
        "outbox": outbox,
    }


# 配置常量 _OPERATION_LABELS：值来自既有运行配置、官方接口约定或当前模块默认值。
_OPERATION_LABELS = {
    "internal_inquiry": "创建询价",
    "supplier_reply": "收到供应商回复",
    "internal_reply": "收到内部回复",
    "transport_change_inquiry_created": "创建运输方式变更询价",
}
# 配置常量 _NOTIFICATION_LABELS：值来自既有运行配置、官方接口约定或当前模块默认值。
_NOTIFICATION_LABELS = {
    "supplier_question_ack": "通知供应商正在确认问题",
    "internal_supplier_question": "提醒内部处理供应商问题",
    "internal_supplier_help": "提醒内部补充报价信息",
    "internal_supplier_update": "通知内部供应商报价更新",
    "supplier_question_answer": "向供应商回复内部答案",
    "internal_question_reminder": "提醒内部回复供应商问题",
    "supplier_ack": "确认收到供应商回复",
    "supplier_inquiry_cancelled": "通知供应商询价已取消",
    "internal_inquiry_cancelled": "通知内部询价已取消",
    "internal_inquiry_completed": "通知内部询价已完成",
    "internal_inquiry_parse_failure": "提醒内部补充询价信息",
    "internal_recovery_notice": "发送系统恢复提醒",
}


def _operation_label(operation: str, context: dict[str, Any]) -> str:
    """功能：执行“ operation label”对应的既有处理步骤，不改变调用约定。

关键参数：operation、context；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if operation == "runtime_notification":
        return _NOTIFICATION_LABELS.get(str(context.get("purpose") or ""), "发送系统通知")
    return _OPERATION_LABELS.get(operation, operation if any("\u4e00" <= char <= "\u9fff" for char in operation) else f"系统处理（{operation}）")


def _display_time(value: str) -> str:
    """功能：执行“ display time”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value.replace("T", " ").split("+", 1)[0]


def format_runtime_status(status: dict[str, Any]) -> str:
    """功能：执行“format runtime status”对应的既有处理步骤，不改变调用约定。

关键参数：status；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    latest = status.get("latest") if isinstance(status.get("latest"), dict) else {}
    latest_text = "暂无运行记录"
    if latest:
        context = latest.get("context") if isinstance(latest.get("context"), dict) else {}
        latest_text = f"{latest.get('inquiry_id') or '未知询价'}（{_operation_label(str(latest.get('operation') or ''), context)}，{_display_time(str(latest.get('timestamp') or '时间未知'))}）"
    database = status.get("database") if isinstance(status.get("database"), dict) else {}
    running = "正常" if status.get("ok") else "需检查"
    data = "正常" if database.get("integrity") == "ok" else "需检查"
    outbox = status.get("outbox") if isinstance(status.get("outbox"), dict) else {}
    pending = int(outbox.get("PENDING") or 0) + int(outbox.get("SENDING") or 0)
    failed = int(outbox.get("FAILED") or 0)
    uncertain = int(outbox.get("UNCERTAIN") or 0)
    human_required = int(outbox.get("HUMAN_REQUIRED") or 0)
    archived = int(outbox.get("ARCHIVED") or 0)
    return "\n".join([
        "物流询价系统状态",
        f"运行：{running}",
        f"当前处理中：{int(status.get('active_inquiries') or 0)} 单",
        f"等待内部回复：{int(status.get('waiting_internal') or 0)} 条",
        f"最近处理：{latest_text}",
        f"数据保存：{data}",
        f"消息投递：待处理 {pending}，失败 {failed}，结果未知 {uncertain}，需人工 {human_required}，历史归档 {archived}",
    ])
