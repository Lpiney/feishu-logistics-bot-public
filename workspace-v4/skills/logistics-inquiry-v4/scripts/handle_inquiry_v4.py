#!/usr/bin/env python3
"""职责：提供本模块的既有实现，供 V4 Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


# 1. 启动路径：让脚本可从任意当前目录运行，并找到 V4 模块和同目录适配器。
# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
if str(WORKSPACE_ROOT) not in os.sys.path:
    os.sys.path.insert(0, str(WORKSPACE_ROOT))
# 配置常量 SCRIPTS_DIR：值来自既有运行配置、官方接口约定或当前模块默认值。
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in os.sys.path:
    os.sys.path.insert(0, str(SCRIPTS_DIR))

# 2. 运行时服务依赖：本文件只编排它们，不在这里重新实现业务规则。
from feishu_client import FeishuClient
from logistics_v2.config import config_readiness_report, load_runtime_config, load_runtime_config_for_health
from logistics_v2.create_inquiry import create_inquiry
from logistics_v2.context import build_context_view
from logistics_v2.models import InboundTopic
from logistics_v2.supplier_reply import record_supplier_reply
from logistics_v2.internal_reply import record_internal_reply
from logistics_v2.operations import archive_orders, check_bitable, check_config, ensure_bitable_fields, migrate_optional_transit_time, process_deadlines, process_recovery, trace_report, trace_report_markdown
from logistics_v2.shadow_sqlite import archive_human_required_outbox_tasks
from logistics_v2.supplier_reply import refresh_status
from logistics_v2.wecom_form_gateway import WecomFormGateway
from logistics_v2.wecom_form_polling import process_wecom_forms
from llm_parser import parse_supplier_branch_history


# 3. 命令能力清单：供测试和外部调用方识别命令是只读、业务写入还是管理员写入。
#    命令函数本身仍负责实际执行；该表不会触发飞书或数据库操作。
# 配置常量 CLI_CONTRACTS：值来自既有运行配置、官方接口约定或当前模块默认值。
CLI_CONTRACTS = {
    "resolve-topic-route": "read", "build-inquiry-context": "read",
    "create-inquiry-topic": "business_write", "process-inbound-topic": "business_write", "record-supplier-topic-reply": "business_write", "record-internal-topic-reply": "business_write", "record-bound-topic-reply": "business_write",
    "archive-orders": "business_write", "trace-inquiry": "read", "refresh-status": "business_write", "check-config": "read", "check-bitable": "read",
    "ensure-bitable-fields": "schema_write", "check-feishu-token": "read",
    "command-help": "business_write", "bind-private-chat": "business_write", "refresh-admin-cache": "business_write",
    "preview-sku-catalog-sync": "read", "confirm-sku-catalog-sync": "admin_write",
    "restart-openclaw": "admin_write", "runtime-status": "read", "preview-add-group": "read", "confirm-add-group": "admin_write",
    "process-deadlines": "business_write", "process-recovery": "business_write",
    "archive-human-required": "admin_write",
    "process-wecom-check": "business_write",
    "migrate-optional-transit-time": "business_write",
    "migrate-runtime-data": "admin_write", "sync-bitable-index": "read", "runtime-health": "read",
    "refresh-exchange-rates": "admin_write",
}
# 以下导入属于管理员、帮助和维护命令，与上面的收件/报价业务服务分开。
from logistics_v2.help_command import command_help
from logistics_v2.private_identity import bind_private_chat
from logistics_v2.admin_cache import archive_and_reset_sessions, cached_authorized, refresh_admin_cache, restart_gateway
from logistics_v2.group_maintenance import confirm_add_group, preview_add_group
from logistics_v2.sku_catalog_sync import confirm as confirm_sku_catalog_sync, preview as preview_sku_catalog_sync


# 以下依赖由“兼容辅助函数”和各命令处理器使用。
from logistics_v2.tables import create_table_clients
from logistics_v2.topic_routing import TopicRoutingService
from logistics_v2.context import field_json, field_text
from logistics_v2.quote_normalizer import normalize_quote
from logistics_v2.anomaly import detect_price_anomaly as _detect_price_anomaly
from logistics_v2.supplier_reply import _main_updates
from logistics_v2.operations import trace_report
from logistics_v2.inquiry_audit import append_pending_event
from logistics_v2.shadow_sqlite import SQLiteRuntimeLedger
from logistics_v2.runtime_data_migration import migrate_legacy_runtime_data
from logistics_v2.shadow_sqlite import runtime_database_summary
from logistics_v2.runtime_status import build_runtime_status, format_runtime_status
from logistics_v2.exchange_rates import refresh_tavily_snapshot


# 4. 兼容辅助函数：保留给已有批处理、测试和旧调用点的稳定入口。
#    它们只做参数/格式转换，核心规则仍在 logistics_v2 内。
def runtime_ledger_from_config(config: dict[str, object]) -> SQLiteRuntimeLedger:
    """功能：执行“runtime ledger from config”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    del config
    return SQLiteRuntimeLedger()


