"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any

from .context import field_json, field_text
from .inquiry_audit import append_event
from .shadow_sqlite import mark_outbox_failed, mark_outbox_sent, mark_outbox_sending, prepare_outbox_task
from .quote_rules import number
from .internal_requirements import maximum_transit_days


# 配置常量 MAX_NOTIFICATION_DELIVERY_ATTEMPTS：值来自既有运行配置、官方接口约定或当前模块默认值。
MAX_NOTIFICATION_DELIVERY_ATTEMPTS = 4


def is_invalid_reply_anchor(anchor: str) -> bool:
    """功能：判断回复锚点是否为无效值。

关键参数：anchor；参数含义以现有调用方和类型标注为准。

可能的异常：无。
"""
    value = str(anchor or "").strip()
    # 飞书 reply 接口只接受 om_ 开头的消息 ID；omt_ 是话题 ID，不能作为回复锚点。
    return not value or value.startswith("omt_")


def _display_number(value: Any) -> str:
    """功能：执行“ display number”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    parsed = number(value)
    if parsed is None:
        return ""
    return str(int(parsed)) if parsed.is_integer() else f"{parsed:.2f}".rstrip("0").rstrip(".")


def _calculation_line(facts: dict[str, Any], currency_label: str) -> str:
    """功能：执行“ calculation line”对应的既有处理步骤，不改变调用约定。

关键参数：facts、currency_label；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    total = number(facts.get("total_price"))
    summary = facts.get("calculation_summary")
    if total is None or not isinstance(summary, dict):
        return ""
    components = summary.get("currency_components") if isinstance(summary.get("currency_components"), list) else []
    currencies = {str(item.get("currency") or "CNY") for item in components if isinstance(item, dict) and number(item.get("amount")) not in (None, 0)}
    if components and (len(currencies) > 1 or currencies != {"CNY"}):
        parts = []
        for item in components:
            if not isinstance(item, dict) or number(item.get("amount")) in (None, 0):
                continue
            label = str(item.get("name") or "费用")
            amount = _display_number(item.get("amount"))
            currency = str(item.get("currency") or "CNY")
            cny = _display_number(item.get("cny_amount"))
            parts.append(f"{label} {amount} {currency} → {cny} RMB")
        return f"计算：{'；'.join(parts)}；合计 {_display_number(total)} RMB" if parts else ""
    unit_price = number(facts.get("unit_price"))
    price_unit = str(facts.get("price_unit") or "").lower()
    chargeable_weight = number(summary.get("chargeable_weight_kg"))
    base = number(summary.get("base_total_before_fees"))
    ticket_price = number(facts.get("ticket_price"))
    minimum_charge = number(facts.get("minimum_charge")) or 0
    parts: list[str] = []
    if unit_price is not None and chargeable_weight is not None and ("kg" in price_unit or price_unit in {"公斤", "千克"}):
        freight = unit_price * chargeable_weight
        parts.append(f"{_display_number(chargeable_weight)} KG × {_display_number(unit_price)} {currency_label}/KG = {_display_number(freight)} {currency_label}")
        if minimum_charge > freight and base is not None:
            parts.append(f"低消取 {_display_number(base)} {currency_label}")
    elif ticket_price is not None:
        parts.append(f"整票价 {_display_number(ticket_price)} {currency_label}")
    elif base is not None:
        parts.append(f"基础运费 {_display_number(base)} {currency_label}")
    fees = summary.get("fees") if isinstance(summary.get("fees"), dict) else {}
    for label, key in (("派送费", "delivery"), ("报关费", "customs"), ("保险费", "insurance"), ("其他费用", "other")):
        fee = number(fees.get(key))
        if fee is not None and fee > 0:
            parts.append(f"{label} {_display_number(fee)} {currency_label}")
    return f"计算：{'；'.join(parts)}；合计 {_display_number(total)} {currency_label}" if parts else ""


