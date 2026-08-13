"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from bitable_client import BitableClient
from feishu_client import FeishuClient
from llm_parser import parse_internal_topic_post
from active_inquiry_store import ActiveInquiryStore

from .context import field_json, field_text, supplier_topic_body
from .token_audit import runtime_ledger_token_audit
from .inquiry_audit import append_event, append_pending_event, promote_pending_events
from .product_catalog import CatalogError, validate_inquiry_sku
from .shadow_sqlite import append_branch_message, mark_inquiry_fanout_confirmed, next_inquiry_sequence, runtime_lease
from .supplier_fanout import attach_fanout_binding, deliver_supplier_fanout, prepare_supplier_fanout
from .wecom_channels import ChannelDirectiveError, extract_channel_directives, resolve_channel_assignments, resolve_configured_supplier_assignments
from .wecom_form_ledger import form_plan, prepare_form_plan, retryable_form_provision_inquiries
from .wecom_form_gateway import WecomFormGateway
from .wecom_form_service import provision_forms
from .internal_requirements import extract_internal_requirements, merge_internal_requirements


# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")


def _now() -> datetime:
    """功能：执行“ now”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(TZ)


def _date_display(value: datetime) -> str:
    """功能：执行“ date display”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    local = value.astimezone(TZ)
    return local.strftime("%Y/%m/%d")


def _time_display(value: datetime) -> str:
    """功能：执行“ time display”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return value.astimezone(TZ).strftime("%H:%M")


def _wecom_read_url(task: dict[str, Any]) -> str:
    public_url = str(task.get("public_url") or "")
    copied_app_token = str(task.get("copied_app_token") or "")
    table_id = str(task.get("table_id") or "")
    if not public_url or not copied_app_token:
        return ""
    origin = public_url.split("/share/", 1)[0].rstrip("/")
    if not origin or origin == public_url.rstrip("/"):
        parts = public_url.split("/")
        origin = "/".join(parts[:3]) if len(parts) >= 3 else ""
    if not origin:
        return ""
    url = f"{origin}/base/{copied_app_token}"
    return f"{url}?table={table_id}" if table_id else url


def _wecom_ready_links(tasks: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    form_links: list[str] = []
    read_links: list[str] = []
    for item in tasks:
        if item.get("status") != "READY":
            continue
        supplier = str(item.get("supplier") or "")
        public_url = str(item.get("public_url") or "")
        if supplier and public_url:
            form_links.append(f"{supplier}：{public_url}")
        read_url = _wecom_read_url(item)
        if supplier and read_url:
            read_links.append(f"{supplier}：{read_url}")
    return form_links, read_links


def _ledger_records_by_field(ledger: Any, field_name: str, value: str) -> list[dict[str, Any]]:
    """功能：执行“ ledger records by field”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、field_name、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    finder = getattr(ledger, "find_records_by_field", None)
    return finder(field_name, value) if callable(finder) else ledger.list_records(page_size=500)


def _next_inquiry_id(main: BitableClient) -> str:
    """功能：执行“ next inquiry id”对应的既有处理步骤，不改变调用约定。

关键参数：main；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    prefix = _now().strftime("%Y%m%d")
    sequence = 0
    for record in main.list_records(page_size=500):
        value = field_text(record, "id")
        if not value.startswith(prefix + "-"):
            continue
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            sequence = max(sequence, int(value.rsplit("-", 1)[1]))
        except (IndexError, ValueError):
            pass
    return f"{prefix}-{next_inquiry_sequence(prefix, sequence):03d}"


def _normalized_suppliers(values: Any, groups: dict[str, str], aliases: dict[str, str]) -> list[str]:
    """功能：执行“ normalized suppliers”对应的既有处理步骤，不改变调用约定。

关键参数：values、groups、aliases；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    canonical = {name.casefold(): name for name in groups}
    result: list[str] = []
    for value in values if isinstance(values, list) else []:
        raw = str(value or "").strip()
        name = aliases.get(raw) or aliases.get(raw.casefold()) or canonical.get(raw.casefold())
        if name and name in groups and name not in result:
            result.append(name)
    return result