# 配置常量 RUNTIME_CONFIG_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
RUNTIME_CONFIG_PATH = WORKSPACE_ROOT / "data" / "runtime_config_v4.json"
# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")


def load_json(path: Path, default: object) -> object:
    """功能：执行“load json”对应的既有处理步骤，不改变调用约定。

关键参数：path、default；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return default


def now() -> datetime:
    """功能：执行“now”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(TZ)


def display_time(value: datetime) -> str:
    """功能：执行“display time”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    local = value.astimezone(TZ)
    return f"{local.year}.{local.month}.{local.day}-{local.hour % 12 or 12}:{local.minute:02d}{'AM' if local.hour < 12 else 'PM'}"


def parsed_destination_region(parsed: dict[str, object]) -> str:
    """功能：执行“parsed destination region”对应的既有处理步骤，不改变调用约定。

关键参数：parsed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    region = str(parsed.get("destination_region") or "").strip()
    allowed = {"澳大利亚", "东南亚", "东亚", "俄罗斯", "非洲", "高加索", "欧洲", "香港", "英国", "中东", "中亚", "北美", "南美"}
    if region in allowed:
        return region
    code = str(parsed.get("destination_country_code") or "").upper()
    regions = {"VNM": "东南亚", "THA": "东南亚", "MYS": "东南亚", "COL": "南美", "MEX": "北美", "USA": "北美", "GBR": "英国", "HKG": "香港", "KAZ": "中亚"}
    return regions.get(code, "香港" if "香港" in str(parsed.get("destination_display_zh") or "") else "")


def normalize_supplier_quote(args: argparse.Namespace, parsed: dict[str, object], context: dict[str, object], config: dict[str, object]) -> tuple[dict[str, object], list[str]]:
    """功能：执行“normalize supplier quote”对应的既有处理步骤，不改变调用约定。

关键参数：args、parsed、context、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    fields, missing = normalize_quote(parsed=parsed, inquiry=dict(context.get("parsed") or {}), config=config, message_id=str(args.message_id), chat_id=str(args.chat_id), topic_id=str(args.topic_id), raw_text=str(args.raw_text), company=str(context.get("company") or ""))
    fields["询价ID"] = str(context.get("inquiry_id") or "")
    fields["报价ID"] = ""
    return fields, missing


def merge_quote_fields(previous: dict[str, object] | None, current: dict[str, object], preserve_previous_semantics: bool = True) -> dict[str, object]:
    """功能：执行“merge quote fields”对应的既有处理步骤，不改变调用约定。

关键参数：previous、current、preserve_previous_semantics；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not previous:
        return current
    old = dict(previous.get("fields", {})) if isinstance(previous.get("fields", {}), dict) else {}
    merged = dict(current)
    if old.get("报价ID"):
        merged["报价ID"] = old["报价ID"]
    if preserve_previous_semantics and old.get("报价类型") == "运输方式变更" and merged.get("报价类型") == "标准报价":
        for key in ("报价类型", "运输方式", "是否运输方式变更", "供应商建议运输方式"):
            merged[key] = old.get(key, merged.get(key, ""))
    if preserve_previous_semantics:
        for key in ("物流公司", "渠道名称", "报价单价", "报价单位", "整票价", "低消金额", "时效", "派送费", "报关费", "保险费", "其他费用", "货币", "目的地国家代码", "运输方式", "报价类型", "是否运输方式变更", "原运输方式", "供应商建议运输方式", "计价模式", "计费重量", "起重重量", "抛重系数", "每方折算KG"):
            if merged.get(key) in (None, "", 0) and old.get(key) not in (None, ""):
                merged[key] = old[key]
    parts: list[str] = []
    for raw in (field_text(previous, "原始回复内容"), str(current.get("原始回复内容") or "")):
        for part in raw.split("\n---补充---\n"):
            if part.strip() and part.strip() not in parts:
                parts.append(part.strip())
    merged["原始回复内容"] = "\n---补充---\n".join(parts)
    return merged


def detect_price_anomaly(supplier_table: object, quote_fields: dict[str, object]) -> dict[str, object]:
    """功能：执行“detect price anomaly”对应的既有处理步骤，不改变调用约定。

关键参数：supplier_table、quote_fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return _detect_price_anomaly(supplier_table.list_records(page_size=500), quote_fields)


def main_status_updates(main_fields: dict[str, object], records: list[dict[str, object]], suppliers: dict[str, object]) -> dict[str, str]:
    """功能：执行“main status updates”对应的既有处理步骤，不改变调用约定。

关键参数：main_fields、records、suppliers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return _main_updates(records, len(suppliers))


