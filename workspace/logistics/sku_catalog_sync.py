"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from bitable_client import BitableClient, BitableTable
from feishu_client import FeishuClient
from .admin_cache import cached_authorized
from .context import field_json, field_text
from .product_catalog import CatalogError, DEFAULT_CATALOG, DEFAULT_CSV, build_catalog, load_catalog

# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")
# 配置常量 FIELDS：值来自既有运行配置、官方接口约定或当前模块默认值。
FIELDS = ("SKU", "产品名", "产品型号", "69码/国标码", "外包装尺寸 (长x宽x高）", "重量")
# 配置常量 TTL：值来自既有运行配置、官方接口约定或当前模块默认值。
TTL = timedelta(hours=2)


def _now() -> datetime:
    """功能：执行“ now”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(TZ)
def _hash(rows: list[dict[str, str]]) -> str:
    """功能：执行“ hash”对应的既有处理步骤，不改变调用约定。

关键参数：rows；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _client(config: dict[str, Any]) -> BitableClient:
    """功能：执行“ client”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    b = config.get("bitable", {}) if isinstance(config.get("bitable"), dict) else {}
    t = b.get("sku_catalog_table", {}) if isinstance(b.get("sku_catalog_table"), dict) else {}
    token, table_id = str(t.get("app_token") or b.get("app_token") or ""), str(t.get("table_id") or "")
    if not token or not table_id: raise ValueError("sku_catalog_table_not_configured")
    return BitableClient(FeishuClient(), BitableTable(token, table_id))


def _rows(config: dict[str, Any]) -> list[dict[str, str]]:
    """功能：执行“ rows”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    records = _client(config).list_records(page_size=500)
    rows = [{key: field_text(record, key).strip() for key in FIELDS} for record in records]
    rows = [row for row in rows if any(row.values())]
    if not rows: raise CatalogError("SKU 产品表没有可用记录")
    return sorted(rows, key=lambda row: row["SKU"])


def _validate(rows: list[dict[str, str]]) -> None:
    """功能：执行“ validate”对应的既有处理步骤，不改变调用约定。

关键参数：rows；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with tempfile.TemporaryDirectory() as directory:
        source, output = Path(directory) / "products.csv", Path(directory) / "catalog.json"
        stream = io.StringIO(); writer = csv.DictWriter(stream, fieldnames=FIELDS); writer.writeheader(); writer.writerows(rows)
        source.write_text(stream.getvalue(), encoding="utf-8")
        build_catalog(source, output); load_catalog(output)


def _plan(ledger: BitableClient, args: Any) -> dict[str, Any] | None:
    """功能：执行“ plan”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    candidates = [field_json(row, "脚本输出摘要") for row in ledger.list_records(page_size=500)
                  if field_text(row, "处理阶段") == "SKU目录同步预览" and field_text(row, "internal_topic_chat_id") == args.chat_id]
    return candidates[-1] if candidates else None


def _record(ledger: BitableClient, args: Any, stage: str, status: str, payload: dict[str, Any]) -> None:
    """功能：执行“ record”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、args、stage、status、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    ledger.create_record({"技术记录ID": f"tech-sku-sync-{int(_now().timestamp()*1000)}", "处理阶段": stage, "脚本执行状态": status, "脚本输出摘要": payload, "消息ID": args.message_id, "群ID": args.chat_id, "群类型": "私聊", "发送人ID": args.sender_id, "internal_topic_chat_id": args.chat_id, "创建时间": _now().isoformat(), "更新时间": _now().isoformat()})


def preview(args: Any, clients: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“preview”对应的既有处理步骤，不改变调用约定。

关键参数：args、clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if args.raw_text.strip() not in {"!更新SKU", "！更新SKU"}: return {"ok": True, "ignored": True}
    if args.group_type != "私聊" or not cached_authorized(args.sender_id): return {"ok": False, "reason": "unauthorized"}
    ledger, feishu = clients["runtime_ledger"], clients["main_table"].feishu
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        rows = _rows(config); _validate(rows); digest = _hash(rows)
    except Exception as exc:
        text = f"SKU 同步预览失败：{str(exc)[:300]}"; feishu.reply_text(args.message_id, text); return {"ok": False, "reason": str(exc)}
    plan = {"sender_id": args.sender_id, "chat_id": args.chat_id, "hash": digest, "count": len(rows), "expires_at": (_now()+TTL).isoformat()}
    _record(ledger, args, "SKU目录同步预览", "success", plan)
    feishu.reply_text(args.message_id, f"SKU 同步预览：共 {len(rows)} 条，内容校验通过。\n确认令牌：{digest[:12]}\n请回复：确认更新SKU {digest[:12]}")
    return {"ok": True, "plan": plan}


def confirm(args: Any, clients: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“confirm”对应的既有处理步骤，不改变调用约定。

关键参数：args、clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    match = re.fullmatch(r"确认更新SKU\s+([0-9a-f]{12})", args.raw_text.strip())
    if not match: return {"ok": True, "ignored": True}
    if args.group_type != "私聊" or not cached_authorized(args.sender_id): return {"ok": False, "reason": "unauthorized"}
    ledger, feishu = clients["runtime_ledger"], clients["main_table"].feishu; plan = _plan(ledger, args)
    if not plan or plan.get("sender_id") != args.sender_id or str(plan.get("hash", ""))[:12] != match.group(1): return {"ok": False, "reason": "plan_not_found"}
    if _now() > datetime.fromisoformat(str(plan["expires_at"])).astimezone(TZ): return {"ok": False, "reason": "expired"}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        rows = _rows(config); _validate(rows)
        if _hash(rows) != plan["hash"]: raise CatalogError("产品表已变更，请重新发送 !更新SKU")
        stream = io.StringIO(); writer = csv.DictWriter(stream, fieldnames=FIELDS); writer.writeheader(); writer.writerows(rows)
        with tempfile.TemporaryDirectory(dir=DEFAULT_CSV.parent) as directory:
            source, catalog = Path(directory) / "products.csv", Path(directory) / "catalog.json"
            source.write_text(stream.getvalue(), encoding="utf-8"); build_catalog(source, catalog); load_catalog(catalog)
            os.replace(source, DEFAULT_CSV); os.replace(catalog, DEFAULT_CATALOG); loaded = load_catalog()
        result = {"count": len(loaded), "hash": plan["hash"]}
    except Exception as exc:
        _record(ledger, args, "SKU目录同步确认", "failed", {"error": str(exc)[:500]}); feishu.reply_text(args.message_id, f"SKU 同步失败：{str(exc)[:300]}"); return {"ok": False, "reason": str(exc)}
    _record(ledger, args, "SKU目录同步确认", "success", result); feishu.reply_text(args.message_id, f"SKU 目录已发布：{result['count']} 条，版本 {result['hash'][:12]}。"); return {"ok": True, **result}