def _anchor(feishu: FeishuClient, chat_id: str, text: str, inquiry_id: str, mode: str) -> dict[str, Any]:
    """功能：执行“ anchor”对应的既有处理步骤，不改变调用约定。

关键参数：feishu、chat_id、text、inquiry_id、mode；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if mode == "对话式":
        root = feishu.send_text_to_chat(chat_id, text)
        root_id = str(root.get("message_id") or "")
        if not root_id:
            raise RuntimeError("message_id missing after sending supplier inquiry root")
        thread = feishu.reply_text_in_thread(root_id, f"询价ID：{inquiry_id}\n后续的报价和时效都请回复在这个话题里面。")
        topic_id = str(thread.get("topic_id") or thread.get("thread_id") or thread.get("root_id") or thread.get("parent_id") or thread.get("message_id") or root_id)
        return {"chat_id": chat_id, "chat_mode": "对话式", "topic_id": topic_id, "root_message_id": root_id, "message_id": str(thread.get("message_id") or ""), "thread_opening_message_id": str(thread.get("message_id") or "")}
    topic = feishu.create_topic(chat_id, text)
    return {**topic, "chat_id": chat_id, "chat_mode": mode or "话题式"}


def _missing(parsed: dict[str, Any], suppliers: list[str]) -> list[str]:
    """功能：执行“ missing”对应的既有处理步骤，不改变调用约定。

关键参数：parsed、suppliers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    required = {
        "quantity": parsed.get("quantity"), "weight_kg": parsed.get("weight_kg"),
        "volume_raw": parsed.get("volume_raw"), "destination_country_code": parsed.get("destination_country_code"),
        "destination_display_zh": parsed.get("destination_display_zh"), "shipping_method": parsed.get("shipping_method"),
        "requested_suppliers": suppliers, "clean_inquiry_text": str(parsed.get("clean_inquiry_text") or "").strip(),
    }
    return [name for name, value in required.items() if value in (None, "", [])]


def _missing_text(missing: list[str]) -> str:
    """功能：执行“ missing text”对应的既有处理步骤，不改变调用约定。

关键参数：missing；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    labels = {"quantity": "数量", "weight_kg": "重量", "volume_raw": "体积", "destination_country_code": "目的地国家", "destination_display_zh": "目的地", "shipping_method": "运输方式", "requested_suppliers": "供应商", "clean_inquiry_text": "询价内容"}
    return f"新询价已解析，缺 {'、'.join(labels.get(item, item) for item in missing)}。\n请直接在本话题继续补充。"


def _sku_required(config: dict[str, Any]) -> bool:
    """功能：执行“ sku required”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    features = config.get("features", {}) if isinstance(config.get("features"), dict) else {}
    return bool(features.get("v09_sku_required", features.get("v08_sku_matching", config.get("version") == "v0.9")))


def _continued_inquiry_text(ledger: Any, *, chat_id: str, topic_id: str, message_id: str, raw_text: str) -> str:
    """功能：执行“ continued inquiry text”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、chat_id、topic_id、message_id、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    failures = [record for record in _ledger_records_by_field(ledger, "internal_topic_id", topic_id)
                if field_text(record, "处理阶段") in {"内部话题建单解析", "SKU目录校验"}
                and field_text(record, "脚本执行状态") == "failed"
                and field_text(record, "群ID") == chat_id
                and field_text(record, "internal_topic_id") == topic_id
                and field_text(record, "消息ID") != message_id]
    if not failures:
        return raw_text
    latest = failures[-1]
    original = str(field_json(latest, "脚本输出摘要").get("retry_source_text") or "").strip()
    if not original:
        original = field_text(failures[0], "原始消息内容").strip()
    return "\n".join((original, raw_text)).strip() if original and raw_text.strip() != original else raw_text


def _apply_catalog_measurements(parsed: dict[str, Any], sku: dict[str, Any]) -> None:
    """功能：执行“ apply catalog measurements”对应的既有处理步骤，不改变调用约定。

关键参数：parsed、sku；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    weight = str(sku.get("weight_kg") or "").strip()
    volume = str(sku.get("volume_raw") or "").strip()
    if not weight or not volume:
        raise CatalogError("SKU 目录缺少重量或外包装尺寸")
    parsed["weight_kg"] = float(weight)
    parsed["volume_raw"] = volume

    body = str(parsed.get("clean_inquiry_text") or "").strip()
    weight_text, volume_text = f"{weight}kg", volume
    body, weight_count = re.subn(r"\d+(?:\.\d+)?\s*kg", weight_text, body, count=1, flags=re.IGNORECASE)
    body, volume_count = re.subn(
        r"\d+(?:\.\d+)?(?:\s*[*x×]\s*\d+(?:\.\d+)?){2}\s*(?:cm|mm)?",
        volume_text,
        body,
        count=1,
        flags=re.IGNORECASE,
    )
    missing_text = " ".join(value for value, count in ((weight_text, weight_count), (volume_text, volume_count)) if not count)
    if missing_text:
        method = str(parsed.get("shipping_method") or "").strip()
        if method and method in body:
            body = body.replace(method, f"{missing_text} {method}", 1)
        else:
            body = f"{body} {missing_text}".strip()
    parsed["clean_inquiry_text"] = body