def accepted_anomaly_reason(old_reason: str, accepted_by: str) -> str:
    """功能：执行“accepted anomaly reason”对应的既有处理步骤，不改变调用约定。

关键参数：old_reason、accepted_by；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return f"原异常，已由{accepted_by or '员工'}确认接受：{old_reason}" if old_reason else f"原异常，已由{accepted_by or '员工'}确认接受"


def build_trace_inquiry_report(config: dict[str, object], inquiry_id: str) -> dict[str, object]:
    """功能：执行“build trace inquiry report”对应的既有处理步骤，不改变调用约定。

关键参数：config、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return trace_report(create_table_clients(config), inquiry_id)


# 5. 查询与直接业务命令：分别提供路由/上下文只读入口，以及显式建单、供应商
#    回复、内部回复入口。生产收件通常应使用下面的“统一入站主链路”。
def command_resolve_topic_route(args: argparse.Namespace) -> None:
    """功能：执行“command resolve topic route”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    inbound = InboundTopic(chat_id=args.chat_id, topic_id=args.topic_id)
    config = load_runtime_config()
    result = TopicRoutingService(runtime_ledger_from_config(config), config).resolve(inbound)
    print(json.dumps(result.to_dict(inbound), ensure_ascii=False))


def command_build_inquiry_context(args: argparse.Namespace) -> None:
    """功能：执行“command build inquiry context”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(build_context_view(create_table_clients(config), args.chat_id, args.topic_id, config), ensure_ascii=False))


def command_create_inquiry_topic(args: argparse.Namespace) -> None:
    """功能：执行“command create inquiry topic”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(create_inquiry(clients=create_table_clients(config), config=config, chat_id=args.chat_id, topic_id=args.topic_id, message_id=args.message_id, sender_id=args.sender_id, sender_name=args.sender_name, raw_text=args.raw_text, parsed_json=args.parsed_json), ensure_ascii=False))


# 6. 统一入站主链路：
#    完整性校验 → 已持久化话题绑定路由 → 供应商回复 / 内部后续 / 内部首帖建单。
#    这里不从发送者名称或正文猜测供应商身份。
def _last_nonempty_line(raw_text: str) -> str:
    """功能：执行“ last nonempty line”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return next((line.strip() for line in reversed(raw_text.splitlines()) if line.strip()), "")


def _verify_inbound_content_integrity(args: argparse.Namespace) -> dict[str, object] | None:
    """功能：执行“ verify inbound content integrity”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    expected_length = str(getattr(args, "raw_text_byte_length", "") or "")
    expected_sha256 = str(getattr(args, "raw_text_sha256", "") or "")
    expected_last_line = str(getattr(args, "raw_text_last_nonempty_line", "") or "")
    if not any((expected_length, expected_sha256, expected_last_line)):
        return None
    raw_text = str(args.raw_text)
    actual = {
        "byte_length": str(len(raw_text.encode("utf-8"))),
        "sha256": hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
        "last_nonempty_line": _last_nonempty_line(raw_text),
    }
    expected = {
        "byte_length": expected_length,
        "sha256": expected_sha256,
        "last_nonempty_line": expected_last_line,
    }
    if expected == actual:
        return None
    append_pending_event(
        str(args.chat_id), str(args.topic_id),
        event_key=f"inbound-integrity:{args.message_id}",
        operation="inbound_content_integrity_rejected",
        actor="runtime",
        raw_text=raw_text,
        analysis={"expected": expected, "actual": actual},
        result={"ok": False, "reason": "inbound_content_integrity_failed"},
        context={"message_id": str(args.message_id)},
    )
    return {"ok": False, "ignored": True, "reason": "inbound_content_integrity_failed"}


def _process_inbound_topic(args: argparse.Namespace, config: dict[str, object], clients: dict[str, object]) -> dict[str, object]:
    """功能：执行“ process inbound topic”对应的既有处理步骤，不改变调用约定。

关键参数：args、config、clients；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    integrity_failure = _verify_inbound_content_integrity(args)
    if integrity_failure:
        return integrity_failure
    inbound = InboundTopic(chat_id=args.chat_id, topic_id=args.topic_id)
    route = TopicRoutingService(clients["runtime_ledger"], config).resolve(inbound)
    if route.route == "supplier_reply":
        return record_supplier_reply(clients=clients, config=config, chat_id=args.chat_id, topic_id=args.topic_id, message_id=args.message_id, sender_id=args.sender_id, sender_name=args.sender_name, raw_text=args.raw_text, parsed_json=args.parsed_json)
    if route.route == "internal_followup":
        return record_internal_reply(clients=clients, config=config, chat_id=args.chat_id, topic_id=args.topic_id, message_id=args.message_id, sender_id=args.sender_id, sender_name=args.sender_name, raw_text=args.raw_text, parsed_json=args.parsed_json)
    if route.group_role == "internal":
        return create_inquiry(clients=clients, config=config, chat_id=args.chat_id, topic_id=args.topic_id, message_id=args.message_id, sender_id=args.sender_id, sender_name=args.sender_name, raw_text=args.raw_text, parsed_json=args.parsed_json)
    return {**route.to_dict(inbound), "ok": False, "ignored": True, "reason": "unconfigured_group" if not route.group_configured else "unbound_supplier_topic"}