def notification_card(purpose: str, facts: dict[str, Any]) -> dict[str, Any] | None:
    """Build the comparison card used for multi-supplier WeCom decisions."""
    if purpose != "internal_wecom_transport_change_comparison":
        return None
    rows = facts.get("comparison_rows") if isinstance(facts.get("comparison_rows"), list) else []
    if not rows:
        return None

    def column(name: str, key: str) -> dict[str, Any]:
        values = [str(row.get(key) or "-") for row in rows if isinstance(row, dict)]
        return {"tag": "column", "weight": 1, "elements": [{"tag": "markdown", "content": f"**{name}**\n" + "\n".join(values)}]}

    return {
        "schema": "2.0",
        "config": {"wide_screen_mode": True},
        "header": {"template": "blue", "title": {"tag": "plain_text", "content": f"询价 {facts.get('inquiry_id') or ''} 报价对比"}},
        "body": {"elements": [
            {"tag": "markdown", "content": f"已接受供应商 **{facts.get('supplier') or ''}** 的 **{facts.get('shipping_method') or '替代'}** 运输方案。"},
            {"tag": "column_set", "columns": [
                column("运输方式", "shipping_method"), column("供应商", "supplier"), column("总价", "total_price"),
                column("时效", "transit"), column("状态", "status"),
            ]},
            {"tag": "markdown", "content": "请比较后回复：**确认选择 <供应商名称>**"},
        ]},
    }