def _tax_payer(parsed: dict[str, Any], raw_text: str) -> str:
    """功能：执行“ tax payer”对应的既有处理步骤，不改变调用约定。

关键参数：parsed、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    explicit = str(parsed.get("tax_payer") or parsed.get("税费归属") or "").strip()
    if explicit:
        return explicit
    text = f"{raw_text}\n{parsed.get('clean_inquiry_text') or ''}"
    match = re.search(r"(?:税费?|关税|税金)\s*(?:由|为)\s*([^，。；;\n]{1,30}?)(?:承担|支付|负责|付|[，。；;\n]|$)", text)
    if match:
        return match.group(1).strip()
    match = re.search(r"([^，。；;\n]{1,30}?)(?:承担|支付|负责)\s*(?:税费?|关税|税金)", text)
    return match.group(1).strip() if match else ""


def _create_inquiry_unlocked(
    *, clients: dict[str, BitableClient], config: dict[str, Any], chat_id: str, topic_id: str,
    message_id: str, sender_id: str, sender_name: str, raw_text: str, parsed_json: str = "",
) -> dict[str, Any]:
    """功能：执行“ create inquiry unlocked”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、chat_id、topic_id、message_id、sender_id、sender_name、raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger, main = clients["runtime_ledger"], clients["main_table"]
    raw_text = _continued_inquiry_text(ledger, chat_id=chat_id, topic_id=topic_id, message_id=message_id, raw_text=raw_text)
    features = config.get("features", {}) if isinstance(config.get("features"), dict) else {}
    form_feature = bool(features.get("wecom_inquiry_form"))
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        directives = extract_channel_directives(raw_text) if form_feature else None
    except ChannelDirectiveError as exc:
        return {"ok": False, "reason": "invalid_channel_directive", "error": str(exc)}
    parser_text = directives.clean_text if directives and directives.has_directives else raw_text
    def audit(result: dict[str, Any], parsed: Any = None) -> dict[str, Any]:
        """功能：执行“audit”对应的既有处理步骤，不改变调用约定。

关键参数：result、parsed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        event = {"event_key": f"create:{chat_id}:{topic_id}:{message_id}:{result.get('reason') or result.get('inquiry_id') or 'result'}", "operation": "internal_inquiry", "actor": "internal", "raw_text": raw_text, "analysis": parsed, "result": result, "context": {"chat_id": chat_id, "topic_id": topic_id, "message_id": message_id, "sender_id": sender_id}}
        inquiry_id = str(result.get("inquiry_id") or "")
        if inquiry_id:
            promote_pending_events(inquiry_id, chat_id, topic_id); append_event(inquiry_id, **event)
        else:
            append_pending_event(chat_id, topic_id, **event)
        return result
    groups = config.get("groups", {}) if isinstance(config.get("groups"), dict) else {}
    configured_internals = groups.get("internals")
    internal_chat_ids = [str(value).strip() for value in configured_internals] if isinstance(configured_internals, list) else []
    if not internal_chat_ids:
        internal_chat_id = str(groups.get("internal") or "").strip()
        internal_chat_ids = [internal_chat_id] if internal_chat_id else []

    if internal_chat_ids and chat_id not in internal_chat_ids:
        ledger.create_record({
            "技术记录ID": f"tech-non-internal-create-rejected-{message_id}",
            "消息ID": message_id,
            "群ID": chat_id,
            "群类型": "非内部群",
            "原始消息内容": raw_text,
            "处理阶段": "内部话题建单路由拒绝",
            "脚本执行状态": "ignored",
            "幂等键": f"create_topic_rejected:{chat_id}:{topic_id}",
            "错误信息": "create-inquiry-topic 仅允许内部群话题调用",
            "internal_topic_id": topic_id,
        })
        return audit({"ok": False, "ignored": True, "reason": "non_internal_chat"})
    idempotency = f"create_topic:{chat_id}:{topic_id}"
    for record in _ledger_records_by_field(ledger, "幂等键", idempotency):
        if field_text(record, "幂等键") == idempotency and field_text(record, "脚本执行状态") == "success":
            return audit({"ok": True, "idempotent": True, "inquiry_id": field_text(record, "询价ID")})
    suppliers = groups.get("suppliers", {}) if isinstance(groups.get("suppliers"), dict) else {}
    supplier_directory = config.get("supplier_directory", {}) if isinstance(config.get("supplier_directory"), dict) else {}
    if config.get("group_config_status", {}).get("source") != "bitable" or (not suppliers and not supplier_directory):
        reason = str(config.get("group_config_status", {}).get("error") or "群配置不可用或没有已启用供应商")
        reply_result: dict[str, Any] = {"sent": False}
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            sent = main.feishu.reply_in_topic(message_id, f"暂时无法创建询价：无法读取动态群配置。\n原因：{reason}")
            reply_result = {"sent": True, "message_id": str(sent.get("message_id") or "")}
        except Exception as exc:
            reply_result = {"sent": False, "error": str(exc)[:500]}
        ledger.create_record({"技术记录ID": f"tech-config-unavailable-{message_id}", "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "原始消息内容": raw_text, "处理阶段": "内部话题动态配置校验", "字段完整性": "缺字段", "缺失字段": "group_config_table", "脚本执行状态": "failed", "幂等键": idempotency, "错误信息": reason, "脚本输出摘要": {"operation": "load_dynamic_group_config", "group_config_status": config.get("group_config_status", {}), "reply": reply_result}, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id})
        return audit({"ok": False, "reason": "group_config_unavailable", "error": reason, "reply": reply_result})
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        if parsed_json:
            parsed = json.loads(parsed_json)
        else:
            with runtime_ledger_token_audit(ledger, message_id=message_id, chat_id=chat_id, stage="内部话题建单解析"):
                parsed = parse_internal_topic_post(parser_text, known_suppliers=list(supplier_directory or suppliers), supplier_aliases=config.get("supplier_aliases", {}), extract_sku=_sku_required(config))
    except json.JSONDecodeError:
        return audit({"ok": False, "reason": "invalid_parsed_json"})
    if not isinstance(parsed, dict) or parsed.get("parser_status") == "needs_human":
        ledger.create_record({"技术记录ID": f"tech-human-{message_id}", "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "原始消息内容": raw_text, "处理阶段": "内部话题建单解析", "LLM输出JSON": parsed if isinstance(parsed, dict) else {}, "脚本执行状态": "failed", "幂等键": idempotency, "错误信息": str(parsed.get("parser_error") if isinstance(parsed, dict) else "invalid parser result")})
        return audit({"ok": False, "action": "needs_human", "reason": "llm_parse_failed", "target": {"chat_id": chat_id, "topic_id": topic_id}}, parsed)
    if directives and directives.has_directives:
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            assignments = resolve_channel_assignments(directives, supplier_directory)
        except ChannelDirectiveError as exc:
            return audit({"ok": False, "reason": "invalid_channel_directive", "error": str(exc)}, parsed)
    elif form_feature and supplier_directory:
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            assignments = resolve_configured_supplier_assignments(parsed.get("requested_suppliers"), supplier_directory)
        except ChannelDirectiveError as exc:
            return audit({"ok": False, "reason": "invalid_supplier", "error": str(exc)}, parsed)
    else:
        requested = _normalized_suppliers(parsed.get("requested_suppliers"), suppliers, config.get("supplier_aliases", {}))
        assignments = tuple((supplier, "飞书") for supplier in requested)
    requested = [supplier for supplier, _ in assignments]
    feishu_requested = [supplier for supplier, channel in assignments if channel == "飞书"]
    wecom_requested = [supplier for supplier, channel in assignments if channel == "企业微信"]
    parsed["requested_suppliers"] = requested
    parsed["tax_payer"] = _tax_payer(parsed, parser_text)
    sku: dict[str, Any] | None = None
    if _sku_required(config):
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            sku = validate_inquiry_sku(parser_text, parsed.get("sku_suffix"))
            _apply_catalog_measurements(parsed, sku)
        except CatalogError as exc:
            reason = str(exc)
            reply = main.feishu.reply_in_topic(message_id, f"未创建询价：SKU 校验失败。{reason}\n请将四位简化 SKU 单独放在最后一行，例如：SKU: 1234")
            ledger.create_record({"技术记录ID": f"tech-sku-{message_id}", "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "原始消息内容": raw_text, "处理阶段": "SKU目录校验", "脚本执行状态": "failed", "幂等键": f"sku_validation:{chat_id}:{topic_id}", "错误信息": reason, "脚本输出摘要": {"sku_suffix": parsed.get("sku_suffix", ""), "reply_message_id": str(reply.get("message_id") or ""), "retry_source_text": raw_text}, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id})
            return audit({"ok": False, "reason": "sku_validation_failed", "error": reason}, parsed)
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        main.ensure_fields()
    except Exception as exc:
        reason = f"主表字段初始化失败：{str(exc)[:300]}"
        ledger.create_record({"技术记录ID": f"tech-main-schema-{message_id}", "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "处理阶段": "主表字段初始化", "脚本执行状态": "failed", "幂等键": f"main_schema:{chat_id}:{topic_id}", "错误信息": reason})
        return audit({"ok": False, "reason": "main_schema_failed", "error": reason}, parsed)
    missing = _missing(parsed, requested)
    if missing:
        reply_result: dict[str, Any] = {"sent": False}
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            sent = main.feishu.reply_in_topic(message_id, _missing_text(missing))
            reply_result = {"sent": True, "message_id": str(sent.get("message_id") or "")}
        except Exception as exc:
            reply_result = {"sent": False, "error": str(exc)[:500]}
        ledger.create_record({"技术记录ID": f"tech-missing-{message_id}", "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "原始消息内容": raw_text, "处理阶段": "内部话题建单解析", "LLM输出JSON": parsed, "字段完整性": "缺字段", "缺失字段": "、".join(missing), "脚本执行状态": "failed", "幂等键": idempotency, "脚本输出摘要": {"operation": "parse_internal_topic_post", "missing_reply": reply_result, "retry_source_text": raw_text}, "错误信息": "缺少必填字段", "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id, "requested_suppliers": requested})
        return audit({"ok": False, "missing_fields": missing, "missing_reply": reply_result}, parsed)
    inquiry_id = _next_inquiry_id(main)
    created = _now()
    deadline = created + timedelta(hours=int(config.get("defaults", {}).get("quote_window_hours", 24)))
    internal_requirements = merge_internal_requirements({}, extract_internal_requirements(raw_text))
    main_fields = {"id": inquiry_id, "SKU": sku["sku"] if sku else "", "状态": "未完成", "进度": f"0/{len(requested)}", "发起时间": _date_display(created), "发起具体时间": _time_display(created), "截止时间": _date_display(deadline), "截止具体时间": _time_display(deadline), "发起人": sender_name or sender_id or "未知员工", "数量": f"{parsed.get('quantity')}{parsed.get('quantity_unit', '台')}", "单件重量KG": str(parsed.get("weight_kg") or ""), "体积尺寸CM": str(parsed.get("volume_raw") or ""), "运输方式": parsed.get("shipping_method", ""), "税费归属": parsed.get("tax_payer", ""), "目的地": parsed.get("destination_display_zh", ""), "区域": parsed.get("destination_region", ""), "订单阶段": "QUOTING", "订单状态说明": "询价分发中", "供应商状态概览": "\n".join(f"{company}: PENDING 未回复" for company in requested), "价格推荐": "", "时效推荐": "", "汇率显示": "", "是否异常": "无", "异常摘要": "", "员工确认供应商": "", "最终价格": "", "最终时效": "", "最终物流公司": ""}
    visible_body = supplier_topic_body(inquiry_id, str(parsed.get("clean_inquiry_text") or ""), shipping_method=str(parsed.get("shipping_method") or ""), tax_payer=str(parsed.get("tax_payer") or ""), internal_requirements=internal_requirements)
    plan = prepare_supplier_fanout(source_key=idempotency, inquiry_id=inquiry_id, internal_chat_id=chat_id, internal_topic_id=message_id, main_fields=main_fields, suppliers={company: {"chat_id": suppliers[company], "chat_mode": str(groups.get("supplier_chat_modes", {}).get(company) or ""), "body": visible_body} for company in feishu_requested})
    inquiry_id = plan["inquiry_id"]
    if not plan.get("binding_record_id"):
        attach_fanout_binding(source_key=idempotency, ledger=ledger, fields={"技术记录ID": f"tech-{inquiry_id}-create-topic", "询价ID": inquiry_id, "消息ID": message_id, "群ID": chat_id, "群类型": "内部群", "原始消息内容": raw_text, "处理阶段": "内部话题建单并转发", "LLM输出JSON": parsed, "字段完整性": "完整", "脚本执行状态": "processing", "幂等键": idempotency, "脚本输出摘要": {"inquiry_id": inquiry_id, "forwarded_suppliers": [], "sku": sku or {}, "measurement_source": "sku_catalog" if sku else "employee_or_parser", "internal_requirements": internal_requirements}, "internal_topic_id": topic_id, "internal_topic_message_id": message_id, "internal_topic_chat_id": chat_id, "requested_suppliers": requested, "forwarded_suppliers": [], "topic_binding_json": {"internal_topic": {"chat_id": chat_id, "topic_id": topic_id, "root_message_id": message_id}, "supplier_topics": {}, "internal_requirements_json": internal_requirements}})
    result = deliver_supplier_fanout(clients=clients, source_key=idempotency, quote_window_hours=int(config.get("defaults", {}).get("quote_window_hours", 24)))
    if result.get("all_sent"):
        ActiveInquiryStore().initialize_workflow(inquiry_id, requested)
    wecom_result: dict[str, Any] = {"ok": True, "tasks": []}
    if wecom_requested:
        prepare_form_plan(inquiry_id=inquiry_id, source_key=idempotency, internal_chat_id=chat_id, internal_topic_id=topic_id, source_message_id=message_id, inquiry_body=visible_body, suppliers=wecom_requested)
        wecom_result = provision_forms(inquiry_id=inquiry_id, config=config, gateway=WecomFormGateway(main.feishu))
        if not wecom_result.get("ok"):
            binding_record = next((record for record in _ledger_records_by_field(ledger, "幂等键", idempotency) if field_text(record, "幂等键") == idempotency), None)
            if binding_record:
                ledger.update_record(binding_record["record_id"], {"脚本执行状态": "processing"})
    if result.get("all_sent") and wecom_result.get("ok") and not plan.get("confirmation_sent"):
        links, read_links = _wecom_ready_links([item for item in wecom_result.get("tasks", []) if isinstance(item, dict)])
        text = f"询价ID：{inquiry_id}\n已创建供应商话题：{'、'.join(feishu_requested) or '无'}"
        if links: text += "\n企业微信表单链接（填写）：\n" + "\n".join(links)
        if read_links: text += "\n企业微信提交查看链接（查看全部提交）：\n" + "\n".join(read_links)
        reply = main.feishu.reply_in_topic(message_id, text)
        binding_record = next((record for record in _ledger_records_by_field(ledger, "幂等键", idempotency) if field_text(record, "幂等键") == idempotency), None)
        if binding_record:
            bindings = field_json(binding_record, "topic_binding_json")
            internal = bindings.get("internal_topic", {}) if isinstance(bindings, dict) else {}
            if isinstance(internal, dict):
                internal["reply_message_id"] = str(reply.get("message_id") or "")
                ledger.update_record(binding_record["record_id"], {"topic_binding_json": json.dumps(bindings, ensure_ascii=False)})
        mark_inquiry_fanout_confirmed(idempotency)
    return audit({"ok": bool(result.get("all_sent") and wecom_result.get("ok")), "inquiry_id": inquiry_id, "requested_suppliers": requested, "forwarded": result.get("forwarded", {}), "fanout": result, "wecom_forms": wecom_result}, parsed)


def create_inquiry(**kwargs: Any) -> dict[str, Any]:
    """功能：执行“create inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：**kwargs；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    scope = f"create:{kwargs.get('chat_id') or ''}:{kwargs.get('topic_id') or ''}"
    with runtime_lease(scope) as lease:
        if not lease["acquired"]:
            return {"ok": False, "ignored": True, "reason": "inquiry_busy"}
        return _create_inquiry_unlocked(**kwargs)