def command_process_inbound_topic(args: argparse.Namespace) -> None:
    """功能：执行“command process inbound topic”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    clients = create_table_clients(config)
    print(json.dumps(_process_inbound_topic(args, config, clients), ensure_ascii=False))


# 7. 兼容收件入口：供仍会直接调用某一类回复处理器的调用方使用。统一收件入口
#    优先使用 ``process-inbound-topic``；下方的 bound 入口会额外写 Get 表情。
def command_record_supplier_topic_reply(args: argparse.Namespace) -> None:
    """功能：执行“command record supplier topic reply”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(record_supplier_reply(clients=create_table_clients(config), config=config, chat_id=args.chat_id, topic_id=args.topic_id or args.thread_id or args.root_message_id or args.root_id or args.parent_id, message_id=args.message_id, sender_id=args.sender_id, sender_name=args.sender_name, raw_text=args.raw_text, parsed_json=args.parsed_json), ensure_ascii=False))


def command_record_internal_topic_reply(args: argparse.Namespace) -> None:
    """功能：执行“command record internal topic reply”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(record_internal_reply(clients=create_table_clients(config), config=config, chat_id=args.chat_id, topic_id=args.topic_id, message_id=args.message_id, sender_id=args.sender_id, sender_name=args.sender_name, raw_text=args.raw_text, parsed_json=args.parsed_json), ensure_ascii=False))


def _add_get_reaction_after_success(clients: dict[str, object], message_id: str, result: dict[str, object]) -> None:
    """功能：执行“ add get reaction after success”对应的既有处理步骤，不改变调用约定。

关键参数：clients、message_id、result；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if result.get("ok") is not True or result.get("idempotent") or result.get("ignored"):
        return
    main_table = clients.get("main_table")
    feishu = getattr(main_table, "feishu", None)
    add_reaction = getattr(feishu, "add_message_reaction", None)
    if not callable(add_reaction):
        return
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        reaction = add_reaction(message_id, "Get")
        result["completion_reaction"] = {
            "ok": True,
            "emoji_type": "Get",
            "reaction_id": str(reaction.get("reaction_id") or "") if isinstance(reaction, dict) else "",
        }
    except Exception as exc:
        result["completion_reaction"] = {"ok": False, "emoji_type": "Get", "error": str(exc)[:300]}


def command_record_bound_topic_reply(args: argparse.Namespace) -> None:
    """功能：执行“command record bound topic reply”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    clients = create_table_clients(config)
    inbound = InboundTopic(chat_id=args.chat_id, topic_id=args.topic_id)
    route = TopicRoutingService(clients["runtime_ledger"], config).resolve(inbound)
    if route.route == "supplier_reply":
        result = record_supplier_reply(
            clients=clients, config=config, chat_id=args.chat_id, topic_id=args.topic_id,
            message_id=args.message_id, sender_id=args.sender_id,
            sender_name=args.sender_name, raw_text=args.raw_text,
            parsed_json=args.parsed_json,
        )
    elif route.route == "internal_followup":
        result = record_internal_reply(
            clients=clients, config=config, chat_id=args.chat_id, topic_id=args.topic_id,
            message_id=args.message_id, sender_id=args.sender_id,
            sender_name=args.sender_name, raw_text=args.raw_text,
            parsed_json=args.parsed_json,
        )
    elif route.group_role == "internal":
        result = create_inquiry(
            clients=clients, config=config, chat_id=args.chat_id, topic_id=args.topic_id,
            message_id=args.message_id, sender_id=args.sender_id,
            sender_name=args.sender_name, raw_text=args.raw_text,
            parsed_json=args.parsed_json,
        )
    else:
        result = route.to_dict(inbound)
    if isinstance(result, dict):
        _add_get_reaction_after_success(clients, args.message_id, result)
    print(json.dumps(result, ensure_ascii=False))


# 8. 运维、追踪与诊断命令：订单归档、追踪、状态刷新、配置/表格/token 检查。
def command_archive_orders(_: argparse.Namespace) -> None:
    """功能：执行“command archive orders”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(archive_orders(create_table_clients(config)), ensure_ascii=False))


def command_trace_inquiry(args: argparse.Namespace) -> None:
    """功能：执行“command trace inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    result = trace_report(create_table_clients(config), args.inquiry_id)
    output = trace_report_markdown(result) if args.format == "markdown" else json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    print(output)


def command_refresh_status(_: argparse.Namespace) -> None:
    """功能：执行“command refresh status”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(refresh_status(create_table_clients(config)), ensure_ascii=False))


