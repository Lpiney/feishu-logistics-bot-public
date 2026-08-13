"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any
import json

from .shadow_sqlite import _retrying_connection, _time, shadow_sqlite_path


_TASK_COLUMNS = (
    "inquiry_id, supplier, inquiry_body, status, attempts, copied_app_token, table_id, "
    "form_id, public_url, started_at, deadline_at, public_read_json, last_error"
)


def _ensure_column(connection: Any, table: str, column: str, definition: str) -> None:
    columns = {str(row[1]) for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _schema(connection: Any) -> None:
    """功能：执行“ schema”对应的既有处理步骤，不改变调用约定。

关键参数：connection；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    connection.execute(
        "CREATE TABLE IF NOT EXISTS wecom_form_plans ("
        "inquiry_id TEXT PRIMARY KEY, source_key TEXT NOT NULL UNIQUE, "
        "internal_chat_id TEXT NOT NULL, internal_topic_id TEXT NOT NULL, "
        "source_message_id TEXT NOT NULL, inquiry_body TEXT NOT NULL, "
        "status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS wecom_form_tasks ("
        "inquiry_id TEXT NOT NULL, supplier TEXT NOT NULL, inquiry_body TEXT NOT NULL, "
        "status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, "
        "copied_app_token TEXT NOT NULL DEFAULT '', table_id TEXT NOT NULL DEFAULT '', "
        "form_id TEXT NOT NULL DEFAULT '', public_url TEXT NOT NULL DEFAULT '', "
        "started_at TEXT NOT NULL DEFAULT '', deadline_at TEXT NOT NULL DEFAULT '', "
        "public_read_json TEXT NOT NULL DEFAULT '{}', "
        "last_error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, "
        "PRIMARY KEY (inquiry_id, supplier))"
    )
    _ensure_column(connection, "wecom_form_tasks", "public_read_json", "TEXT NOT NULL DEFAULT '{}'")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_wecom_form_tasks_status "
        "ON wecom_form_tasks(status, updated_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS wecom_form_submissions ("
        "inquiry_id TEXT NOT NULL, supplier TEXT NOT NULL, record_id TEXT NOT NULL, "
        "submitted_at TEXT NOT NULL, fields_json TEXT NOT NULL, status TEXT NOT NULL, "
        "result_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, "
        "PRIMARY KEY (inquiry_id, supplier, record_id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_wecom_form_submissions_latest "
        "ON wecom_form_submissions(inquiry_id, supplier, submitted_at, record_id)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS wecom_form_close_tasks ("
        "inquiry_id TEXT NOT NULL, supplier TEXT NOT NULL, status TEXT NOT NULL, "
        "attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT NOT NULL DEFAULT '', "
        "created_at TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (inquiry_id, supplier))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS wecom_form_events ("
        "event_id TEXT PRIMARY KEY, app_token TEXT NOT NULL, table_id TEXT NOT NULL, "
        "record_id TEXT NOT NULL, action TEXT NOT NULL, payload_json TEXT NOT NULL, "
        "status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT NOT NULL DEFAULT '', "
        "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_wecom_form_events_pending "
        "ON wecom_form_events(status, updated_at)"
    )


def _task(row: tuple[Any, ...]) -> dict[str, Any]:
    """功能：执行“ task”对应的既有处理步骤，不改变调用约定。

关键参数：row；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    public_read_raw = str(row[11]) if len(row) > 12 else "{}"
    last_error = str(row[12]) if len(row) > 12 else str(row[11])
    try:
        public_read = json.loads(public_read_raw)
    except json.JSONDecodeError:
        public_read = {}
    return {
        "inquiry_id": str(row[0]), "supplier": str(row[1]), "inquiry_body": str(row[2]),
        "status": str(row[3]), "attempts": int(row[4]), "copied_app_token": str(row[5]),
        "table_id": str(row[6]), "form_id": str(row[7]), "public_url": str(row[8]),
        "started_at": str(row[9]), "deadline_at": str(row[10]), "public_read": public_read,
        "last_error": last_error,
    }


def prepare_form_plan(
    *, inquiry_id: str, source_key: str, internal_chat_id: str, internal_topic_id: str,
    source_message_id: str, inquiry_body: str, suppliers: list[str],
) -> dict[str, Any]:
    """功能：执行“prepare form plan”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、source_key、internal_chat_id、internal_topic_id、source_message_id、inquiry_body、suppliers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not inquiry_id or not source_key or not suppliers:
        raise ValueError("wecom_form_plan_requires_inquiry_source_and_suppliers")
    unique_suppliers = list(dict.fromkeys(str(item).strip() for item in suppliers if str(item).strip()))
    if not unique_suppliers:
        raise ValueError("wecom_form_plan_requires_suppliers")
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        now = _time()
        connection.execute(
            "INSERT OR IGNORE INTO wecom_form_plans "
            "(inquiry_id, source_key, internal_chat_id, internal_topic_id, source_message_id, inquiry_body, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)",
            (inquiry_id, source_key, internal_chat_id, internal_topic_id, source_message_id, inquiry_body, now, now),
        )
        for supplier in unique_suppliers:
            connection.execute(
                "INSERT OR IGNORE INTO wecom_form_tasks "
                "(inquiry_id, supplier, inquiry_body, status, created_at, updated_at) "
                "VALUES (?, ?, ?, 'PENDING_CREATE', ?, ?)",
                (inquiry_id, supplier, inquiry_body, now, now),
            )
        return form_plan(inquiry_id, connection=connection) or {}


def form_plan(inquiry_id: str, *, connection: Any | None = None) -> dict[str, Any] | None:
    """功能：执行“form plan”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、connection；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if connection is None:
        with _retrying_connection(shadow_sqlite_path()) as local:
            _schema(local)
            return form_plan(inquiry_id, connection=local)
    row = connection.execute(
        "SELECT inquiry_id, source_key, internal_chat_id, internal_topic_id, source_message_id, inquiry_body, status "
        "FROM wecom_form_plans WHERE inquiry_id = ?", (inquiry_id,)
    ).fetchone()
    if row is None:
        return None
    connection.execute(
        "UPDATE wecom_form_tasks SET status = 'UNCERTAIN', last_error = 'process interrupted after template copy started', updated_at = ? "
        "WHERE inquiry_id = ? AND status = 'COPYING'", (_time(), inquiry_id)
    )
    rows = connection.execute(
        f"SELECT {_TASK_COLUMNS} FROM wecom_form_tasks WHERE inquiry_id = ? ORDER BY supplier", (inquiry_id,)
    ).fetchall()
    return {
        "inquiry_id": str(row[0]), "source_key": str(row[1]), "internal_chat_id": str(row[2]),
        "internal_topic_id": str(row[3]), "source_message_id": str(row[4]),
        "inquiry_body": str(row[5]), "status": str(row[6]), "tasks": [_task(task) for task in rows],
    }


def claim_template_copy(inquiry_id: str, supplier: str) -> dict[str, Any] | None:
    """功能：执行“claim template copy”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        row = connection.execute(
            f"SELECT {_TASK_COLUMNS} FROM wecom_form_tasks WHERE inquiry_id = ? AND supplier = ?", (inquiry_id, supplier),
        ).fetchone()
        if row is None or str(row[3]) not in {"PENDING_CREATE", "FAILED"}:
            return None
        connection.execute(
            "UPDATE wecom_form_tasks SET status = 'COPYING', attempts = attempts + 1, updated_at = ? WHERE inquiry_id = ? AND supplier = ?",
            (_time(), inquiry_id, supplier),
        )
        claimed = list(row)
        claimed[3], claimed[4] = "COPYING", int(row[4]) + 1
        return _task(tuple(claimed))


def mark_form_ready(
    inquiry_id: str, supplier: str, *, copied_app_token: str, table_id: str, form_id: str,
    public_url: str, started_at: str, deadline_at: str, public_read: dict[str, Any] | None = None,
) -> None:
    """功能：执行“mark form ready”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、copied_app_token、table_id、form_id、public_url、started_at、deadline_at、public_read；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not all((copied_app_token, table_id, form_id, public_url, started_at, deadline_at)):
        raise ValueError("wecom_form_ready_requires_complete_resource")
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        public_read_json = json.dumps(public_read if isinstance(public_read, dict) else {}, ensure_ascii=False, default=str)
        cursor = connection.execute(
            "UPDATE wecom_form_tasks SET status = 'READY', copied_app_token = ?, table_id = ?, form_id = ?, public_url = ?, "
            "started_at = ?, deadline_at = ?, public_read_json = ?, last_error = '', updated_at = ? "
            "WHERE inquiry_id = ? AND supplier = ? AND status = 'COPYING'",
            (copied_app_token, table_id, form_id, public_url, started_at, deadline_at, public_read_json, _time(), inquiry_id, supplier),
        )
        if cursor.rowcount != 1:
            raise ValueError("wecom_form_task_not_copying")


def mark_template_copy_failed(inquiry_id: str, supplier: str, error: str, *, max_attempts: int = 4) -> dict[str, Any]:
    """功能：执行“mark template copy failed”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、error、max_attempts；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        row = connection.execute(
            "SELECT attempts FROM wecom_form_tasks WHERE inquiry_id = ? AND supplier = ?", (inquiry_id, supplier)
        ).fetchone()
        attempts = int(row[0]) if row else 0
        status = "HUMAN_REQUIRED" if attempts >= max_attempts else "FAILED"
        connection.execute(
            "UPDATE wecom_form_tasks SET status = ?, last_error = ?, updated_at = ? WHERE inquiry_id = ? AND supplier = ?",
            (status, str(error)[:500], _time(), inquiry_id, supplier),
        )
        return {"status": status, "attempts": attempts, "last_error": str(error)[:500]}


def record_form_submission(*, inquiry_id: str, supplier: str, record_id: str, submitted_at: str, fields: dict[str, Any]) -> bool:
    """功能：执行“record form submission”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、record_id、submitted_at、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not all((inquiry_id, supplier, record_id, submitted_at)):
        raise ValueError("wecom_form_submission_requires_identity_and_time")
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        now = _time()
        cursor = connection.execute(
            "INSERT OR IGNORE INTO wecom_form_submissions (inquiry_id, supplier, record_id, submitted_at, fields_json, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'PENDING', ?, ?)",
            (inquiry_id, supplier, record_id, submitted_at, json.dumps(fields, ensure_ascii=False, default=str), now, now),
        )
        if cursor.rowcount == 1:
            return True
        row = connection.execute("SELECT status FROM wecom_form_submissions WHERE inquiry_id = ? AND supplier = ? AND record_id = ?", (inquiry_id, supplier, record_id)).fetchone()
        if row and str(row[0]) == "FAILED":
            connection.execute("UPDATE wecom_form_submissions SET status = 'PENDING', updated_at = ? WHERE inquiry_id = ? AND supplier = ? AND record_id = ?", (now, inquiry_id, supplier, record_id))
            return True
        return False


def mark_form_submission_result(*, inquiry_id: str, supplier: str, record_id: str, status: str, result: dict[str, Any]) -> None:
    """功能：执行“mark form submission result”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、record_id、status、result；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        connection.execute(
            "UPDATE wecom_form_submissions SET status = ?, result_json = ?, updated_at = ? WHERE inquiry_id = ? AND supplier = ? AND record_id = ?",
            (status, json.dumps(result, ensure_ascii=False, default=str), _time(), inquiry_id, supplier, record_id),
        )


def has_newer_processed_submission(*, inquiry_id: str, supplier: str, submitted_at: str, record_id: str) -> bool:
    """功能：执行“has newer processed submission”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、submitted_at、record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        row = connection.execute(
            "SELECT 1 FROM wecom_form_submissions WHERE inquiry_id = ? AND supplier = ? AND status = 'PROCESSED' "
            "AND (submitted_at > ? OR (submitted_at = ? AND record_id > ?)) LIMIT 1",
            (inquiry_id, supplier, submitted_at, submitted_at, record_id),
        ).fetchone()
        return row is not None


def ready_form_tasks() -> list[dict[str, Any]]:
    """功能：执行“ready form tasks”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        rows = connection.execute(
            f"SELECT {_TASK_COLUMNS} FROM wecom_form_tasks WHERE status = 'READY' ORDER BY inquiry_id, supplier"
        ).fetchall()
        return [_task(row) for row in rows]


def ready_form_task_for_resource(*, app_token: str, table_id: str) -> dict[str, Any] | None:
    """功能：执行“ready form task for resource”对应的既有处理步骤，不改变调用约定。

关键参数：app_token、table_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not app_token or not table_id:
        return None
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        row = connection.execute(
            f"SELECT {_TASK_COLUMNS} FROM wecom_form_tasks WHERE status = 'READY' AND copied_app_token = ? AND table_id = ?",
            (app_token, table_id),
        ).fetchone()
        return _task(row) if row else None


def enqueue_form_event(*, event_id: str, app_token: str, table_id: str, record_id: str, action: str, payload: dict[str, Any]) -> bool:
    """功能：执行“enqueue form event”对应的既有处理步骤，不改变调用约定。

关键参数：event_id、app_token、table_id、record_id、action、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not all((event_id, app_token, table_id, record_id, action)):
        raise ValueError("wecom_form_event_requires_identity_resource_record_and_action")
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        now = _time()
        cursor = connection.execute(
            "INSERT OR IGNORE INTO wecom_form_events "
            "(event_id, app_token, table_id, record_id, action, payload_json, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)",
            (event_id, app_token, table_id, record_id, action, json.dumps(payload, ensure_ascii=False, default=str), now, now),
        )
        return cursor.rowcount == 1


def recover_form_events(*, include_failed: bool = False) -> int:
    """功能：执行“recover form events”对应的既有处理步骤，不改变调用约定。

关键参数：include_failed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        statuses = ("PROCESSING", "FAILED") if include_failed else ("PROCESSING",)
        placeholders = ", ".join("?" for _ in statuses)
        cursor = connection.execute(
            f"UPDATE wecom_form_events SET status = 'PENDING', updated_at = ? WHERE status IN ({placeholders})",
            (_time(), *statuses),
        )
        return cursor.rowcount


def claim_form_event() -> dict[str, Any] | None:
    """功能：执行“claim form event”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        row = connection.execute(
            "SELECT event_id, app_token, table_id, record_id, action, payload_json, attempts "
            "FROM wecom_form_events WHERE status = 'PENDING' ORDER BY created_at, event_id LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        cursor = connection.execute(
            "UPDATE wecom_form_events SET status = 'PROCESSING', attempts = attempts + 1, updated_at = ? "
            "WHERE event_id = ? AND status = 'PENDING'",
            (_time(), str(row[0])),
        )
        if cursor.rowcount != 1:
            return None
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            payload = json.loads(str(row[5]))
        except json.JSONDecodeError:
            payload = {}
        return {
            "event_id": str(row[0]), "app_token": str(row[1]), "table_id": str(row[2]),
            "record_id": str(row[3]), "action": str(row[4]), "payload": payload if isinstance(payload, dict) else {},
            "attempts": int(row[6]) + 1,
        }


def mark_form_event_result(*, event_id: str, status: str, error: str = "") -> None:
    """功能：执行“mark form event result”对应的既有处理步骤，不改变调用约定。

关键参数：event_id、status、error；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if status not in {"PROCESSED", "IGNORED", "FAILED", "PENDING"}:
        raise ValueError("wecom_form_event_invalid_status")
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        connection.execute(
            "UPDATE wecom_form_events SET status = ?, last_error = ?, updated_at = ? WHERE event_id = ?",
            (status, str(error)[:500], _time(), event_id),
        )


def retryable_form_provision_inquiries() -> list[str]:
    """功能：执行“retryable form provision inquiries”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        rows = connection.execute(
            "SELECT DISTINCT inquiry_id FROM wecom_form_tasks "
            "WHERE status IN ('PENDING_CREATE', 'FAILED') ORDER BY updated_at, inquiry_id"
        ).fetchall()
        return [str(row[0]) for row in rows]


def form_tasks_for_inquiry(inquiry_id: str) -> list[dict[str, Any]]:
    """功能：执行“form tasks for inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        rows = connection.execute(
            f"SELECT {_TASK_COLUMNS} FROM wecom_form_tasks WHERE inquiry_id = ? ORDER BY supplier",
            (inquiry_id,),
        ).fetchall()
        return [_task(row) for row in rows]


def extend_form_deadline(*, inquiry_id: str, supplier: str, expected_deadline_at: str, deadline_at: str) -> bool:
    """功能：执行“extend form deadline”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、expected_deadline_at、deadline_at；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        cursor = connection.execute(
            "UPDATE wecom_form_tasks SET deadline_at = ?, updated_at = ? WHERE inquiry_id = ? AND supplier = ? AND status = 'READY' AND deadline_at = ?",
            (deadline_at, _time(), inquiry_id, supplier, expected_deadline_at),
        )
        return cursor.rowcount == 1


def prepare_form_close_tasks(inquiry_id: str) -> list[dict[str, Any]]:
    """功能：执行“prepare form close tasks”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        now = _time()
        tasks = connection.execute("SELECT inquiry_id, supplier FROM wecom_form_tasks WHERE inquiry_id = ? AND status = 'READY'", (inquiry_id,)).fetchall()
        for _, supplier in tasks:
            connection.execute("INSERT OR IGNORE INTO wecom_form_close_tasks (inquiry_id, supplier, status, created_at, updated_at) VALUES (?, ?, 'PENDING', ?, ?)", (inquiry_id, supplier, now, now))
        rows = connection.execute("SELECT inquiry_id, supplier, status, attempts, last_error FROM wecom_form_close_tasks WHERE inquiry_id = ? ORDER BY supplier", (inquiry_id,)).fetchall()
        return [{"inquiry_id": str(row[0]), "supplier": str(row[1]), "status": str(row[2]), "attempts": int(row[3]), "last_error": str(row[4])} for row in rows]


def mark_form_close_result(inquiry_id: str, supplier: str, *, closed: bool, error: str = "", max_attempts: int = 4) -> dict[str, Any]:
    """功能：执行“mark form close result”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、supplier、closed、error、max_attempts；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        row = connection.execute(
            "SELECT attempts FROM wecom_form_close_tasks WHERE inquiry_id = ? AND supplier = ?", (inquiry_id, supplier)
        ).fetchone()
        attempts = int(row[0]) + 1 if row else 0
        status = "CLOSED" if closed else "HUMAN_REQUIRED" if attempts >= max_attempts else "FAILED"
        connection.execute(
            "UPDATE wecom_form_close_tasks SET status = ?, attempts = ?, last_error = ?, updated_at = ? WHERE inquiry_id = ? AND supplier = ?",
            (status, attempts, error[:500], _time(), inquiry_id, supplier),
        )
        return {"status": status, "attempts": attempts, "last_error": error[:500]}


def pending_form_close_inquiries() -> list[str]:
    """功能：执行“pending form close inquiries”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        _schema(connection)
        rows = connection.execute("SELECT DISTINCT inquiry_id FROM wecom_form_close_tasks WHERE status IN ('PENDING', 'FAILED') ORDER BY updated_at").fetchall()
        return [str(row[0]) for row in rows]
