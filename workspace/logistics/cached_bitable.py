"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from .shadow_sqlite import _schema, shadow_sqlite_path


# 配置常量 REFRESH_SECONDS：值来自既有运行配置、官方接口约定或当前模块默认值。
REFRESH_SECONDS = 30


class CachedBitableClient:
    """Write-through Feishu table client with a 30-second SQLite read cache.

    Feishu remains authoritative.  A cache miss or expired snapshot is refreshed
    from Feishu before it is returned; Runtime writes update both destinations.
    """

    def __init__(self, remote: Any, cache_name: str, refresh_seconds: int = REFRESH_SECONDS) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、remote、cache_name、refresh_seconds；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.remote = remote
        self.cache_name = cache_name
        self.refresh_seconds = refresh_seconds
        self.feishu = remote.feishu
        self.table = remote.table

    def _connection(self) -> sqlite3.Connection:
        """功能：执行“ connection”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        path = shadow_sqlite_path(); path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=5)
        connection.execute("PRAGMA busy_timeout = 5000")
        _schema(connection)
        return connection

    def _fresh(self) -> bool:
        """功能：执行“ fresh”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            with self._connection() as connection:
                row = connection.execute("SELECT refreshed_at FROM bitable_index_state WHERE table_name = ?", (self.cache_name,)).fetchone()
            return bool(row and datetime.fromisoformat(str(row[0])) >= datetime.now().astimezone() - timedelta(seconds=self.refresh_seconds))
        except (OSError, ValueError, sqlite3.Error):
            return False

    def _cached_records(self) -> list[dict[str, Any]]:
        """功能：执行“ cached records”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        with self._connection() as connection:
            rows = connection.execute("SELECT record_id, fields_json FROM bitable_index_records WHERE table_name = ? ORDER BY record_id", (self.cache_name,)).fetchall()
        result: list[dict[str, Any]] = []
        for record_id, fields_json in rows:
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                fields = json.loads(str(fields_json))
            except json.JSONDecodeError:
                continue
            if isinstance(fields, dict):
                result.append({"record_id": str(record_id), "fields": fields})
        return result

    @staticmethod
    def _field_index_entries(fields: dict[str, Any]) -> list[tuple[str, str]]:
        """功能：执行“ field index entries”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return [
            (str(name), str(value))
            for name, value in fields.items()
            if value is not None and isinstance(value, (str, int, float, bool))
        ]

    def refresh(self) -> dict[str, int]:
        """功能：执行“refresh”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        records = self.remote.list_records(page_size=500)
        now = datetime.now().astimezone().isoformat()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM bitable_index_records WHERE table_name = ?", (self.cache_name,))
            connection.execute("DELETE FROM bitable_field_index WHERE table_name = ?", (self.cache_name,))
            connection.executemany(
                "INSERT INTO bitable_index_records (table_name, record_id, fields_json) VALUES (?, ?, ?)",
                [(self.cache_name, str(record.get("record_id") or ""), json.dumps(record.get("fields") or {}, ensure_ascii=False, separators=(",", ":"))) for record in records if record.get("record_id")],
            )
            connection.executemany(
                "INSERT OR IGNORE INTO bitable_field_index (table_name, field_name, field_value, record_id) VALUES (?, ?, ?, ?)",
                [
                    (self.cache_name, field_name, field_value, str(record.get("record_id") or ""))
                    for record in records if record.get("record_id") and isinstance(record.get("fields"), dict)
                    for field_name, field_value in self._field_index_entries(record["fields"])
                ],
            )
            connection.execute("INSERT OR REPLACE INTO bitable_index_state (table_name, refreshed_at) VALUES (?, ?)", (self.cache_name, now))
        return {"records": len(records)}

    def list_records(self, page_size: int = 100, filter_expr: str | None = None) -> list[dict[str, Any]]:
        """功能：执行“list records”对应的既有处理步骤，不改变调用约定。

关键参数：self、page_size、filter_expr；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if filter_expr:
            return self.remote.list_records(page_size=page_size, filter_expr=filter_expr)
        if not self._fresh():
            self.refresh()
        return self._cached_records()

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
        if not self._fresh():
            self.refresh()
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT r.record_id, r.fields_json FROM bitable_field_index i "
                "JOIN bitable_index_records r ON r.table_name = i.table_name AND r.record_id = i.record_id "
                "WHERE i.table_name = ? AND i.field_name = ? AND i.field_value = ? ORDER BY r.record_id",
                (self.cache_name, str(field_name), str(value)),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for record_id, fields_json in rows:
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                fields = json.loads(str(fields_json))
            except json.JSONDecodeError:
                continue
            if isinstance(fields, dict):
                result.append({"record_id": str(record_id), "fields": fields})
        return result

    def _upsert_cached(self, record: dict[str, Any]) -> None:
        """功能：执行“ upsert cached”对应的既有处理步骤，不改变调用约定。

关键参数：self、record；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        record_id = str(record.get("record_id") or "")
        fields = record.get("fields")
        if not record_id or not isinstance(fields, dict):
            return
        with self._connection() as connection:
            previous = connection.execute("SELECT fields_json FROM bitable_index_records WHERE table_name = ? AND record_id = ?", (self.cache_name, record_id)).fetchone()
            merged: dict[str, Any] = {}
            if previous:
                # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
                try: merged = json.loads(str(previous[0]))
                except json.JSONDecodeError: merged = {}
            merged.update(fields)
            connection.execute("INSERT OR REPLACE INTO bitable_index_records (table_name, record_id, fields_json) VALUES (?, ?, ?)", (self.cache_name, record_id, json.dumps(merged, ensure_ascii=False, separators=(",", ":"))))
            connection.execute("DELETE FROM bitable_field_index WHERE table_name = ? AND record_id = ?", (self.cache_name, record_id))
            connection.executemany(
                "INSERT OR IGNORE INTO bitable_field_index (table_name, field_name, field_value, record_id) VALUES (?, ?, ?, ?)",
                [(self.cache_name, field_name, field_value, record_id) for field_name, field_value in self._field_index_entries(merged)],
            )
            connection.execute("INSERT OR REPLACE INTO bitable_index_state (table_name, refreshed_at) VALUES (?, ?)", (self.cache_name, datetime.now().astimezone().isoformat()))

    def create_record(self, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        result = self.remote.create_record(fields); self._upsert_cached(result); return result

    def update_record(self, record_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“update record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        result = self.remote.update_record(record_id, fields)
        if not result.get("record_id"):
            result = {"record_id": record_id, "fields": fields}
        self._upsert_cached(result); return result

    def delete_record(self, record_id: str) -> dict[str, Any]:
        """功能：执行“delete record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        result = self.remote.delete_record(record_id)
        with self._connection() as connection:
            connection.execute("DELETE FROM bitable_index_records WHERE table_name = ? AND record_id = ?", (self.cache_name, record_id))
            connection.execute("DELETE FROM bitable_field_index WHERE table_name = ? AND record_id = ?", (self.cache_name, record_id))
        return result

    def upsert_by_field(self, field_name: str, value: str, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“upsert by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、field_name、value、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        existing = self.find_one_by_field(field_name, value)
        return self.update_record(str(existing["record_id"]), fields) if existing else self.create_record(fields)

    def list_fields(self) -> list[dict[str, Any]]:
        """功能：执行“list fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return self.remote.list_fields()

    def ensure_fields(self) -> None:
        """功能：执行“ensure fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.remote.ensure_fields()