def command_check_config(_: argparse.Namespace) -> None:
    """功能：执行“command check config”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    print(json.dumps({**check_config(load_runtime_config()), "readiness": config_readiness_report()}, ensure_ascii=False))


def command_check_bitable(_: argparse.Namespace) -> None:
    """功能：执行“command check bitable”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(check_bitable(create_table_clients(config)), ensure_ascii=False))


def command_ensure_bitable_fields(_: argparse.Namespace) -> None:
    """功能：执行“command ensure bitable fields”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(ensure_bitable_fields(create_table_clients(config)), ensure_ascii=False))


def command_check_feishu_token(_: argparse.Namespace) -> None:
    """功能：执行“command check feishu token”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    print(json.dumps({"ok": True, "has_token": bool(FeishuClient().ensure_token())}, ensure_ascii=False))


# 9. 私聊管理员命令：帮助、身份绑定、管理员缓存、受权重启和运行状态。
#    每个会修改外部状态的命令都在其函数内完成显式口令、私聊和授权检查。
def command_command_help(args: argparse.Namespace) -> None:
    """功能：执行“command command help”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    print(json.dumps(command_help(chat_id=args.chat_id, topic_id=args.topic_id, message_id=args.message_id, group_type=args.group_type), ensure_ascii=False))


def command_bind_private_chat(args: argparse.Namespace) -> None:
    """功能：执行“command bind private chat”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    print(json.dumps(bind_private_chat(chat_id=args.chat_id, message_id=args.message_id, sender_id=args.sender_id, open_id=args.open_id, sender_name=args.sender_name, raw_text=args.raw_text), ensure_ascii=False))


def command_refresh_admin_cache(args: argparse.Namespace) -> None:
    """功能：执行“command refresh admin cache”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if args.raw_text.strip() not in {"!更新管理员", "！更新管理员"}:
        print(json.dumps({"ok": True, "ignored": True, "reason": "not_explicit_refresh_admin_command"}, ensure_ascii=False)); return
    if args.group_type != "私聊":
        print(json.dumps({"ok": False, "rejected": True, "reason": "private_only"}, ensure_ascii=False)); return
    config = load_runtime_config()
    result = refresh_admin_cache(config)
    sent = FeishuClient().reply_text(args.message_id, f"管理员缓存已更新，共 {result['admin_count']} 位启用管理员。")
    print(json.dumps({"ok": True, "action": "refresh_admin_cache", **result, "reply_message_id": sent.get("message_id", "")}, ensure_ascii=False))


def command_restart_openclaw(args: argparse.Namespace) -> None:
    """功能：执行“command restart openclaw”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if args.raw_text.strip() not in {"!重启", "！重启"}:
        print(json.dumps({"ok": True, "ignored": True, "reason": "not_explicit_restart_command"}, ensure_ascii=False)); return
    if args.group_type != "私聊":
        print(json.dumps({"ok": False, "rejected": True, "reason": "private_only"}, ensure_ascii=False)); return
    if not cached_authorized(args.sender_id):
        print(json.dumps({"ok": False, "rejected": True, "reason": "unauthorized"}, ensure_ascii=False)); return
    config = load_runtime_config()
    reply = FeishuClient().reply_text(args.message_id, "重启请求已受理，正在清理会话并重启 OpenClaw gateway。")
    sessions = archive_and_reset_sessions()
    restart = restart_gateway(config)
    print(json.dumps({"ok": bool(restart.get("ok")), "session_reset": sessions, "restart": restart, "reply_message_id": reply.get("message_id", "")}, ensure_ascii=False))


def command_runtime_status(args: argparse.Namespace) -> None:
    """功能：执行“command runtime status”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if args.raw_text.strip() not in {"!状态", "！状态"}:
        print(json.dumps({"ok": True, "ignored": True, "reason": "not_explicit_status_command"}, ensure_ascii=False)); return
    if args.group_type != "私聊":
        print(json.dumps({"ok": False, "rejected": True, "reason": "private_only"}, ensure_ascii=False)); return
    if not cached_authorized(args.sender_id):
        print(json.dumps({"ok": False, "rejected": True, "reason": "unauthorized"}, ensure_ascii=False)); return
    status = build_runtime_status()
    sent = FeishuClient().reply_text(args.message_id, format_runtime_status(status))
    print(json.dumps({"action": "runtime_status", **status, "reply_message_id": sent.get("message_id", "")}, ensure_ascii=False))


# 10. 定时维护命令：处理报价截止、可恢复任务、企业微信表单、历史数据迁移、
#     缓存同步、运行健康检查与汇率快照刷新。
def command_process_deadlines(_: argparse.Namespace) -> None:
    """功能：执行“command process deadlines”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(process_deadlines(create_table_clients(config), config), ensure_ascii=False))


