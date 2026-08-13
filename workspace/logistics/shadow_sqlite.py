"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
# 配置常量 DATA_PATH_ENV：值来自既有运行配置、官方接口约定或当前模块默认值。
DATA_PATH_ENV = "LOGISTICS_SHADOW_SQLITE_PATH"
# 配置常量 BUSY_TIMEOUT_ENV：值来自既有运行配置、官方接口约定或当前模块默认值。
BUSY_TIMEOUT_ENV = "LOGISTICS_SQLITE_BUSY_TIMEOUT_MS"
# 配置常量 WRITE_RETRIES_ENV：值来自既有运行配置、官方接口约定或当前模块默认值。
WRITE_RETRIES_ENV = "LOGISTICS_SQLITE_WRITE_RETRIES"
# 配置常量 UTC8：值来自既有运行配置、官方接口约定或当前模块默认值。
UTC8 = ZoneInfo("Asia/Shanghai")


def sqlite_busy_timeout_ms() -> int:
    """功能：执行“sqlite busy timeout ms”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return max(200, int(os.environ.get(BUSY_TIMEOUT_ENV, "5000")))
    except ValueError:
        return 5000


def sqlite_write_retries() -> int:
    """功能：执行“sqlite write retries”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        return max(0, int(os.environ.get(WRITE_RETRIES_ENV, "2")))
    except ValueError:
        return 2


def shadow_sqlite_path() -> Path:
    """功能：执行“shadow sqlite path”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    configured = os.environ.get(DATA_PATH_ENV, "").strip()
    return Path(configured).expanduser() if configured else WORKSPACE_ROOT / "data" / "runtime_shadow.sqlite3"


def _json(value: Any) -> str:
    """功能：执行“ json”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))


def _stored_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ stored fields”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {
        str(key): _json(value) if isinstance(value, (dict, list, tuple)) else value
        for key, value in fields.items()
    }


def _time(value: str = "") -> str:
    """功能：执行“ time”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return value or datetime.now(UTC8).isoformat()


def _connection(path: Path) -> sqlite3.Connection:
    """功能：执行“ connection”对应的既有处理步骤，不改变调用约定。

关键参数：path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    connection = sqlite3.connect(path, timeout=sqlite_busy_timeout_ms() / 1000)
    connection.execute(f"PRAGMA busy_timeout = {sqlite_busy_timeout_ms()}")
    connection.execute("PRAGMA journal_mode = WAL")
    _schema(connection)
    return connection


def _retrying_connection(path: Path) -> sqlite3.Connection:
    """功能：执行“ retrying connection”对应的既有处理步骤，不改变调用约定。

关键参数：path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    last_error: sqlite3.Error | None = None
    for attempt in range(sqlite_write_retries() + 1):
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            return _connection(path)
        except sqlite3.OperationalError as exc:
            last_error = exc
            if "locked" not in str(exc).lower() or attempt >= sqlite_write_retries():
                raise
            time.sleep(0.05 * (attempt + 1))
    raise last_error or sqlite3.OperationalError("sqlite connection unavailable")


def _schema(connection: sqlite3.Connection) -> None:
    """功能：执行“ schema”对应的既有处理步骤，不改变调用约定。