def notification_text(purpose: str, facts: dict[str, Any]) -> str:
    """功能：执行“notification text”对应的既有处理步骤，不改变调用约定。

关键参数：purpose、facts；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    inquiry_id = str(facts.get("inquiry_id") or "")
    prefix = f"询价ID：{inquiry_id}"
    if purpose == "supplier_question_ack":
        return f"{prefix}。已收到，正在向内部确认。"
    if purpose == "internal_supplier_question":
        return f"{prefix}\n供应商 {facts.get('supplier') or ''} 提问：{facts.get('question') or ''}\n请直接在本话题回复处理。"
    if purpose == "internal_supplier_help":
        missing = str(facts.get("missing_fields") or "无法识别的报价信息")
        raw_text = str(facts.get("raw_text") or "（原文为空）")
        return "\n".join([
            prefix,
            f"供应商 {facts.get('supplier') or ''} 的回复无法形成可处理报价，缺少或无法识别：{missing}。",
            "请协助判断或补充处理方式，原文如下：",
            raw_text,
        ])
    if purpose == "internal_supplier_update":
        if str(facts.get("is_transport_change") or "") == "是":
            supplier = str(facts.get("supplier") or "供应商")
            original_method = str(facts.get("original_shipping_method") or "原运输方式")
            suggested_method = str(facts.get("suggested_shipping_method") or "建议运输方式")
            return "\n".join([
                prefix,
                f"供应商 {supplier} 提出运输方式变更：{original_method} → {suggested_method}。",
                "该方案尚未接受，请在本话题明确回复“确认运输方式 <供应商名称> <运输方式>”或“拒绝 <供应商名称> <运输方式>”。",
            ])
        # ``计算总价`` and ``标准价`` are the comparable values produced by
        quote_currency = str(facts.get("quote_currency") or facts.get("currency") or "CNY").upper()
        currency_label = "RMB"
        total = str(facts.get("total_price") or "").strip()
        standard = str(facts.get("standard_price") or "").strip()
        transit = str(facts.get("transit") or "").strip()
        has_transit_requirement = maximum_transit_days(facts.get("internal_requirements")) is not None
        anomaly = "异常" if str(facts.get("is_anomaly") or "") == "是" else "无异常"
        lines = [
            prefix,
            f"已收到供应商 {facts.get('supplier') or ''} 的回复，询价进度：{facts.get('main_status') or '未完成'}。",
        ]
        if str(facts.get("quote_status") or "") == "无服务":
            lines = [prefix, f"供应商 {facts.get('supplier') or ''} 反馈：无服务。"]
            if str(facts.get("main_status") or "") in {"已收齐", "已收口"}:
                lines.append("全部供应商回复已收齐。")
                lines.append("本询价当前无可选择的完整报价；如需继续询价，请新增供应商或人工处理。")
            else:
                lines.append(f"询价进度：{facts.get('main_status') or '未完成'}。仍在等待其他供应商回复。")
            return "\n".join(lines)
        calculation_line = _calculation_line(facts, currency_label)
        # 部分报价尚不能形成可推荐总价；此处仅展示已换算的费用测算，明确要求
        # 供应商补充确认，绝不将原币整票额标成 RMB 总价。
        if not calculation_line and not total:
            provisional = number((facts.get("calculation_summary") or {}).get("calculated_total_cny")) if isinstance(facts.get("calculation_summary"), dict) else None
            if provisional is not None:
                calculation_line = _calculation_line({**facts, "total_price": provisional}, currency_label)
                if calculation_line:
                    calculation_line = calculation_line.replace("计算：", "当前费用测算（待供应商确认时效）：", 1)
        if calculation_line:
            lines.append(calculation_line)
        if quote_currency != "CNY":
            lines.append(f"原始主运费币种：{quote_currency}（已按汇率换算为人民币）")
        lines.append(f"总价：{total} {currency_label}" if total else "总价：待供应商确认缺失字段后生成")
        if transit:
            lines.append(f"时效：{transit}")
        elif not total and has_transit_requirement:
            lines.append("内部时效要求已转发给供应商，待供应商明确确认实际时效。")
        lines.append(f"标准价：{standard} {currency_label}（{anomaly}）" if standard else f"标准价：待补充（{anomaly}）")
        if anomaly == "异常" and facts.get("anomaly_reason"):
            lines.append(f"异常说明：{facts['anomaly_reason']}")
        main_status = str(facts.get("main_status") or "")
        if main_status in {"已收齐", "已收口"}:
            lines.append(
                "全部供应商回复已收齐。"
                if main_status == "已收齐"
                else f"本询价已按超时收口（{facts.get('main_progress') or '请查看主表进度'}）。"
            )
            if facts.get("price_recommendation"):
                lines.append(f"价格推荐：{facts['price_recommendation']}")
            if facts.get("time_recommendation"):
                lines.append(f"时效推荐：{facts['time_recommendation']}")
            if facts.get("price_recommendation"):
                lines.append("请在本话题回复“确认选择 <供应商名称>”确认最终供应商；确认后本询价才会完成。")
            else:
                lines.append("当前没有可选择的完整报价；如需继续询价，请重新发起或人工处理。")
        return "\n".join(lines)
    if purpose == "internal_wecom_transport_change_comparison":
        return "\n".join([
            prefix,
            f"已接受供应商 {facts.get('supplier') or ''} 的 {facts.get('shipping_method') or '替代'}运输方案。",
            "当前有多家供应商，报价已按运输方式分别展示；请比较后回复“确认选择 <供应商名称>”完成最终选择。",
        ])
    if purpose == "supplier_question_answer":
        return f"{prefix}\n{facts.get('answer') or ''}"
    if purpose == "internal_question_reminder":
        return f"{prefix}\n供应商问题尚未回复：{facts.get('question') or ''}\n请在本话题补充。"
    if purpose == "supplier_ack":
        return f"{prefix}。已收到，系统正在记录当前回复。"
    if purpose == "supplier_inquiry_cancelled":
        return f"{prefix}\n本次询价已取消，请勿继续报价。感谢配合。"
    if purpose == "internal_inquiry_cancelled":
        return f"{prefix}\n本询价已取消，已通知所有已绑定供应商群。"
    if purpose == "internal_inquiry_completed":
        final_currency_label = "RMB"
        lines = [
            prefix,
            f"本询价已完成，已选择最终供应商：{facts.get('supplier') or '未填写'}。",
            f"最终价格：{facts.get('final_price') or '未确认'} {final_currency_label}。",
            f"最终时效：{facts.get('final_time') or '未确认'}。",
        ]
        if facts.get("carrier"):
            lines.append(f"最终物流公司：{facts['carrier']}。")
        return "\n".join(lines)
    if purpose == "internal_wecom_form_manual_required":
        suppliers = str(facts.get("suppliers") or "企业微信供应商")
        operation = str(facts.get("operation") or "公开表单处理")
        error = str(facts.get("last_error") or "未记录")
        return "\n".join([
            prefix,
            f"{suppliers} 的{operation}已连续失败 4 次（首次尝试 + 3 次自动重试），系统已停止自动重试。",
            f"最后错误：{error}",
            "请人工核对表单副本和飞书权限后处理。",
        ])
    if purpose == "internal_delivery_manual_required":
        return "\n".join([
            prefix,
            "一条系统通知连续投递 4 次失败，已停止自动重试，请人工核对并处理。",
            f"原通知用途：{facts.get('failed_purpose') or '未知'}。",
            f"失败原因：{facts.get('last_error') or '未记录'}。",
        ])
    return f"{prefix}。已收到，系统已记录。"


def _internal_topic_for_inquiry(ledger: Any, inquiry_id: str) -> tuple[str, str]:
    """功能：执行“ internal topic for inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    finder = getattr(ledger, "find_records_by_field", None)
    records = finder("询价ID", inquiry_id) if callable(finder) else ledger.list_records(page_size=500)
    for record in records:
        binding = field_json(record, "topic_binding_json")
        internal = binding.get("internal_topic") if isinstance(binding, dict) else {}
        if isinstance(internal, dict):
            chat_id = str(internal.get("chat_id") or "")
            topic_id = str(internal.get("root_message_id") or internal.get("topic_id") or "")
            if topic_id:
                return chat_id, topic_id
    return "", ""