def recover_wecom_form_provisioning(*, clients: dict[str, BitableClient], config: dict[str, Any]) -> list[dict[str, Any]]:
    """功能：执行“recover wecom form provisioning”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger = clients["runtime_ledger"]
    recovered: list[dict[str, Any]] = []
    for inquiry_id in retryable_form_provision_inquiries():
        plan = form_plan(inquiry_id)
        if not plan:
            continue
        source_key = str(plan.get("source_key") or "")
        binding = next((
            row for row in _ledger_records_by_field(ledger, "幂等键", source_key)
            if field_text(row, "幂等键") == source_key and field_json(row, "topic_binding_json")
        ), None)
        if not binding:
            recovered.append({"inquiry_id": inquiry_id, "ok": False, "reason": "wecom_form_binding_missing"})
            continue
        parsed = field_json(binding, "LLM输出JSON")
        if not parsed:
            recovered.append({"inquiry_id": inquiry_id, "ok": False, "reason": "wecom_form_parsed_inquiry_missing"})
            continue
        result = create_inquiry(
            clients=clients,
            config=config,
            chat_id=str(field_text(binding, "internal_topic_chat_id") or plan.get("internal_chat_id") or ""),
            topic_id=str(field_text(binding, "internal_topic_id") or plan.get("internal_topic_id") or ""),
            message_id=str(field_text(binding, "internal_topic_message_id") or plan.get("source_message_id") or ""),
            sender_id=str(field_text(binding, "发送人ID") or ""),
            sender_name=str(field_text(binding, "发送人名称") or ""),
            raw_text=field_text(binding, "原始消息内容"),
            parsed_json=json.dumps(parsed, ensure_ascii=False),
        )
        recovered.append({"inquiry_id": inquiry_id, **result})
    return recovered


def create_transport_change_inquiry(
    *, clients: dict[str, BitableClient], config: dict[str, Any], source_binding: dict[str, Any],
    source_inquiry_id: str, company: str, shipping_method: str, source_message_id: str,
    sender_id: str, sender_name: str, raw_text: str,
) -> dict[str, Any]:
    """功能：执行“create transport change inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、source_binding、source_inquiry_id、company、shipping_method、source_message_id、sender_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    main, supplier, ledger = clients["main_table"], clients["supplier_table"], clients["runtime_ledger"]
    idempotency = f"transport_change:{source_inquiry_id}:{source_message_id}:{company}:{shipping_method}"
    for record in _ledger_records_by_field(ledger, "幂等键", idempotency):
        if field_text(record, "幂等键") == idempotency and field_text(record, "脚本执行状态") == "success":
            return {"ok": True, "idempotent": True, "inquiry_id": field_text(record, "询价ID"), "supplier": company, "shipping_method": shipping_method}
    old_parsed = dict(source_binding.get("parsed") or {})
    bindings = source_binding.get("bindings") if isinstance(source_binding.get("bindings"), dict) else {}
    internal_requirements = bindings.get("internal_requirements_json", {}) if isinstance(bindings, dict) else {}
    internal = bindings.get("internal_topic") if isinstance(bindings.get("internal_topic"), dict) else {}
    supplier_meta = (bindings.get("supplier_topics") or {}).get(company, {})
    if not isinstance(supplier_meta, dict) or not supplier_meta.get("chat_id"):
        return {"ok": False, "reason": "supplier_topic_not_found"}
    new_id = _next_inquiry_id(main)
    body, parsed = _transport_change_parsed_inquiry(old_parsed, shipping_method, company)
    feishu = main.feishu
    internal_text = f"询价ID：{new_id}\n请转发给 {company}\n{body}"
    internal_created = feishu.create_topic(str(internal.get("chat_id") or ""), internal_text)
    internal_topic_id = str(internal_created.get("topic_id") or internal_created.get("message_id") or "")
    internal_root = str(internal_created.get("root_message_id") or internal_created.get("message_id") or "")
    forwarded = _anchor(feishu, str(supplier_meta["chat_id"]), supplier_topic_body(new_id, body, shipping_method=shipping_method, tax_payer=str(parsed.get("tax_payer") or ""), internal_requirements=internal_requirements), new_id, str(supplier_meta.get("chat_mode") or ""))
    delivered_at = _now()
    forwarded["delivered_at"] = delivered_at.isoformat()
    forwarded["reply_deadline_at"] = (delivered_at + timedelta(hours=int(config.get("defaults", {}).get("quote_window_hours", 24)))).isoformat()
    visible_body = supplier_topic_body(new_id, body, shipping_method=shipping_method, tax_payer=str(parsed.get("tax_payer") or ""), internal_requirements=internal_requirements)
    append_branch_message(new_id, company, message_id=f"outbound:{new_id}:{company}:{forwarded.get('root_message_id') or forwarded.get('topic_id')}", name="客户", content=visible_body, kind="outbound_inquiry")
    ActiveInquiryStore().initialize_workflow(new_id, [company])
    created, deadline = delivered_at, datetime.fromisoformat(forwarded["reply_deadline_at"])
    source_record = main.find_one_by_field("id", source_inquiry_id) or {}
    source_sku = field_text(source_record, "SKU")
    main.create_record({"id": new_id, "SKU": source_sku, "状态": "未完成", "进度": "0/1", "发起时间": _date_display(created), "发起具体时间": _time_display(created), "截止时间": _date_display(deadline), "截止具体时间": _time_display(deadline), "发起人": sender_name or sender_id or "未知员工", "数量": f"{parsed.get('quantity')}{parsed.get('quantity_unit', '台')}", "单件重量KG": parsed.get("weight_kg", ""), "体积尺寸CM": parsed.get("volume_raw", ""), "运输方式": shipping_method, "税费归属": parsed.get("tax_payer", ""), "目的地": parsed.get("destination_display_zh", ""), "区域": parsed.get("destination_region", ""), "订单阶段": "QUOTING", "订单状态说明": "运输方式变更后独立询价，等待供应商报价", "供应商状态概览": f"{company}: PENDING 未回复", "价格推荐": "", "时效推荐": "", "汇率显示": "", "是否异常": "无", "异常摘要": "", "员工确认供应商": "", "最终价格": "", "最终时效": "", "最终物流公司": ""})
    supplier.create_record({"询价ID": new_id, "报价ID": f"{new_id}-{company}-pending", "供应商回复消息ID": "", "供应商名称": company, "供应商群ID": forwarded["chat_id"], "供应商话题ID": forwarded["topic_id"], "报价状态": "供应商未回复", "供应商状态码": "PENDING", "报价类型": "标准报价", "原始回复内容": "", "运输方式": shipping_method, "原运输方式": shipping_method, "是否运输方式变更": "否", "供应商建议运输方式": ""})
    historical = {"source_inquiry_id": source_inquiry_id, "supplier": company, "valid_for_recommendation": False}
    binding = {"internal_topic": {"chat_id": str(internal.get("chat_id") or ""), "topic_id": internal_topic_id, "root_message_id": internal_root}, "supplier_topics": {company: forwarded}, "internal_requirements_json": internal_requirements}
    ledger.create_record({"技术记录ID": f"tech-{new_id}-transport-change-create", "询价ID": new_id, "消息ID": source_message_id, "群ID": str(internal.get("chat_id") or ""), "群类型": "内部群", "发送人ID": sender_id, "发送人名称": sender_name or sender_id, "原始消息内容": raw_text, "处理阶段": "运输方式变更创建独立询价", "脚本执行状态": "success", "字段完整性": "完整", "幂等键": idempotency, "LLM输出JSON": parsed, "脚本输出摘要": {"inquiry_id": new_id, "historical_reference": historical, "source_inquiry_id": source_inquiry_id}, "topic_binding_json": binding, "internal_topic_id": internal_topic_id, "internal_topic_message_id": internal_root, "internal_topic_chat_id": str(internal.get("chat_id") or ""), "requested_suppliers": [company], "forwarded_suppliers": [company]})
    result = {"ok": True, "inquiry_id": new_id, "supplier": company, "shipping_method": shipping_method, "internal_topic_id": internal_topic_id, "supplier_topic_id": forwarded["topic_id"], "historical_reference": historical}
    append_event(new_id, event_key=idempotency, operation="transport_change_inquiry_created", actor="internal", raw_text=raw_text, analysis=parsed, result=result, context={"source_inquiry_id": source_inquiry_id, "message_id": source_message_id, "supplier": company})
    return result


def _transport_change_parsed_inquiry(
    source_parsed: dict[str, Any], shipping_method: str, company: str,
) -> tuple[str, dict[str, Any]]:
    """为运输方式子询价生成正文，不改写原文中的非运输方式说明。"""
    source_body = str(source_parsed.get("clean_inquiry_text") or "").strip()
    method_line = re.compile(r"^(?:运输方式|物流方式|发运方式)\s*[:：]\s*[^\n]+$", re.MULTILINE)
    if method_line.search(source_body):
        body = method_line.sub(f"运输方式：{shipping_method}", source_body, count=1)
    else:
        body = f"{source_body}\n运输方式：{shipping_method}".strip()
    parsed = {
        **source_parsed,
        "shipping_method": shipping_method,
        "requested_suppliers": [company],
        "clean_inquiry_text": body,
        "source_clean_inquiry_text": source_body,
    }
    return body, parsed
