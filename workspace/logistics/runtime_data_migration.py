"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .shadow_sqlite import _schema, record_event, record_token_usage, runtime_database_summary, shadow_sqlite_path


def _json_file(path: Path, fallback: Any) -> Any:
    """功能：执行“ json file”对应的既有处理步骤，不改变调用约定。

关键参数：path、fallback；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def migrate_legacy_runtime_data(data_directory: Path) -> dict[str, Any]:
    """功能：执行“migrate legacy runtime data”对应的既有处理步骤，不改变调用约定。

关键参数：data_directory；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    result: dict[str, Any] = {"active_inquiries": 0, "token_usage": 0, "audit_events": 0, "invalid_audit_files": 0}
    active = _json_file(data_directory / "active_inquiries.json", {"orders": {}})
    orders = active.get("orders", {}) if isinstance(active, dict) else {}
    if isinstance(orders, dict):
        with sqlite3.connect(shadow_sqlite_path(), timeout=5) as connection:
            connection.execute("PRAGMA busy_timeout = 5000")
            _schema(connection)
            for inquiry_id, state in orders.items():
                if not isinstance(state, dict):
                    continue
                cursor = connection.execute(
                    "INSERT OR REPLACE INTO active_inquiries (inquiry_id, state_json, updated_at) VALUES (?, ?, ?)",
                    (str(inquiry_id), json.dumps(state, ensure_ascii=False, separators=(",", ":")), str(state.get("updated_at") or "")),
                )
                result["active_inquiries"] += cursor.rowcount
    ledger = _json_file(data_directory / "token_usage.json", {"records": []})
    records = ledger.get("records", []) if isinstance(ledger, dict) else []
    if isinstance(records, list):
        for record in records:
            if isinstance(record, dict) and record_token_usage(record):
                result["token_usage"] += 1
    logs = data_directory / "logs"
    for path in sorted(logs.glob("*.json")) if logs.exists() else []:
        document = _json_file(path, None)
        inquiry_id = document.get("inquiry_id") if isinstance(document, dict) else ""
        events = document.get("events") if isinstance(document, dict) else None
        if not inquiry_id or not isinstance(events, list):
            result["invalid_audit_files"] += 1
            continue
        for event in events:
            if not isinstance(event, dict) or not event.get("event_key"):
                continue
            if record_event(str(inquiry_id), event_key=str(event["event_key"]), timestamp=str(event.get("timestamp") or ""), operation=str(event.get("operation") or ""), actor=str(event.get("actor") or ""), raw_text=str(event.get("raw_text") or ""), analysis=event.get("analysis"), result=event.get("result"), context=event.get("context") if isinstance(event.get("context"), dict) else {}):
                result["audit_events"] += 1
    result["database"] = runtime_database_summary()
    return result