def _request_human_delivery_review(*, clients: dict[str, Any], inquiry_id: str, source_message_id: str, failed_target_topic: str, failed_purpose: str, last_error: str) -> dict[str, Any]:
    """功能：执行“ request human delivery review”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id、source_message_id、failed_target_topic、failed_purpose、last_error；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if failed_purpose == "internal_delivery_manual_required":
        return {"ok": False, "reason": "manual_notice_not_retried"}
    target_chat, target_topic = _internal_topic_for_inquiry(clients["runtime_ledger"], inquiry_id)
    if not target_topic or target_topic == failed_target_topic:
        return {"ok": False, "reason": "internal_target_unavailable_or_same"}
    return deliver_notification(
        clients=clients,
        inquiry_id=inquiry_id,
        source_message_id=f"manual-review:{source_message_id}",
        target_chat_id=target_chat,
        root_message_id=target_topic,
        purpose="internal_delivery_manual_required",
        facts={"failed_purpose": failed_purpose, "last_error": last_error, "internal_chat_id": target_chat},
    )


def deliver_notification(*, clients: dict[str, Any], inquiry_id: str, source_message_id: str, target_chat_id: str, root_message_id: str, purpose: str, facts: dict[str, Any], supplier: str = "", _text_override: str = "") -> dict[str, Any]:
    """功能：执行“deliver notification”对应的既有处理步骤，不改变调用约定。

