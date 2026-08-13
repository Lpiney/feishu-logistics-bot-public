"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from active_inquiry_store import ActiveInquiryStore

from .notifications import deliver_notification
from .token_audit import runtime_ledger_token_audit


# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")


def _due(question: dict[str, Any], now: datetime) -> bool:
    """功能：执行“ due”对应的既有处理步骤，不改变调用约定。

关键参数：question、now；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = str(question.get("next_reminder_at") or "")
    if not raw:
        return False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return datetime.fromisoformat(raw).astimezone(TZ) <= now.astimezone(TZ)
    except ValueError:
        return False


def remind_unanswered_questions(*, clients: dict[str, Any], config: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """功能：执行“remind unanswered questions”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、now；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger = clients["runtime_ledger"]
    store = ActiveInquiryStore()
    current = now.astimezone(TZ) if now else datetime.now(TZ)
    reminded: list[dict[str, Any]] = []
    for inquiry_id, order in store.all_active_contexts().items():
        questions = [item for item in order.get("questions", []) if isinstance(item, dict) and item.get("status") == "awaiting_answer"]
        summary = store.summary(inquiry_id)
        if not questions:
            continue
        bindings = order.get("bindings", {}) if isinstance(order.get("bindings"), dict) else {}
        internal = bindings.get("internal_topic", {}) if isinstance(bindings.get("internal_topic"), dict) else {}
        suppliers = bindings.get("supplier_topics", {}) if isinstance(bindings.get("supplier_topics"), dict) else {}
        for question in questions:
            if not _due(question, current):
                continue
            question_id = str(question.get("question_id") or "")
            reminder_number = int(question.get("reminder_count") or 0) + 1
            key = f"question_reminder:{inquiry_id}:{question_id}:{reminder_number}"
            finder = getattr(ledger, "find_records_by_field", None)
            idempotency_records = finder("幂等键", key) if callable(finder) else ledger.list_records(page_size=500)
            if any(str(row.get("fields", {}).get("幂等键") or "") == key and str(row.get("fields", {}).get("脚本执行状态") or "") == "success" for row in idempotency_records):
                continue
            expected = str(question.get("expected_responder_role") or "internal")
            supplier_name = ""
            target: dict[str, str]
            if expected == "supplier":
                supplier_name = str(question.get("supplier") or "")
                meta = suppliers.get(supplier_name, {}) if supplier_name else {}
                target = {"chat_id": str(meta.get("chat_id") or ""), "topic_id": str(meta.get("topic_id") or meta.get("root_message_id") or "")}
            else:
                target = {"chat_id": str(internal.get("chat_id") or order.get("internal_chat_id") or ""), "topic_id": str(internal.get("topic_id") or internal.get("root_message_id") or order.get("internal_topic_id") or "")}
            delivery = deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=f"reminder:{question_id}:{reminder_number}", target_chat_id=target["chat_id"], root_message_id=target["topic_id"], purpose="internal_question_reminder", supplier=supplier_name, facts={"question": question.get("question_text", ""), "unanswered_questions": summary["unanswered_questions"]}) if target["topic_id"] else {"ok": False, "reason": "target_missing"}
            status = "reminder_delivered" if delivery.get("ok") else "reminder_target_missing"
            ledger.create_record({"技术记录ID": f"tech-{inquiry_id}-question-reminder-{question_id[-8:]}", "询价ID": inquiry_id, "消息ID": f"reminder:{question_id}", "群ID": target["chat_id"], "群类型": "内部群" if expected != "supplier" else "供应商群", "处理阶段": "未回复问题提醒", "脚本执行状态": "success", "幂等键": key, "未回复问题数量": summary["unanswered_questions"], "未回复问题状态": status, "脚本输出摘要": {"question_id": question_id, "question_text": question.get("question_text", ""), "expected_responder_role": expected, "unanswered_questions": summary["unanswered_questions"], "status": status, "delivery": delivery}})
            store.mark_question_reminded(question_id, reminded_at=current)
            reminded.append({"inquiry_id": inquiry_id, "question_id": question_id, "status": status, "delivery": delivery})
    return {"ok": True, "reminded_count": len(reminded), "reminded": reminded}