def command_process_recovery(_: argparse.Namespace) -> None:
    """功能：执行“command process recovery”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(process_recovery(create_table_clients(config), config), ensure_ascii=False))


def command_archive_human_required(args: argparse.Namespace) -> None:
    """只归档明确指定的历史人工提醒，拒绝缺少确认词的调用。"""
    if args.confirm != "ARCHIVE_HUMAN_REQUIRED":
        print(json.dumps({"ok": False, "rejected": True, "reason": "confirmation_required"}, ensure_ascii=False)); return
    result = archive_human_required_outbox_tasks(task_keys=list(args.task_key), reason=args.reason)
    print(json.dumps({"action": "archive_human_required", **result}, ensure_ascii=False))


def command_process_wecom_check(_: argparse.Namespace) -> None:
    """功能：执行“command process wecom check”对应的既有处理步骤，不改变调用约定。

关键参数：_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    features = config.get("features", {}) if isinstance(config.get("features"), dict) else {}
    if not features.get("wecom_inquiry_form"):
        print(json.dumps({"ok": True, "ignored": True, "reason": "wecom_feature_disabled"}, ensure_ascii=False)); return
    clients = create_table_clients(config)
    def parse_quote(supplier: str, raw_text: str, inquiry: dict[str, object]) -> dict[str, object]:
        """功能：执行“parse quote”对应的既有处理步骤，不改变调用约定。

关键参数：supplier、raw_text、inquiry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        parsed, _analysis = parse_supplier_branch_history(supplier, [], raw_text, inquiry, carrier_aliases=config.get("carrier_aliases", {}))
        return parsed
    print(json.dumps(process_wecom_forms(clients=clients, config=config, gateway=WecomFormGateway(clients["main_table"].feishu), parse_quote=parse_quote), ensure_ascii=False))


def command_migrate_optional_transit_time(args: argparse.Namespace) -> None:
    """功能：执行“command migrate optional transit time”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(migrate_optional_transit_time(create_table_clients(config), args.inquiry_id), ensure_ascii=False))


def command_preview_add_group(args: argparse.Namespace) -> None:
    """功能：执行“command preview add group”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(preview_add_group(args, create_table_clients(config), config), ensure_ascii=False))


def command_confirm_add_group(args: argparse.Namespace) -> None:
    """功能：执行“command confirm add group”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    print(json.dumps(confirm_add_group(args, create_table_clients(config), config), ensure_ascii=False))

def command_preview_sku_catalog_sync(args: argparse.Namespace) -> None:
    """功能：执行“command preview sku catalog sync”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config(); print(json.dumps(preview_sku_catalog_sync(args, create_table_clients(config), config), ensure_ascii=False))

def command_confirm_sku_catalog_sync(args: argparse.Namespace) -> None:
    """功能：执行“command confirm sku catalog sync”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config(); print(json.dumps(confirm_sku_catalog_sync(args, create_table_clients(config), config), ensure_ascii=False))


def command_migrate_runtime_data(args: argparse.Namespace) -> None:
    """功能：执行“command migrate runtime data”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    del args
    print(json.dumps(migrate_legacy_runtime_data(WORKSPACE_ROOT / "data"), ensure_ascii=False))


def command_runtime_health(args: argparse.Namespace) -> None:
    """功能：执行“command runtime health”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    del args
    config = load_runtime_config_for_health()
    checked_result = check_config(config)
    checked = checked_result.get("config", {}) if isinstance(checked_result, dict) else {}
    database = runtime_database_summary()
    print(json.dumps({
        "workspace": str(WORKSPACE_ROOT),
        "runtime_ledger": database,
        "database": database,
        "business_facts": checked.get("business_facts", config.get("persistence", {}).get("business_facts", {})),
        "business_projection_index": database.get("bitable_index_refreshed_at", {}),
        "dynamic_config": checked.get("group_config_status", config.get("group_config_status", {"source": "unknown"})),
        "config_version": checked.get("version", config.get("version", "")),
    }, ensure_ascii=False))


def command_sync_bitable_index(args: argparse.Namespace) -> None:
    """功能：执行“command sync bitable index”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    del args
    clients = create_table_clients(load_runtime_config())
    print(json.dumps({"ok": True, "main_table": clients["main_table"].refresh(), "supplier_table": clients["supplier_table"].refresh()}, ensure_ascii=False))


def command_refresh_exchange_rates(args: argparse.Namespace) -> None:
    """功能：执行“command refresh exchange rates”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    del args
    config = load_runtime_config()
    provider = str((config.get("exchange_rates") or {}).get("provider") or "tavily").lower()
    if provider != "tavily":
        print(json.dumps({"ok": False, "reason": "unsupported_exchange_rate_provider", "provider": provider}, ensure_ascii=False)); return
    result = refresh_tavily_snapshot()
    if result.get("reason") == "tavily_api_key_missing":
        result = {**result, "ok": True, "skipped": True}
    print(json.dumps(result, ensure_ascii=False))