关键参数：clients、inquiry_id、source_message_id、target_chat_id、root_message_id、purpose、facts、supplier；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger = clients["runtime_ledger"]
    key = f"runtime_notice:{inquiry_id}:{source_message_id}:{purpose}:{target_chat_id}:{root_message_id}"
    rendered_facts = {"inquiry_id": inquiry_id, "supplier": supplier, **facts}
    text = _text_override or notification_text(purpose, rendered_facts)
    card = notification_card(purpose, rendered_facts)
    task = prepare_outbox_task(task_key=key, inquiry_id=inquiry_id, source_message_id=source_message_id, target_chat_id=target_chat_id, root_message_id=root_message_id, purpose=purpose, payload={"text": text, "card": card, "supplier": supplier, "facts": facts})
    if task["status"] == "SENT":
        return {"ok": True, "idempotent": True, "message_id": task["message_id"], "purpose": purpose}
    if task["status"] == "UNCERTAIN":
        return {"ok": False, "reason": "outbox_uncertain", "task_key": key, "purpose": purpose}
    if task["status"] == "HUMAN_REQUIRED":
        return {"ok": False, "reason": "outbox_human_required", "task_key": key, "purpose": purpose}
    finder = getattr(ledger, "find_records_by_field", None)
    records = finder("幂等键", key) if callable(finder) else ledger.list_records(page_size=500)
    for record in records:
        if field_text(record, "幂等键") == key and field_text(record, "脚本执行状态") == "success":
            mark_outbox_sent(key, field_text(record, "投递消息ID"))
            result = {"ok": True, "idempotent": True, "message_id": field_text(record, "投递消息ID"), "purpose": purpose}
            append_event(inquiry_id, event_key=key, operation="runtime_notification", actor="runtime", result=result, context={"purpose": purpose, "target_chat_id": target_chat_id, "root_message_id": root_message_id, "supplier": supplier})
            return result
    if is_invalid_reply_anchor(root_message_id):
        # 历史任务可能把 omt_ 话题 ID 存成回复锚点；reply 接口只接受 om_ 消息 ID。
        # 无效锚点不再重试外发，直接标记终态，也不发送人工核对通知。
        mark_outbox_failed(key, "invalid_message_anchor_not_retried", max_attempts=0)
        ledger.create_record({"技术记录ID": f"notice-{inquiry_id}-{source_message_id[-8:]}", "询价ID": inquiry_id, "消息ID": source_message_id, "群ID": target_chat_id, "处理阶段": "Runtime模板投递", "脚本执行状态": "failed", "幂等键": key, "错误信息": "invalid_message_anchor:reply_target_is_not_an_om_message_id", "脚本输出摘要": {"purpose": purpose, "supplier": supplier, "template": True, "anchor": root_message_id}})
        result = {"ok": False, "reason": "invalid_message_anchor", "task_key": key, "purpose": purpose}
        append_event(inquiry_id, event_key=key, operation="runtime_notification", actor="runtime", result=result, context={"purpose": purpose, "target_chat_id": target_chat_id, "root_message_id": root_message_id, "supplier": supplier, "facts": facts})
        return result
    while True:
        attempt = mark_outbox_sending(key)
        if attempt is None:
            return {"ok": False, "reason": "outbox_in_progress", "task_key": key, "purpose": purpose}
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            reply_card = getattr(clients["main_table"].feishu, "reply_card_in_topic", None)
            sent = reply_card(root_message_id, card) if card and callable(reply_card) else clients["main_table"].feishu.reply_in_topic(root_message_id, text)
            message_id = str(sent.get("message_id") or "")
            mark_outbox_sent(key, message_id)
        except Exception as exc:
            failed = mark_outbox_failed(key, str(exc), max_attempts=MAX_NOTIFICATION_DELIVERY_ATTEMPTS)
            ledger.create_record({"技术记录ID": f"notice-{inquiry_id}-{source_message_id[-8:]}", "询价ID": inquiry_id, "消息ID": source_message_id, "群ID": target_chat_id, "处理阶段": "Runtime模板投递", "脚本执行状态": "failed", "幂等键": key, "错误信息": str(exc)[:500], "脚本输出摘要": {"purpose": purpose, "supplier": supplier, "template": True, "attempts": failed["attempts"]}})
            if failed["status"] == "FAILED":
                continue
            human_notice = _request_human_delivery_review(clients=clients, inquiry_id=inquiry_id, source_message_id=source_message_id, failed_target_topic=root_message_id, failed_purpose=purpose, last_error=failed["last_error"])
            result = {"ok": False, "reason": "delivery_human_required", "error": failed["last_error"], "attempts": failed["attempts"], "purpose": purpose, "human_notice": human_notice}
            append_event(inquiry_id, event_key=key, operation="runtime_notification", actor="runtime", result=result, context={"purpose": purpose, "target_chat_id": target_chat_id, "root_message_id": root_message_id, "supplier": supplier, "facts": facts})
            return result
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            ledger.create_record({"技术记录ID": f"notice-{inquiry_id}-{source_message_id[-8:]}", "询价ID": inquiry_id, "消息ID": source_message_id, "投递消息ID": message_id, "群ID": target_chat_id, "群类型": "供应商群" if supplier and target_chat_id != str(facts.get("internal_chat_id") or "") else "内部群", "处理阶段": "Runtime模板投递", "原始消息内容": text, "脚本执行状态": "success", "幂等键": key, "脚本输出摘要": {"purpose": purpose, "supplier": supplier, "template": True, "message_type": "interactive" if card else "text"}})
        except Exception as exc:
            result = {"ok": True, "message_id": message_id, "text": text, "purpose": purpose, "storage_degraded": True, "storage_error": str(exc)[:500]}
        else:
            result = {"ok": True, "message_id": message_id, "text": text, "purpose": purpose}
        append_event(inquiry_id, event_key=key, operation="runtime_notification", actor="runtime", raw_text=text, result=result, context={"purpose": purpose, "target_chat_id": target_chat_id, "root_message_id": root_message_id, "supplier": supplier, "facts": facts})
        return result


def recover_outbox_notification(*, clients: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“recover outbox notification”对应的既有处理步骤，不改变调用约定。

关键参数：clients、task；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    status = str(task.get("status") or "")
    if status not in {"PENDING", "FAILED"}:
        return {"ok": False, "ignored": True, "reason": f"outbox_{status.lower() or 'unknown'}", "task_key": str(task.get("task_key") or "")}
    if is_invalid_reply_anchor(str(task.get("root_message_id") or "")):
        # 无效回复锚点（omt_ 话题 ID 或空）不能重放：跳过外发并标记终态。
        mark_outbox_failed(str(task.get("task_key") or ""), "invalid_message_anchor_not_retried", max_attempts=0)
        return {"ok": False, "ignored": True, "reason": "invalid_message_anchor", "task_key": str(task.get("task_key") or "")}
    payload = task.get("payload") if isinstance(task.get("payload"), dict) else {}
    return deliver_notification(
        clients=clients,
        inquiry_id=str(task.get("inquiry_id") or ""),
        source_message_id=str(task.get("source_message_id") or ""),
        target_chat_id=str(task.get("target_chat_id") or ""),
        root_message_id=str(task.get("root_message_id") or ""),
        purpose=str(task.get("purpose") or ""),
        facts=payload.get("facts") if isinstance(payload.get("facts"), dict) else {},
        supplier=str(payload.get("supplier") or ""),
        _text_override=str(payload.get("text") or ""),
    )