关键参数：connection；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_events (
            event_key TEXT PRIMARY KEY,
            inquiry_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            operation TEXT NOT NULL,
            actor TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            analysis_json TEXT NOT NULL,
            result_json TEXT NOT NULL,
            context_json TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_events_inquiry_time "
        "ON audit_events(inquiry_id, timestamp)"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS branch_messages (
            inquiry_id TEXT NOT NULL,
            supplier TEXT NOT NULL,
            message_id TEXT NOT NULL,
            name TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            content TEXT NOT NULL,
            kind TEXT NOT NULL,
            PRIMARY KEY (inquiry_id, supplier, message_id)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_branch_messages_read "
        "ON branch_messages(inquiry_id, supplier, occurred_at, message_id)"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS branch_analyses (
            inquiry_id TEXT NOT NULL,
            supplier TEXT NOT NULL,
            message_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            analysis_json TEXT NOT NULL,
            PRIMARY KEY (inquiry_id, supplier, message_id)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS technical_records (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            legacy_record_id TEXT UNIQUE,
            fields_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_technical_records_created "
        "ON technical_records(created_at, sequence)"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS active_inquiries (
            inquiry_id TEXT PRIMARY KEY,
            state_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_active_inquiries_updated "
        "ON active_inquiries(updated_at)"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS llm_token_usage (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            time_utc8 TEXT NOT NULL,
            input_prompt TEXT NOT NULL,
            output TEXT NOT NULL,
            input_tokens INTEGER,
            output_tokens INTEGER,
            total_tokens INTEGER
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_llm_token_usage_time "
        "ON llm_token_usage(time_utc8, sequence)"
    )
    connection.execute("CREATE TABLE IF NOT EXISTS bitable_index_records (table_name TEXT NOT NULL, record_id TEXT NOT NULL, fields_json TEXT NOT NULL, PRIMARY KEY (table_name, record_id))")
    connection.execute("CREATE TABLE IF NOT EXISTS bitable_index_state (table_name TEXT PRIMARY KEY, refreshed_at TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS bitable_field_index (table_name TEXT NOT NULL, field_name TEXT NOT NULL, field_value TEXT NOT NULL, record_id TEXT NOT NULL, PRIMARY KEY (table_name, field_name, field_value, record_id))")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_bitable_field_lookup ON bitable_field_index(table_name, field_name, field_value, record_id)")
    connection.execute("CREATE TABLE IF NOT EXISTS runtime_ledger_field_index (record_sequence INTEGER NOT NULL, field_name TEXT NOT NULL, field_value TEXT NOT NULL, PRIMARY KEY (record_sequence, field_name, field_value))")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_runtime_ledger_field_lookup ON runtime_ledger_field_index(field_name, field_value, record_sequence)")
    connection.execute("CREATE TABLE IF NOT EXISTS runtime_ledger_binding_index (record_sequence INTEGER NOT NULL, chat_id TEXT NOT NULL, topic_id TEXT NOT NULL, branch_role TEXT NOT NULL, supplier TEXT NOT NULL DEFAULT '', PRIMARY KEY (record_sequence, chat_id, topic_id, branch_role, supplier))")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_runtime_ledger_binding_lookup ON runtime_ledger_binding_index(chat_id, topic_id, record_sequence)")
    connection.execute("CREATE TABLE IF NOT EXISTS runtime_ledger_index_state (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS runtime_ledger_health_events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, operation TEXT NOT NULL, category TEXT NOT NULL, detail TEXT NOT NULL)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_runtime_ledger_health_recent ON runtime_ledger_health_events(sequence DESC)")
    connection.execute("CREATE TABLE IF NOT EXISTS outbox_tasks (task_key TEXT PRIMARY KEY, inquiry_id TEXT NOT NULL, source_message_id TEXT NOT NULL, target_chat_id TEXT NOT NULL, root_message_id TEXT NOT NULL, purpose TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, message_id TEXT NOT NULL DEFAULT '', last_error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_outbox_status_updated ON outbox_tasks(status, updated_at)")
    connection.execute("CREATE TABLE IF NOT EXISTS inquiry_fanout_plans (source_key TEXT PRIMARY KEY, inquiry_id TEXT NOT NULL, internal_chat_id TEXT NOT NULL, internal_topic_id TEXT NOT NULL, main_fields_json TEXT NOT NULL, binding_record_id TEXT NOT NULL DEFAULT '', confirmation_sent INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS inquiry_fanout_tasks (source_key TEXT NOT NULL, supplier TEXT NOT NULL, chat_id TEXT NOT NULL, chat_mode TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, result_json TEXT NOT NULL DEFAULT '{}', last_error TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL, PRIMARY KEY (source_key, supplier))")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_inquiry_fanout_pending ON inquiry_fanout_tasks(status, updated_at)")
    connection.execute("CREATE TABLE IF NOT EXISTS runtime_leases (scope TEXT PRIMARY KEY, owner TEXT NOT NULL, expires_at TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0)")
    connection.execute("CREATE TABLE IF NOT EXISTS inquiry_id_counters (day TEXT PRIMARY KEY, sequence INTEGER NOT NULL)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS exchange_rate_snapshots ("
        "snapshot_id TEXT NOT NULL, currency TEXT NOT NULL, rate_to_cny REAL NOT NULL, "
        "source TEXT NOT NULL, source_url TEXT NOT NULL, fetched_at TEXT NOT NULL, "
        "evidence_json TEXT NOT NULL, PRIMARY KEY (snapshot_id, currency))"
    )
    connection.execute("CREATE INDEX IF NOT EXISTS idx_exchange_rate_snapshots_latest ON exchange_rate_snapshots(fetched_at DESC, snapshot_id)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS price_anomaly_baselines ("
        "supplier TEXT NOT NULL, destination_country_code TEXT NOT NULL, shipping_method TEXT NOT NULL, "
        "standard_price REAL NOT NULL, inquiry_id TEXT NOT NULL, quote_id TEXT NOT NULL, updated_at TEXT NOT NULL, "
        "PRIMARY KEY (supplier, destination_country_code, shipping_method))"
    )
    connection.execute("CREATE INDEX IF NOT EXISTS idx_price_anomaly_baselines_updated ON price_anomaly_baselines(updated_at DESC)")


def _price_anomaly_key(quote: dict[str, Any]) -> tuple[str, str, str]:
    """功能：执行“ price anomaly key”对应的既有处理步骤，不改变调用约定。

关键参数：quote；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return (
        str(quote.get("供应商名称") or "").strip(),
        str(quote.get("目的地国家代码") or "").strip(),
        str(quote.get("运输方式") or "").strip(),
    )


def price_anomaly_baseline(quote: dict[str, Any]) -> dict[str, Any] | None:
    """功能：执行“price anomaly baseline”对应的既有处理步骤，不改变调用约定。

关键参数：quote；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    supplier, destination, method = _price_anomaly_key(quote)
    if not all((supplier, destination, method)):
        return None
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with _retrying_connection(shadow_sqlite_path()) as connection:
            row = connection.execute(
                "SELECT standard_price, inquiry_id, quote_id, updated_at FROM price_anomaly_baselines "
                "WHERE supplier = ? AND destination_country_code = ? AND shipping_method = ?",
                (supplier, destination, method),
            ).fetchone()
    except (OSError, sqlite3.Error):
        return None
    if row is None:
        return None
    return {"standard_price": float(row[0]), "inquiry_id": str(row[1]), "quote_id": str(row[2]), "updated_at": str(row[3])}


def store_price_anomaly_baseline(quote: dict[str, Any]) -> bool:
    """功能：执行“store price anomaly baseline”对应的既有处理步骤，不改变调用约定。

关键参数：quote；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    supplier, destination, method = _price_anomaly_key(quote)
    if str(quote.get("报价类型") or "") != "标准报价" or not all((supplier, destination, method)):
        return False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        standard_price = float(quote.get("标准价") or quote.get("计算总价"))
    except (TypeError, ValueError):
        return False
    if standard_price <= 0:
        return False
    inquiry_id = str(quote.get("询价ID") or "").strip()
    quote_id = str(quote.get("报价ID") or quote.get("供应商回复消息ID") or "").strip()
    if not inquiry_id:
        return False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with _retrying_connection(shadow_sqlite_path()) as connection:
            connection.execute(
                "INSERT INTO price_anomaly_baselines (supplier, destination_country_code, shipping_method, standard_price, inquiry_id, quote_id, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(supplier, destination_country_code, shipping_method) DO UPDATE SET "
                "standard_price = excluded.standard_price, inquiry_id = excluded.inquiry_id, quote_id = excluded.quote_id, updated_at = excluded.updated_at",
                (supplier, destination, method, standard_price, inquiry_id, quote_id, _time()),
            )
        return True
    except (OSError, sqlite3.Error):
        return False


def prepare_outbox_task(*, task_key: str, inquiry_id: str, source_message_id: str, target_chat_id: str, root_message_id: str, purpose: str, payload: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“prepare outbox task”对应的既有处理步骤，不改变调用约定。

关键参数：task_key、inquiry_id、source_message_id、target_chat_id、root_message_id、purpose、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    path = shadow_sqlite_path(); path.parent.mkdir(parents=True, exist_ok=True)
    with _retrying_connection(path) as connection:
        now = _time()
        connection.execute("INSERT OR IGNORE INTO outbox_tasks (task_key, inquiry_id, source_message_id, target_chat_id, root_message_id, purpose, payload_json, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)", (task_key, inquiry_id, source_message_id, target_chat_id, root_message_id, purpose, _json(payload), now, now))
        row = connection.execute("SELECT task_key, status, attempts, message_id, last_error FROM outbox_tasks WHERE task_key = ?", (task_key,)).fetchone()
        if row and row[1] == "SENDING":
            connection.execute("UPDATE outbox_tasks SET status = 'UNCERTAIN', last_error = 'process interrupted after send was started', updated_at = ? WHERE task_key = ?", (_time(), task_key))
            row = (row[0], "UNCERTAIN", row[2], row[3], "process interrupted after send was started")
        return {"task_key": str(row[0]), "status": str(row[1]), "attempts": int(row[2]), "message_id": str(row[3]), "last_error": str(row[4])}


def mark_outbox_sending(task_key: str) -> dict[str, Any] | None:
    """功能：执行“mark outbox sending”对应的既有处理步骤，不改变调用约定。

关键参数：task_key；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        cursor = connection.execute("UPDATE outbox_tasks SET status = 'SENDING', attempts = attempts + 1, updated_at = ? WHERE task_key = ? AND status IN ('PENDING', 'FAILED')", (_time(), task_key))
        if cursor.rowcount != 1:
            return None
        row = connection.execute("SELECT task_key, status, attempts, message_id, last_error FROM outbox_tasks WHERE task_key = ?", (task_key,)).fetchone()
        return {"task_key": str(row[0]), "status": str(row[1]), "attempts": int(row[2]), "message_id": str(row[3]), "last_error": str(row[4])}


def mark_outbox_sent(task_key: str, message_id: str) -> None:
    """功能：执行“mark outbox sent”对应的既有处理步骤，不改变调用约定。

关键参数：task_key、message_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        connection.execute("UPDATE outbox_tasks SET status = 'SENT', message_id = ?, last_error = '', updated_at = ? WHERE task_key = ?", (message_id, _time(), task_key))


def mark_outbox_failed(task_key: str, error: str, *, max_attempts: int) -> dict[str, Any]:
    """功能：执行“mark outbox failed”对应的既有处理步骤，不改变调用约定。

关键参数：task_key、error、max_attempts；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        row = connection.execute("SELECT attempts FROM outbox_tasks WHERE task_key = ?", (task_key,)).fetchone()
        attempts = int(row[0]) if row else 0
        status = "HUMAN_REQUIRED" if attempts >= max_attempts else "FAILED"
        connection.execute("UPDATE outbox_tasks SET status = ?, last_error = ?, updated_at = ? WHERE task_key = ?", (status, error[:500], _time(), task_key))
        return {"task_key": task_key, "status": status, "attempts": attempts, "last_error": error[:500]}


def outbox_recovery_tasks(*, stale_sending_seconds: int = 300) -> list[dict[str, Any]]:
    """功能：执行“outbox recovery tasks”对应的既有处理步骤，不改变调用约定。

关键参数：stale_sending_seconds；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        cutoff = datetime.now(UTC8).timestamp() - max(0, stale_sending_seconds)
        sending = connection.execute("SELECT task_key, updated_at FROM outbox_tasks WHERE status = 'SENDING'").fetchall()
        for task_key, updated_at in sending:
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                stale = datetime.fromisoformat(str(updated_at)).timestamp() <= cutoff
            except ValueError:
                stale = True
            if stale:
                connection.execute("UPDATE outbox_tasks SET status = 'UNCERTAIN', last_error = 'process interrupted after send was started', updated_at = ? WHERE task_key = ?", (_time(), str(task_key)))
        rows = connection.execute("SELECT task_key, inquiry_id, source_message_id, target_chat_id, root_message_id, purpose, payload_json, status, attempts, message_id, last_error FROM outbox_tasks WHERE status IN ('PENDING', 'FAILED', 'UNCERTAIN', 'HUMAN_REQUIRED') ORDER BY updated_at, task_key").fetchall()
    return [{"task_key": str(row[0]), "inquiry_id": str(row[1]), "source_message_id": str(row[2]), "target_chat_id": str(row[3]), "root_message_id": str(row[4]), "purpose": str(row[5]), "payload": json.loads(str(row[6])), "status": str(row[7]), "attempts": int(row[8]), "message_id": str(row[9]), "last_error": str(row[10])} for row in rows]


def archive_human_required_outbox_tasks(*, task_keys: list[str], reason: str) -> dict[str, Any]:
    """归档指定的历史人工提醒；不删除任务，也不触发任何外部投递。"""
    normalized = [str(key).strip() for key in task_keys if str(key).strip()]
    if not normalized or len(normalized) != len(set(normalized)):
        return {"ok": False, "reason": "task_keys_required_and_unique", "archived": [], "rejected": normalized}
    if not str(reason).strip():
        return {"ok": False, "reason": "archive_reason_required", "archived": [], "rejected": normalized}
    archived: list[str] = []
    rejected: list[dict[str, str]] = []
    with _retrying_connection(shadow_sqlite_path()) as connection:
        for task_key in normalized:
            row = connection.execute(
                "SELECT inquiry_id, purpose, status FROM outbox_tasks WHERE task_key = ?", (task_key,)
            ).fetchone()
            if row is None:
                rejected.append({"task_key": task_key, "reason": "task_not_found"})
                continue
            inquiry_id, purpose, status = (str(row[0]), str(row[1]), str(row[2]))
            if purpose != "internal_question_reminder" or status != "HUMAN_REQUIRED":
                rejected.append({"task_key": task_key, "reason": "not_historical_human_reminder"})
                continue
            now = _time()
            cursor = connection.execute(
                "UPDATE outbox_tasks SET status = 'ARCHIVED', last_error = ?, updated_at = ? "
                "WHERE task_key = ? AND status = 'HUMAN_REQUIRED'",
                (f"archived: {str(reason).strip()[:420]}", now, task_key),
            )
            if cursor.rowcount != 1:
                rejected.append({"task_key": task_key, "reason": "archive_race"})
                continue
            connection.execute(
                "INSERT OR IGNORE INTO audit_events (event_key, inquiry_id, timestamp, operation, actor, raw_text, analysis_json, result_json, context_json) "
                "VALUES (?, ?, ?, 'outbox_archived', 'maintenance_cli', '', ?, ?, ?)",
                (f"outbox_archive:{task_key}", inquiry_id, now, _json({"task_key": task_key, "previous_status": status}),
                 _json({"status": "ARCHIVED"}), _json({"reason": str(reason).strip(), "purpose": purpose})),
            )
            archived.append(task_key)
    return {"ok": not rejected, "archived": archived, "rejected": rejected}


def prepare_inquiry_fanout(*, source_key: str, inquiry_id: str, internal_chat_id: str, internal_topic_id: str, main_fields: dict[str, Any], suppliers: dict[str, dict[str, str]]) -> dict[str, Any]:
    """功能：执行“prepare inquiry fanout”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、inquiry_id、internal_chat_id、internal_topic_id、main_fields、suppliers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        now = _time()
        connection.execute("INSERT OR IGNORE INTO inquiry_fanout_plans (source_key, inquiry_id, internal_chat_id, internal_topic_id, main_fields_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (source_key, inquiry_id, internal_chat_id, internal_topic_id, _json(main_fields), now, now))
        for supplier, item in suppliers.items():
            connection.execute("INSERT OR IGNORE INTO inquiry_fanout_tasks (source_key, supplier, chat_id, chat_mode, body, status, updated_at) VALUES (?, ?, ?, ?, ?, 'PENDING', ?)", (source_key, supplier, str(item.get("chat_id") or ""), str(item.get("chat_mode") or ""), str(item.get("body") or ""), now))
        plan = connection.execute("SELECT inquiry_id, internal_chat_id, internal_topic_id, main_fields_json, binding_record_id, confirmation_sent FROM inquiry_fanout_plans WHERE source_key = ?", (source_key,)).fetchone()
        tasks = connection.execute("SELECT supplier, chat_id, chat_mode, body, status, attempts, result_json, last_error FROM inquiry_fanout_tasks WHERE source_key = ? ORDER BY rowid", (source_key,)).fetchall()
    return {"source_key": source_key, "inquiry_id": str(plan[0]), "internal_chat_id": str(plan[1]), "internal_topic_id": str(plan[2]), "main_fields": json.loads(str(plan[3])), "binding_record_id": str(plan[4]), "confirmation_sent": bool(plan[5]), "tasks": [{"supplier": str(row[0]), "chat_id": str(row[1]), "chat_mode": str(row[2]), "body": str(row[3]), "status": str(row[4]), "attempts": int(row[5]), "result": json.loads(str(row[6])), "last_error": str(row[7])} for row in tasks]}


def set_inquiry_fanout_binding(source_key: str, record_id: str) -> None:
    """功能：执行“set inquiry fanout binding”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        connection.execute("UPDATE inquiry_fanout_plans SET binding_record_id = ?, updated_at = ? WHERE source_key = ?", (record_id, _time(), source_key))


def claim_inquiry_fanout_task(source_key: str, supplier: str) -> dict[str, Any] | None:
    """功能：执行“claim inquiry fanout task”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、supplier；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        row = connection.execute("SELECT chat_id, chat_mode, body, status, attempts FROM inquiry_fanout_tasks WHERE source_key = ? AND supplier = ?", (source_key, supplier)).fetchone()
        if not row or row[3] not in {"PENDING", "FAILED"}:
            return None
        connection.execute("UPDATE inquiry_fanout_tasks SET status = 'SENDING', attempts = attempts + 1, updated_at = ? WHERE source_key = ? AND supplier = ?", (_time(), source_key, supplier))
        return {"supplier": supplier, "chat_id": str(row[0]), "chat_mode": str(row[1]), "body": str(row[2]), "attempts": int(row[4]) + 1}


def finish_inquiry_fanout_task(source_key: str, supplier: str, result: dict[str, Any]) -> None:
    """功能：执行“finish inquiry fanout task”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、supplier、result；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        connection.execute("UPDATE inquiry_fanout_tasks SET status = 'SENT', result_json = ?, last_error = '', updated_at = ? WHERE source_key = ? AND supplier = ?", (_json(result), _time(), source_key, supplier))


def fail_inquiry_fanout_task(source_key: str, supplier: str, error: str, *, max_attempts: int = 3) -> dict[str, Any]:
    """功能：执行“fail inquiry fanout task”对应的既有处理步骤，不改变调用约定。

关键参数：source_key、supplier、error、max_attempts；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        row = connection.execute("SELECT attempts FROM inquiry_fanout_tasks WHERE source_key = ? AND supplier = ?", (source_key, supplier)).fetchone()
        attempts = int(row[0]) if row else 0
        status = "HUMAN_REQUIRED" if attempts >= max_attempts else "FAILED"
        connection.execute("UPDATE inquiry_fanout_tasks SET status = ?, last_error = ?, updated_at = ? WHERE source_key = ? AND supplier = ?", (status, error[:500], _time(), source_key, supplier))
        return {"status": status, "attempts": attempts, "last_error": error[:500]}


def inquiry_fanout_plan(source_key: str) -> dict[str, Any] | None:
    """功能：执行“inquiry fanout plan”对应的既有处理步骤，不改变调用约定。

关键参数：source_key；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        connection.execute("UPDATE inquiry_fanout_tasks SET status = 'UNCERTAIN', last_error = 'process interrupted after supplier topic creation started', updated_at = ? WHERE source_key = ? AND status = 'SENDING'", (_time(), source_key))
        row = connection.execute("SELECT inquiry_id FROM inquiry_fanout_plans WHERE source_key = ?", (source_key,)).fetchone()
    return prepare_inquiry_fanout(source_key=source_key, inquiry_id="", internal_chat_id="", internal_topic_id="", main_fields={}, suppliers={}) if row else None


def pending_inquiry_fanout_sources() -> list[str]:
    """功能：执行“pending inquiry fanout sources”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        rows = connection.execute("SELECT DISTINCT source_key FROM inquiry_fanout_tasks WHERE status IN ('PENDING', 'FAILED') ORDER BY updated_at").fetchall()
    return [str(row[0]) for row in rows]


def mark_inquiry_fanout_confirmed(source_key: str) -> None:
    """功能：执行“mark inquiry fanout confirmed”对应的既有处理步骤，不改变调用约定。

关键参数：source_key；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        connection.execute("UPDATE inquiry_fanout_plans SET confirmation_sent = 1, updated_at = ? WHERE source_key = ?", (_time(), source_key))


@contextmanager
def runtime_lease(scope: str, *, seconds: int = 120):
    """功能：执行“runtime lease”对应的既有处理步骤，不改变调用约定。

关键参数：scope、seconds；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    owner = uuid.uuid4().hex
    now = datetime.now(UTC8)
    expires = (now.timestamp() + seconds)
    with _retrying_connection(shadow_sqlite_path()) as connection:
        row = connection.execute("SELECT owner, expires_at, version FROM runtime_leases WHERE scope = ?", (scope,)).fetchone()
        expired = not row or datetime.fromisoformat(str(row[1])).timestamp() <= now.timestamp()
        if expired:
            version = int(row[2]) + 1 if row else 1
            connection.execute("INSERT OR REPLACE INTO runtime_leases (scope, owner, expires_at, version) VALUES (?, ?, ?, ?)", (scope, owner, datetime.fromtimestamp(expires, UTC8).isoformat(), version))
            acquired = True
        else:
            acquired = False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        yield {"acquired": acquired, "owner": owner}
    finally:
        if acquired:
            with _retrying_connection(shadow_sqlite_path()) as connection:
                connection.execute("DELETE FROM runtime_leases WHERE scope = ? AND owner = ?", (scope, owner))


def next_inquiry_sequence(day: str, initial_sequence: int) -> int:
    """功能：执行“next inquiry sequence”对应的既有处理步骤，不改变调用约定。

关键参数：day、initial_sequence；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        row = connection.execute("SELECT sequence FROM inquiry_id_counters WHERE day = ?", (day,)).fetchone()
        sequence = max(int(row[0]) if row else 0, initial_sequence) + 1
        connection.execute("INSERT OR REPLACE INTO inquiry_id_counters (day, sequence) VALUES (?, ?)", (day, sequence))
        return sequence


def _record_storage_health(path: Path, operation: str, category: str, detail: str) -> None:
    """功能：执行“ record storage health”对应的既有处理步骤，不改变调用约定。

关键参数：path、operation、category、detail；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with _retrying_connection(path) as connection:
            connection.execute(
                "INSERT INTO runtime_ledger_health_events (created_at, operation, category, detail) VALUES (?, ?, ?, ?)",
                (_time(), operation, category, detail[:500]),
            )
    except (OSError, sqlite3.Error):
        return


def record_event(
    inquiry_id: str,
    *,
    event_key: str,
    timestamp: str,
    operation: str,
    actor: str,
    raw_text: str,
    analysis: Any,
    result: Any,
    context: dict[str, Any],
) -> bool:
    """功能：执行“record event”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、event_key、timestamp、operation、actor、raw_text、analysis、result；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not inquiry_id or not event_key:
        return False
    path = shadow_sqlite_path()
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path, timeout=5) as connection:
            connection.execute("PRAGMA busy_timeout = 5000")
            _schema(connection)
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO audit_events (
                    event_key, inquiry_id, timestamp, operation, actor,
                    raw_text, analysis_json, result_json, context_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_key, inquiry_id, timestamp, operation, actor,
                    raw_text, _json(analysis), _json(result), _json(context),
                ),
            )
            return cursor.rowcount == 1
    except (OSError, sqlite3.Error):
        return False


def record_token_usage(record: dict[str, Any]) -> bool:
    """功能：执行“record token usage”对应的既有处理步骤，不改变调用约定。

关键参数：record；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        path = shadow_sqlite_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path, timeout=5) as connection:
            connection.execute("PRAGMA busy_timeout = 5000")
            _schema(connection)
            connection.execute(
                """
                INSERT INTO llm_token_usage (
                    time_utc8, input_prompt, output, input_tokens, output_tokens, total_tokens
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(record.get("time_utc8") or _time()),
                    str(record.get("input_prompt") or ""),
                    str(record.get("output") or ""),
                    record.get("input_tokens"), record.get("output_tokens"), record.get("total_tokens"),
                ),
            )
        return True
    except (OSError, sqlite3.Error):
        return False


def audit_events_for_inquiry(inquiry_id: str) -> list[dict[str, Any]]:
    """功能：执行“audit events for inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with sqlite3.connect(shadow_sqlite_path(), timeout=5) as connection:
            _schema(connection)
            rows = connection.execute(
                "SELECT event_key, timestamp, operation, actor, raw_text, analysis_json, result_json, context_json FROM audit_events WHERE inquiry_id = ? ORDER BY timestamp, event_key",
                (inquiry_id,),
            ).fetchall()
        return [{"event_key": key, "timestamp": timestamp, "operation": operation, "actor": actor, "raw_text": raw_text,
                 "analysis": json.loads(analysis), "result": json.loads(result), "context": json.loads(context)}
                for key, timestamp, operation, actor, raw_text, analysis, result, context in rows]
    except (OSError, sqlite3.Error, json.JSONDecodeError):
        return []


def delete_audit_events(inquiry_id: str) -> None:
    """功能：执行“delete audit events”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with sqlite3.connect(shadow_sqlite_path(), timeout=5) as connection:
            _schema(connection)
            connection.execute("DELETE FROM audit_events WHERE inquiry_id = ?", (inquiry_id,))
    except (OSError, sqlite3.Error):
        return


def runtime_database_summary() -> dict[str, Any]:
    """功能：执行“runtime database summary”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    path = shadow_sqlite_path()
    result: dict[str, Any] = {"path": str(path), "exists": path.exists(), "integrity": "missing"}
    if not path.exists():
        return result
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with sqlite3.connect(path, timeout=5) as connection:
            _schema(connection)
            result["integrity"] = str(connection.execute("PRAGMA quick_check").fetchone()[0])
            for table in ("technical_records", "audit_events", "branch_messages", "branch_analyses", "active_inquiries", "llm_token_usage"):
                result[table] = int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            result["bitable_index_refreshed_at"] = {
                str(row[0]): str(row[1])
                for row in connection.execute("SELECT table_name, refreshed_at FROM bitable_index_state")
            }
            health_rows = connection.execute("SELECT created_at, operation, category, detail FROM runtime_ledger_health_events ORDER BY sequence DESC LIMIT 10").fetchall()
            result["storage_health"] = [
                {"time": str(created_at), "operation": str(operation), "category": str(category), "detail": str(detail)}
                for created_at, operation, category, detail in health_rows
            ]
            result["busy_timeout_ms"] = sqlite_busy_timeout_ms()
            result["journal_mode"] = str(connection.execute("PRAGMA journal_mode").fetchone()[0])
            result["outbox"] = {
                str(status): int(count)
                for status, count in connection.execute("SELECT status, COUNT(*) FROM outbox_tasks GROUP BY status")
            }
        return result
    except (OSError, sqlite3.Error) as exc:
        result["integrity"] = f"error: {exc}"
        return result


def append_branch_message(
    inquiry_id: str,
    supplier: str,
    *,
    message_id: str,
    name: str,
    content: str,
    kind: str,
    occurred_at: str = "",
) -> bool:
    """功能：执行“append branch message”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、message_id、name、content、kind、occurred_at；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not all((inquiry_id, supplier, message_id, name, content, kind)):
        return False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        path = shadow_sqlite_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with _retrying_connection(path) as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO branch_messages (
                    inquiry_id, supplier, message_id, name, occurred_at, content, kind
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (inquiry_id, supplier, message_id, name, _time(occurred_at), content, kind),
            )
            return cursor.rowcount == 1
    except (OSError, sqlite3.Error) as exc:
        _record_storage_health(path, "append_branch_message", "storage_unavailable", str(exc))
        return False


def branch_messages(inquiry_id: str, supplier: str) -> list[dict[str, str]]:
    """功能：执行“branch messages”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not inquiry_id or not supplier:
        return []
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        with _retrying_connection(shadow_sqlite_path()) as connection:
            _schema(connection)
            rows = connection.execute(
                """
                SELECT message_id, name, occurred_at, content, kind
                FROM branch_messages
                WHERE inquiry_id = ? AND supplier = ?
                ORDER BY occurred_at, message_id
                """,
                (inquiry_id, supplier),
            ).fetchall()
        return [
            {"message_id": str(message_id), "name": str(name), "time": str(occurred_at), "content": str(content), "kind": str(kind)}
            for message_id, name, occurred_at, content, kind in rows
        ]
    except (OSError, sqlite3.Error):
        return []


def record_branch_analysis(inquiry_id: str, supplier: str, message_id: str, analysis: Any) -> bool:
    """功能：执行“record branch analysis”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、message_id、analysis；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not all((inquiry_id, supplier, message_id)):
        return False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        path = shadow_sqlite_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with _retrying_connection(path) as connection:
            cursor = connection.execute(
                """
                INSERT OR REPLACE INTO branch_analyses (
                    inquiry_id, supplier, message_id, created_at, analysis_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (inquiry_id, supplier, message_id, _time(), _json(analysis)),
            )
            return cursor.rowcount == 1
    except (OSError, sqlite3.Error) as exc:
        _record_storage_health(path, "record_branch_analysis", "storage_degraded", str(exc))
        return False


# 配置常量 _INDEXED_FIELDS：值来自既有运行配置、官方接口约定或当前模块默认值。
_INDEXED_FIELDS = ("询价ID", "幂等键", "群ID", "internal_topic_id", "消息ID")


def _field_value(fields: dict[str, Any], name: str) -> str:
    """功能：执行“ field value”对应的既有处理步骤，不改变调用约定。

关键参数：fields、name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    value = fields.get(name, "")
    return str(value or "")


def _binding_entries(fields: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    """功能：执行“ binding entries”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = fields.get("topic_binding_json", "")
    if isinstance(raw, str):
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            bindings = json.loads(raw)
        except json.JSONDecodeError:
            bindings = {}
    else:
        bindings = raw
    if not isinstance(bindings, dict):
        return []
    entries: list[tuple[str, str, str, str]] = []
    branches = [("internal", "", bindings.get("internal_topic"))]
    suppliers = bindings.get("supplier_topics", {})
    if isinstance(suppliers, dict):
        branches.extend(("supplier", str(company), metadata) for company, metadata in suppliers.items())
    for role, supplier, metadata in branches:
        if not isinstance(metadata, dict):
            continue
        chat_id = str(metadata.get("chat_id") or "")
        identifiers = [str(metadata.get(name) or "") for name in ("topic_id", "thread_id", "root_id", "root_message_id", "parent_id", "parent_message_id")]
        identifiers = [item for item in identifiers if item]
        if not identifiers and metadata.get("message_id"):
            identifiers = [str(metadata["message_id"])]
        entries.extend((chat_id, identifier, role, supplier) for identifier in identifiers if chat_id)
    return entries


def _sync_ledger_indexes(connection: sqlite3.Connection, sequence: int, fields: dict[str, Any]) -> None:
    """功能：执行“ sync ledger indexes”对应的既有处理步骤，不改变调用约定。

关键参数：connection、sequence、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    connection.execute("DELETE FROM runtime_ledger_field_index WHERE record_sequence = ?", (sequence,))
    connection.execute("DELETE FROM runtime_ledger_binding_index WHERE record_sequence = ?", (sequence,))
    for name in _INDEXED_FIELDS:
        value = _field_value(fields, name)
        if value:
            connection.execute("INSERT OR IGNORE INTO runtime_ledger_field_index (record_sequence, field_name, field_value) VALUES (?, ?, ?)", (sequence, name, value))
    for chat_id, topic_id, role, supplier in _binding_entries(fields):
        connection.execute("INSERT OR IGNORE INTO runtime_ledger_binding_index (record_sequence, chat_id, topic_id, branch_role, supplier) VALUES (?, ?, ?, ?, ?)", (sequence, chat_id, topic_id, role, supplier))


def _ensure_ledger_indexes(connection: sqlite3.Connection) -> None:
    """功能：执行“ ensure ledger indexes”对应的既有处理步骤，不改变调用约定。

关键参数：connection；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    state = connection.execute("SELECT value FROM runtime_ledger_index_state WHERE name = 'ledger_index_version'").fetchone()
    if state and str(state[0]) == "1":
        return
    for sequence, fields_json in connection.execute("SELECT sequence, fields_json FROM technical_records"):
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            fields = json.loads(str(fields_json))
        except json.JSONDecodeError:
            fields = {}
        if isinstance(fields, dict):
            _sync_ledger_indexes(connection, int(sequence), fields)
    connection.execute("INSERT OR REPLACE INTO runtime_ledger_index_state (name, value) VALUES ('ledger_index_version', '1')")


class SQLiteRuntimeLedger:
    """Local runtime ledger for bindings, idempotency and audit records.

    It intentionally offers the tiny Bitable-like surface that existing Logistics
    modules already use.  Thus bindings, idempotency keys and delivery audits
    move together, while business facts keep using the Feishu main and
    supplier tables.
    """

    def __init__(self, path: Path | None = None) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.path = path or shadow_sqlite_path()

    @staticmethod
    def _record(sequence: int, fields_json: str) -> dict[str, Any]:
        """功能：执行“ record”对应的既有处理步骤，不改变调用约定。

关键参数：sequence、fields_json；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            fields = json.loads(fields_json)
        except json.JSONDecodeError:
            fields = {}
        return {
            "record_id": f"sqlite-tech-{sequence}",
            "fields": fields if isinstance(fields, dict) else {},
        }

    @staticmethod
    def _sequence(record_id: str) -> int | None:
        """功能：执行“ sequence”对应的既有处理步骤，不改变调用约定。

关键参数：record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            return int(str(record_id).removeprefix("sqlite-tech-"))
        except ValueError:
            return None

    def _connection(self) -> sqlite3.Connection:
        """功能：执行“ connection”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = _retrying_connection(self.path)
        _ensure_ledger_indexes(connection)
        return connection

    def list_records(self, page_size: int = 100, filter_expr: str | None = None) -> list[dict[str, Any]]:
        """功能：执行“list records”对应的既有处理步骤，不改变调用约定。

关键参数：self、page_size、filter_expr；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        del page_size, filter_expr
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            with self._connection() as connection:
                rows = connection.execute(
                    "SELECT sequence, fields_json FROM technical_records ORDER BY sequence"
                ).fetchall()
            return [self._record(int(sequence), str(fields_json)) for sequence, fields_json in rows]
        except (OSError, sqlite3.Error):
            return []

    def create_record(self, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        now = _time()
        serialized = _json(_stored_fields(fields))
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT INTO technical_records (legacy_record_id, fields_json, created_at, updated_at) VALUES (NULL, ?, ?, ?)",
                (serialized, now, now),
            )
            sequence = int(cursor.lastrowid)
            _sync_ledger_indexes(connection, sequence, _stored_fields(fields))
        return self._record(sequence, serialized)

    def update_record(self, record_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“update record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        sequence = self._sequence(record_id)
        if sequence is None:
            raise ValueError("invalid SQLite ledger record ID")
        with self._connection() as connection:
            row = connection.execute(
                "SELECT fields_json FROM technical_records WHERE sequence = ?", (sequence,)
            ).fetchone()
            if row is None:
                raise KeyError(record_id)
            current = self._record(sequence, str(row[0]))["fields"]
            current.update(_stored_fields(fields))
            serialized = _json(current)
            connection.execute(
                "UPDATE technical_records SET fields_json = ?, updated_at = ? WHERE sequence = ?",
                (serialized, _time(), sequence),
            )
            _sync_ledger_indexes(connection, sequence, current)
        return self._record(sequence, serialized)

    def delete_record(self, record_id: str) -> dict[str, Any]:
        """功能：执行“delete record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        sequence = self._sequence(record_id)
        if sequence is None:
            raise ValueError("invalid SQLite ledger record ID")
        with self._connection() as connection:
            connection.execute("DELETE FROM technical_records WHERE sequence = ?", (sequence,))
            connection.execute("DELETE FROM runtime_ledger_field_index WHERE record_sequence = ?", (sequence,))
            connection.execute("DELETE FROM runtime_ledger_binding_index WHERE record_sequence = ?", (sequence,))
        return {"record_id": record_id}

    def find_one_by_field(self, field_name: str, value: str) -> dict[str, Any] | None:
        """功能：执行“find one by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、field_name、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        records = self.find_records_by_field(field_name, value)
        return records[0] if records else None

    def find_records_by_field(self, field_name: str, value: str) -> list[dict[str, Any]]:
        """功能：执行“find records by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、field_name、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if not value:
            return []
        with self._connection() as connection:
            if field_name in _INDEXED_FIELDS:
                rows = connection.execute(
                    "SELECT r.sequence, r.fields_json FROM runtime_ledger_field_index i JOIN technical_records r ON r.sequence = i.record_sequence WHERE i.field_name = ? AND i.field_value = ? ORDER BY r.sequence",
                    (field_name, str(value)),
                ).fetchall()
            else:
                rows = connection.execute("SELECT sequence, fields_json FROM technical_records ORDER BY sequence").fetchall()
        records = [self._record(int(sequence), str(fields_json)) for sequence, fields_json in rows]
        return records if field_name in _INDEXED_FIELDS else [record for record in records if _field_value(record["fields"], field_name) == str(value)]

    def find_binding_records(self, chat_id: str, topic_id: str) -> list[dict[str, Any]]:
        """功能：执行“find binding records”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if not chat_id or not topic_id:
            return []
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT r.sequence, r.fields_json FROM runtime_ledger_binding_index i JOIN technical_records r ON r.sequence = i.record_sequence WHERE i.chat_id = ? AND i.topic_id = ? ORDER BY r.sequence",
                (chat_id, topic_id),
            ).fetchall()
        return [self._record(int(sequence), str(fields_json)) for sequence, fields_json in rows]

    def list_fields(self) -> list[dict[str, Any]]:
        """功能：执行“list fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return []

    def ensure_fields(self) -> None:
        """功能：执行“ensure fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return None

    def import_legacy_records(self, records: list[dict[str, Any]]) -> int:
        """功能：执行“import legacy records”对应的既有处理步骤，不改变调用约定。

关键参数：self、records；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        imported = 0
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            with self._connection() as connection:
                for record in records:
                    legacy_id = str(record.get("record_id") or "")
                    fields = record.get("fields")
                    if not legacy_id or not isinstance(fields, dict):
                        continue
                    cursor = connection.execute(
                        "INSERT OR IGNORE INTO technical_records (legacy_record_id, fields_json, created_at, updated_at) VALUES (?, ?, ?, ?)",
                        (legacy_id, _json(_stored_fields(fields)), _time(), _time()),
                    )
                    if cursor.rowcount:
                        _sync_ledger_indexes(connection, int(cursor.lastrowid), _stored_fields(fields))
                    imported += cursor.rowcount
        except (OSError, sqlite3.Error):
            return 0
        return imported