# 11. CLI 参数注册：把子命令、必填输入和处理函数绑定在一起。这里仅定义接口，
#     不执行任何业务；实际执行发生在文件末尾的 main()。
def build_parser() -> argparse.ArgumentParser:
    """功能：执行“build parser”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    parser = argparse.ArgumentParser(description="Parallel clean-room V0.7.1 Runtime")
    sub = parser.add_subparsers(dest="command", required=True)
    route = sub.add_parser("resolve-topic-route")
    route.add_argument("--chat-id", required=True)
    route.add_argument("--topic-id", required=True)
    route.set_defaults(func=command_resolve_topic_route)
    context = sub.add_parser("build-inquiry-context")
    context.add_argument("--chat-id", required=True)
    context.add_argument("--topic-id", required=True)
    context.set_defaults(func=command_build_inquiry_context)
    create = sub.add_parser("create-inquiry-topic")
    create.add_argument("--chat-id", required=True)
    create.add_argument("--topic-id", required=True)
    create.add_argument("--message-id", required=True)
    create.add_argument("--sender-id", required=True)
    create.add_argument("--sender-name", default="")
    create.add_argument("--raw-text", required=True)
    create.add_argument("--parsed-json", default="")
    create.set_defaults(func=command_create_inquiry_topic)
    process_inbound = sub.add_parser("process-inbound-topic")
    process_inbound.add_argument("--chat-id", required=True)
    process_inbound.add_argument("--topic-id", required=True)
    process_inbound.add_argument("--message-id", required=True)
    process_inbound.add_argument("--sender-id", default="")
    process_inbound.add_argument("--sender-name", default="")
    process_inbound.add_argument("--raw-text", required=True)
    process_inbound.add_argument("--raw-text-byte-length", default="")
    process_inbound.add_argument("--raw-text-sha256", default="")
    process_inbound.add_argument("--raw-text-last-nonempty-line", default="")
    process_inbound.add_argument("--parsed-json", default="")
    process_inbound.set_defaults(func=command_process_inbound_topic)
    supplier = sub.add_parser("record-supplier-topic-reply")
    supplier.add_argument("--chat-id", required=True)
    supplier.add_argument("--topic-id", default="")
    supplier.add_argument("--thread-id", default="")
    supplier.add_argument("--root-message-id", default="")
    supplier.add_argument("--root-id", default="")
    supplier.add_argument("--parent-id", default="")
    supplier.add_argument("--parent-message-id", default="")
    supplier.add_argument("--message-id", required=True)
    supplier.add_argument("--sender-id", default="")
    supplier.add_argument("--sender-name", default="")
    supplier.add_argument("--raw-text", required=True)
    supplier.add_argument("--parsed-json", default="")
    supplier.set_defaults(func=command_record_supplier_topic_reply)
    internal = sub.add_parser("record-internal-topic-reply")
    internal.add_argument("--chat-id", required=True)
    internal.add_argument("--topic-id", required=True)
    internal.add_argument("--message-id", required=True)
    internal.add_argument("--sender-id", default="")
    internal.add_argument("--sender-name", default="")
    internal.add_argument("--raw-text", required=True)
    internal.add_argument("--parsed-json", default="")
    internal.set_defaults(func=command_record_internal_topic_reply)
    bound = sub.add_parser("record-bound-topic-reply")
    bound.add_argument("--chat-id", required=True)
    bound.add_argument("--topic-id", required=True)
    bound.add_argument("--message-id", required=True)
    bound.add_argument("--sender-id", default="")
    bound.add_argument("--sender-name", default="")
    bound.add_argument("--raw-text", required=True)
    bound.add_argument("--parsed-json", default="")
    bound.set_defaults(func=command_record_bound_topic_reply)
    archive = sub.add_parser("archive-orders")
    archive.set_defaults(func=command_archive_orders)
    trace = sub.add_parser("trace-inquiry")
    trace.add_argument("--inquiry-id", required=True)
    trace.add_argument("--format", choices=["markdown", "json"], default="markdown")
    trace.add_argument("--output", default="")
    trace.set_defaults(func=command_trace_inquiry)
    refresh = sub.add_parser("refresh-status")
    refresh.set_defaults(func=command_refresh_status)
    check = sub.add_parser("check-config")
    check.set_defaults(func=command_check_config)
    check_bitable_parser = sub.add_parser("check-bitable")
    check_bitable_parser.set_defaults(func=command_check_bitable)
    ensure = sub.add_parser("ensure-bitable-fields")
    ensure.set_defaults(func=command_ensure_bitable_fields)
    check_token = sub.add_parser("check-feishu-token")
    check_token.set_defaults(func=command_check_feishu_token)
    help_parser = sub.add_parser("command-help")
    help_parser.add_argument("--chat-id", required=True)
    help_parser.add_argument("--topic-id", default="")
    help_parser.add_argument("--message-id", required=True)
    help_parser.add_argument("--sender-id", default="")
    help_parser.add_argument("--sender-name", default="")
    help_parser.add_argument("--raw-text", required=True)
    help_parser.add_argument("--group-type", default="内部群")
    help_parser.set_defaults(func=command_command_help)
    bind = sub.add_parser("bind-private-chat")
    bind.add_argument("--chat-id", required=True)
    bind.add_argument("--message-id", default="")
    bind.add_argument("--sender-id", default="")
    bind.add_argument("--open-id", default="")
    bind.add_argument("--sender-name", default="")
    bind.add_argument("--raw-text", default="")
    bind.set_defaults(func=command_bind_private_chat)
    refresh_admin = sub.add_parser("refresh-admin-cache")
    refresh_admin.add_argument("--chat-id", required=True)
    refresh_admin.add_argument("--message-id", required=True)
    refresh_admin.add_argument("--sender-id", default="")
    refresh_admin.add_argument("--sender-name", default="")
    refresh_admin.add_argument("--raw-text", required=True)
    refresh_admin.add_argument("--group-type", default="私聊")
    refresh_admin.set_defaults(group_type="私聊", func=command_refresh_admin_cache)
    restart = sub.add_parser("restart-openclaw")
    restart.add_argument("--chat-id", required=True)
    restart.add_argument("--message-id", required=True)
    restart.add_argument("--sender-id", default="")
    restart.add_argument("--sender-name", default="")
    restart.add_argument("--raw-text", required=True)
    restart.add_argument("--group-type", default="私聊")
    restart.set_defaults(group_type="私聊", func=command_restart_openclaw)
    status = sub.add_parser("runtime-status")
    status.add_argument("--chat-id", required=True)
    status.add_argument("--message-id", required=True)
    status.add_argument("--sender-id", default="")
    status.add_argument("--sender-name", default="")
    status.add_argument("--raw-text", required=True)
    status.add_argument("--group-type", default="私聊")
    status.set_defaults(group_type="私聊", func=command_runtime_status)
    preview_add_group_parser = sub.add_parser("preview-add-group")
    preview_add_group_parser.add_argument("--chat-id", required=True)
    preview_add_group_parser.add_argument("--message-id", required=True)
    preview_add_group_parser.add_argument("--sender-id", default="")
    preview_add_group_parser.add_argument("--sender-name", default="")
    preview_add_group_parser.add_argument("--raw-text", required=True)
    preview_add_group_parser.add_argument("--group-type", default="私聊")
    preview_add_group_parser.set_defaults(group_type="私聊", func=command_preview_add_group)
    confirm_add_group_parser = sub.add_parser("confirm-add-group")
    confirm_add_group_parser.add_argument("--chat-id", required=True)
    confirm_add_group_parser.add_argument("--message-id", required=True)
    confirm_add_group_parser.add_argument("--sender-id", default="")
    confirm_add_group_parser.add_argument("--sender-name", default="")
    confirm_add_group_parser.add_argument("--raw-text", required=True)
    confirm_add_group_parser.add_argument("--group-type", default="私聊")
    confirm_add_group_parser.set_defaults(group_type="私聊", func=command_confirm_add_group)
    for name, func in (("preview-sku-catalog-sync", command_preview_sku_catalog_sync), ("confirm-sku-catalog-sync", command_confirm_sku_catalog_sync)):
        item = sub.add_parser(name)
        item.add_argument("--chat-id", required=True); item.add_argument("--message-id", required=True)
        item.add_argument("--sender-id", default=""); item.add_argument("--sender-name", default="")
        item.add_argument("--raw-text", required=True); item.add_argument("--group-type", default="私聊")
        item.set_defaults(group_type="私聊", func=func)
    deadlines = sub.add_parser("process-deadlines")
    deadlines.set_defaults(func=command_process_deadlines)
    recovery = sub.add_parser("process-recovery")
    recovery.set_defaults(func=command_process_recovery)
    archive_human_required = sub.add_parser("archive-human-required")
    archive_human_required.add_argument("--task-key", action="append", required=True)
    archive_human_required.add_argument("--reason", required=True)
    archive_human_required.add_argument("--confirm", required=True)
    archive_human_required.set_defaults(func=command_archive_human_required)
    wecom_check = sub.add_parser("process-wecom-check")
    wecom_check.set_defaults(func=command_process_wecom_check)
    migrate = sub.add_parser("migrate-optional-transit-time")
    migrate.add_argument("--inquiry-id", default="")
    migrate.set_defaults(func=command_migrate_optional_transit_time)
    migrate_data = sub.add_parser("migrate-runtime-data")
    migrate_data.set_defaults(func=command_migrate_runtime_data)
    sync_index = sub.add_parser("sync-bitable-index")
    sync_index.set_defaults(func=command_sync_bitable_index)
    health = sub.add_parser("runtime-health")
    health.set_defaults(func=command_runtime_health)
    refresh_rates = sub.add_parser("refresh-exchange-rates")
    refresh_rates.set_defaults(func=command_refresh_exchange_rates)
    return parser


# 12. 程序入口：解析一次命令行参数，然后调用 build_parser 注册的处理函数。
def main() -> None:
    """功能：执行“main”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