def track_supplier_question(*, inquiry_id: str, message_id: str, topic_id: str, bindings: dict[str, Any], parsed: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“track supplier question”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、message_id、topic_id、bindings、parsed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    internal = bindings.get("internal_topic", {}) if isinstance(bindings, dict) else {}
    store = ActiveInquiryStore()
    store.ensure_inquiry(inquiry_id, internal_chat_id=str(internal.get("chat_id") or ""), internal_topic_id=str(internal.get("topic_id") or ""))
    store.set_bindings(inquiry_id, bindings)
    event = {
        "event": str(parsed.get("question_event") or "no_event"),
        "question_text": str(parsed.get("question_text") or "").strip(),
        "shipping_method": str(parsed.get("shipping_method") or "").strip(),
        "confidence": str(parsed.get("confidence") or "low"),
    }
    if event["event"] != "question_created" or not event["question_text"]:
        event = {"event": "no_event", "confidence": event["confidence"]}
    question = None
    if event.get("event") == "question_created":
        question = store.create_question(inquiry_id, question_text=str(event["question_text"]), shipping_method=str(event["shipping_method"]), questioner_role="supplier", expected_responder_role="internal", question_message_id=message_id, question_topic_id=topic_id)
    return {"event": event.get("event", "no_event"), "question_id": question.get("question_id", "") if question else "", "question_text": event.get("question_text", ""), "confidence": event.get("confidence", ""), "target_internal_chat_id": str(internal.get("chat_id") or ""), "target_internal_topic_id": str(internal.get("topic_id") or internal.get("root_message_id") or ""), **store.summary(inquiry_id)}


def track_internal_answer(*, inquiry_id: str, message_id: str, chat_id: str, topic_id: str, bindings: dict[str, Any], parsed: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“track internal answer”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、message_id、chat_id、topic_id、bindings、parsed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    internal = bindings.get("internal_topic", {}) if isinstance(bindings, dict) else {}
    store = ActiveInquiryStore()
    store.ensure_inquiry(inquiry_id, internal_chat_id=str(internal.get("chat_id") or chat_id), internal_topic_id=str(internal.get("topic_id") or topic_id))
    store.set_bindings(inquiry_id, bindings)
    answered = store.answered_question_for_message(message_id)
    if answered:
        event = {"event": "question_answered", "question_id": answered.get("question_id", ""), "answer_text": answered.get("answer_text", ""), "confidence": answered.get("answer_confidence", ""), "idempotent_answer": True}
    else:
        event = {"event": str(parsed.get("question_event") or "no_event"), "question_id": str(parsed.get("question_id") or ""), "answer_text": str(parsed.get("answer_text") or ""), "confidence": str(parsed.get("confidence") or "low")}
        valid_ids = {str(item.get("question_id") or "") for item in store.open_questions(inquiry_id, "internal")}
        if event["event"] != "question_answered" or event["question_id"] not in valid_ids or not event["answer_text"].strip():
            event = {"event": "no_event", "confidence": event["confidence"]}
        if event.get("event") == "question_answered":
            answered = store.answer_question(str(event["question_id"]), answer_text=str(event["answer_text"]), answer_message_id=message_id, responder_role="internal", confidence=str(event["confidence"]))
    return {"event": event.get("event", "no_event"), "question_id": answered.get("question_id", "") if answered else "", "answer_text": event.get("answer_text", "") if answered else "", "confidence": event.get("confidence", ""), "question_text": answered.get("question_text", "") if answered else "", "shipping_method": answered.get("shipping_method", "") if answered else "", "supplier_topic_id": answered.get("question_topic_id", "") if answered else "", "idempotent_answer": bool(event.get("idempotent_answer")), "parser_status": event.get("parser_status", "ok"), **store.summary(inquiry_id)}
