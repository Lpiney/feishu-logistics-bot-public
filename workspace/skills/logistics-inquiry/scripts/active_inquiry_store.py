"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from logistics.shadow_sqlite import shadow_sqlite_path


# ==================== 路径与时间常量 ====================
# 默认路径仅用于兼容旧调用；生产状态统一落在共享 Logistics SQLite 数据库。
# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
# 配置常量 DEFAULT_DATA_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
DEFAULT_DATA_PATH = WORKSPACE_ROOT / "data" / "active_inquiries.json"
# 配置常量 DATA_PATH_ENV：值来自既有运行配置、官方接口约定或当前模块默认值。
DATA_PATH_ENV = "LOGISTICS_ACTIVE_INQUIRY_DATA_PATH"
# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")


def active_inquiry_data_path() -> Path:
    """功能：执行“active inquiry data path”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    configured = os.getenv(DATA_PATH_ENV, "").strip()
    return Path(configured).expanduser() if configured else DEFAULT_DATA_PATH


def _now() -> str:
    """功能：执行“ now”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(TZ).isoformat()


class ActiveInquiryStore:
    """活动询价的 SQLite 状态仓库。

    功能：读写每张询价的待回答问题和本地状态。
    依赖：共享 Logistics SQLite；测试可传入隔离路径。
    副作用：写方法会在事务内更新对应询价，不能把该状态当作飞书业务事实。
    """

    def __init__(self, path: Path | None = None) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        requested = path or active_inquiry_data_path()
        self.path = shadow_sqlite_path() if requested == DEFAULT_DATA_PATH else requested.with_suffix(".sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute("SELECT 1")

    @staticmethod
    def _empty() -> dict[str, Any]:
        """功能：执行“ empty”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return {"orders": {}}

    def _read(self) -> dict[str, Any]:
        """功能：执行“ read”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        with self._connection() as connection:
            return self._read_connection(connection)

    def _write(self, payload: dict[str, Any]) -> None:
        """功能：执行“ write”对应的既有处理步骤，不改变调用约定。

关键参数：self、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        with self._connection() as connection:
            self._write_connection(connection, payload)

    def _connection(self) -> sqlite3.Connection:
        """功能：执行“ connection”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        connection = sqlite3.connect(self.path, timeout=5)
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("CREATE TABLE IF NOT EXISTS active_inquiries (inquiry_id TEXT PRIMARY KEY, state_json TEXT NOT NULL, updated_at TEXT NOT NULL)")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS workflow_projection_tasks ("
            "inquiry_id TEXT NOT NULL, revision INTEGER NOT NULL, workflow_json TEXT NOT NULL, "
            "status TEXT NOT NULL DEFAULT 'PENDING', attempts INTEGER NOT NULL DEFAULT 0, "
            "last_error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, "
            "PRIMARY KEY (inquiry_id, revision))"
        )
        return connection

    @staticmethod
    def _read_connection(connection: sqlite3.Connection) -> dict[str, Any]:
        """功能：执行“ read connection”对应的既有处理步骤，不改变调用约定。

关键参数：connection；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        orders: dict[str, Any] = {}
        for order_id, state_json in connection.execute("SELECT inquiry_id, state_json FROM active_inquiries"):
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                state = json.loads(str(state_json))
            except json.JSONDecodeError:
                continue
            if isinstance(state, dict):
                orders[str(order_id)] = state
        return {"orders": orders}

    @staticmethod
    def _write_connection(connection: sqlite3.Connection, payload: dict[str, Any]) -> None:
        """功能：执行“ write connection”对应的既有处理步骤，不改变调用约定。

关键参数：connection、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        orders = payload.get("orders", {}) if isinstance(payload, dict) else {}
        if not isinstance(orders, dict):
            raise RuntimeError("invalid active inquiry state")
        connection.execute("DELETE FROM active_inquiries")
        connection.executemany(
            "INSERT INTO active_inquiries (inquiry_id, state_json, updated_at) VALUES (?, ?, ?)",
            [(str(order_id), json.dumps(order, ensure_ascii=False, separators=(",", ":")), str(order.get("updated_at") or _now())) for order_id, order in orders.items() if isinstance(order, dict)],
        )

    def _mutate(self, operation: Callable[[dict[str, Any]], Any], finalize: Callable[[sqlite3.Connection, Any], None] | None = None) -> Any:
        """功能：执行“ mutate”对应的既有处理步骤，不改变调用约定。

关键参数：self、operation；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            payload = self._read_connection(connection)
            result = operation(payload)
            self._write_connection(connection, payload)
            if finalize is not None:
                finalize(connection, result)
            return result

    @staticmethod
    def _question_id(order_id: str, message_id: str, text: str) -> str:
        """功能：执行“ question id”对应的既有处理步骤，不改变调用约定。

关键参数：order_id、message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        digest = hashlib.sha256(f"{order_id}\n{message_id}\n{text}".encode("utf-8")).hexdigest()[:16]
        return f"q-{digest}"

    @staticmethod
    def _ensure_order(payload: dict[str, Any], order_id: str, internal_chat_id: str = "", internal_topic_id: str = "") -> dict[str, Any]:
        """功能：执行“ ensure order”对应的既有处理步骤，不改变调用约定。

关键参数：payload、order_id、internal_chat_id、internal_topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        orders = payload["orders"]
        timestamp = _now()
        order = orders.get(order_id)
        if not isinstance(order, dict):
            order = {
                "order_id": order_id,
                "status": "active",
                "internal_chat_id": internal_chat_id,
                "internal_topic_id": internal_topic_id,
                "created_at": timestamp,
                "updated_at": timestamp,
                "closed_at": None,
                "questions": [],
                "context_version": 1,
                "facts": {},
                "bindings": {},
                "channels": {"internal": {"events": []}, "suppliers": {}},
                "bridges": {},
                "speech_audit": [],
                "speech_intents": [],
            }
            orders[order_id] = order
        else:
            if internal_chat_id:
                order["internal_chat_id"] = internal_chat_id
            if internal_topic_id:
                order["internal_topic_id"] = internal_topic_id
            order.setdefault("questions", [])
            order.setdefault("context_version", 1)
            order.setdefault("facts", {})
            order.setdefault("bindings", {})
            order.setdefault("channels", {"internal": {"events": []}, "suppliers": {}})
            order.setdefault("bridges", {})
            order.setdefault("speech_audit", [])
            order.setdefault("speech_intents", [])
            order["updated_at"] = timestamp
        return order

    def ensure_inquiry(self, order_id: str, *, internal_chat_id: str = "", internal_topic_id: str = "") -> None:
        """功能：执行“ensure inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、internal_chat_id、internal_topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._mutate(lambda payload: self._ensure_order(payload, order_id, internal_chat_id, internal_topic_id))

    def set_bindings(self, order_id: str, bindings: dict[str, Any]) -> None:
        """功能：执行“set bindings”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、bindings；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> None:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            order["bindings"] = dict(bindings)
        self._mutate(operation)

    def refresh_context(self, order_id: str, *, facts: dict[str, Any], bindings: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
        """功能：执行“refresh context”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、facts、bindings、events；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            supplier_topics = bindings.get("supplier_topics", {}) if isinstance(bindings, dict) else {}
            channels = {"internal": {"events": []}, "suppliers": {}}
            bridges: dict[str, list[dict[str, Any]]] = {
                str(company): [dict(item) for item in items]
                for company, items in (order.get("bridges", {}) or {}).items()
                if isinstance(items, list)
            }
            internal = bindings.get("internal_topic", {}) if isinstance(bindings, dict) else {}
            internal_chat = str(internal.get("chat_id") or "")
            for company, meta in supplier_topics.items():
                channels["suppliers"][str(company)] = {"topic": dict(meta), "events": []}
                bridges.setdefault(str(company), [])
            for event in events[-24:]:
                chat_id = str(event.get("chat_id") or "")
                supplier = str(event.get("supplier") or "")
                if chat_id == internal_chat:
                    channels["internal"]["events"].append(event)
                elif supplier and supplier in channels["suppliers"]:
                    channels["suppliers"][supplier]["events"].append(event)
            order["facts"] = facts
            order["bindings"] = dict(bindings)
            order["channels"] = channels
            order["bridges"] = bridges
            order["context_version"] = int(order.get("context_version") or 0) + 1
            order["updated_at"] = _now()
            return dict(order)
        return self._mutate(operation)

    def context(self, order_id: str) -> dict[str, Any] | None:
        """功能：执行“context”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        payload = self._read()
        order = payload["orders"].get(order_id)
        return dict(order) if isinstance(order, dict) else None

    def all_active_contexts(self) -> dict[str, dict[str, Any]]:
        """功能：执行“all active contexts”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        payload = self._read()
        return {str(order_id): dict(order) for order_id, order in payload["orders"].items() if isinstance(order, dict) and order.get("status") == "active"}

    def initialize_workflow(self, order_id: str, suppliers: list[str]) -> dict[str, Any]:
        """创建询价时一次性持久化 Runtime 的业务状态基线。"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            order = self._ensure_order(payload, order_id)
            if isinstance(order.get("workflow"), dict):
                return dict(order["workflow"])
            order["workflow"] = {
                "state": "QUOTING",
                "revision": 1,
                "projected_revision": 0,
                "suppliers": {name: "PENDING" for name in suppliers if name},
                "last_event": "inquiry_created",
            }
            return dict(order["workflow"])
        def queue_initial(connection: sqlite3.Connection, workflow: dict[str, Any]) -> None:
            now = _now()
            connection.execute(
                "INSERT OR IGNORE INTO workflow_projection_tasks "
                "(inquiry_id, revision, workflow_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (order_id, int(workflow.get("revision") or 1), json.dumps(workflow, ensure_ascii=False, separators=(",", ":")), now, now),
            )
        return self._mutate(operation, queue_initial)

    def has_workflow(self, order_id: str) -> bool:
        order = (self.context(order_id) or {})
        return isinstance(order.get("workflow"), dict)

    def initialize_workflow_snapshot(self, order_id: str, *, state: str, suppliers: dict[str, str]) -> dict[str, Any]:
        """仅供一次性存量迁移：将当时飞书快照冻结为 SQLite 初始状态。"""
        if state not in {"QUOTING", "ALL_REPLIED", "ALL_CLOSED", "HUMAN_HANDOFF", "CANCELED"}:
            state = "QUOTING"
        normalized = {str(name): str(value) for name, value in suppliers.items() if name and value in {"PENDING", "REPLIED", "TIMEOUT", "CANCELED"}}
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            order = self._ensure_order(payload, order_id)
            if isinstance(order.get("workflow"), dict):
                return {"created": False, **dict(order["workflow"])}
            order["workflow"] = {"state": state, "revision": 1, "projected_revision": 0, "suppliers": normalized, "last_event": "legacy_snapshot_migrated", "events": [{"revision": 1, "event": "legacy_snapshot_migrated", "at": _now()}]}
            return {"created": True, **dict(order["workflow"])}
        def queue(connection: sqlite3.Connection, workflow: dict[str, Any]) -> None:
            if not workflow.get("created"):
                return
            now = _now()
            connection.execute("INSERT OR IGNORE INTO workflow_projection_tasks (inquiry_id, revision, workflow_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?)", (order_id, 1, json.dumps(workflow, ensure_ascii=False, separators=(",", ":")), now, now))
        return self._mutate(operation, queue)

    def workflow(self, order_id: str, *, suppliers: list[str] | None = None) -> dict[str, Any]:
        """读取或为历史询价建立一次仅本地的状态基线。"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            order = self._ensure_order(payload, order_id)
            workflow = order.get("workflow")
            if not isinstance(workflow, dict):
                workflow = {
                    "state": "QUOTING", "revision": 1, "projected_revision": 0,
                    "suppliers": {name: "PENDING" for name in suppliers or [] if name},
                    "last_event": "legacy_state_seeded",
                }
                order["workflow"] = workflow
            return dict(workflow)
        return self._mutate(operation)

    def transition_workflow(
        self, order_id: str, *, event: str, inquiry_state: str | None = None,
        supplier: str = "", supplier_state: str | None = None, suppliers: list[str] | None = None,
    ) -> dict[str, Any]:
        """原子校验并更新询价/供应商状态，拒绝非法状态回退。"""
        valid_inquiry = {
            "QUOTING": {"QUOTING", "ALL_REPLIED", "ALL_CLOSED", "HUMAN_HANDOFF", "CANCELED"},
            "ALL_REPLIED": {"ALL_REPLIED", "HUMAN_HANDOFF", "CANCELED"},
            "ALL_CLOSED": {"ALL_CLOSED", "HUMAN_HANDOFF", "CANCELED"},
            "HUMAN_HANDOFF": {"HUMAN_HANDOFF"},
            "CANCELED": {"CANCELED"},
        }
        valid_supplier = {
            "PENDING": {"PENDING", "REPLIED", "TIMEOUT", "CANCELED"},
            "REPLIED": {"REPLIED"}, "TIMEOUT": {"TIMEOUT"}, "CANCELED": {"CANCELED"},
        }
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            order = self._ensure_order(payload, order_id)
            workflow = order.get("workflow")
            if not isinstance(workflow, dict):
                workflow = {"state": "QUOTING", "revision": 1, "projected_revision": 0, "suppliers": {name: "PENDING" for name in suppliers or [] if name}, "last_event": "legacy_state_seeded"}
                order["workflow"] = workflow
            current = str(workflow.get("state") or "QUOTING")
            next_state = inquiry_state or current
            branches = workflow.setdefault("suppliers", {})
            for name in suppliers or []:
                if name:
                    branches.setdefault(name, "PENDING")
            if next_state not in valid_inquiry.get(current, set()):
                return {"ok": False, "reason": "invalid_inquiry_transition", "state": current, "requested": next_state}
            branch_changed = False
            if supplier and supplier_state:
                current_supplier = str(branches.get(supplier) or "PENDING")
                if supplier_state not in valid_supplier.get(current_supplier, set()):
                    return {"ok": False, "reason": "invalid_supplier_transition", "supplier": supplier, "state": current_supplier, "requested": supplier_state}
                branch_changed = supplier_state != current_supplier
                if branch_changed:
                    branches[supplier] = supplier_state
            changed = next_state != current or branch_changed
            workflow["state"] = next_state
            workflow["last_event"] = event
            if changed:
                workflow["revision"] = int(workflow.get("revision") or 0) + 1
                workflow.setdefault("events", []).append({"revision": workflow["revision"], "event": event, "at": _now()})
                workflow["events"] = workflow["events"][-50:]
            order["updated_at"] = _now()
            return {"ok": True, "changed": changed, **dict(workflow)}
        def queue_transition(connection: sqlite3.Connection, result: dict[str, Any]) -> None:
            if result.get("ok") and result.get("changed"):
                now = _now()
                connection.execute(
                    "INSERT OR IGNORE INTO workflow_projection_tasks "
                    "(inquiry_id, revision, workflow_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (order_id, int(result["revision"]), json.dumps(result, ensure_ascii=False, separators=(",", ":")), now, now),
                )
        return self._mutate(operation, queue_transition)

    def pending_workflow_projections(self, order_id: str = "") -> list[dict[str, Any]]:
        """返回尚未投影的状态版本，按单询价 revision 顺序消费。"""
        query = "SELECT inquiry_id, revision, workflow_json, status, attempts, last_error FROM workflow_projection_tasks WHERE status IN ('PENDING', 'FAILED')"
        values: tuple[Any, ...] = ()
        if order_id:
            query += " AND inquiry_id = ?"
            values = (order_id,)
        query += " ORDER BY inquiry_id, revision"
        with self._connection() as connection:
            rows = connection.execute(query, values).fetchall()
        return [
            {"inquiry_id": str(row[0]), "revision": int(row[1]), "workflow": json.loads(str(row[2])), "status": str(row[3]), "attempts": int(row[4]), "last_error": str(row[5])}
            for row in rows
        ]

    def complete_workflow_projection(self, order_id: str, revision: int) -> bool:
        """仅接受本地下一版本的成功投影，防止旧快照覆盖新状态。"""
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT state_json FROM active_inquiries WHERE inquiry_id = ?", (order_id,)).fetchone()
            if not row:
                return False
            state = json.loads(str(row[0]))
            workflow = state.get("workflow", {}) if isinstance(state, dict) else {}
            expected = int(workflow.get("projected_revision") or 0) + 1
            if int(revision) != expected:
                return False
            workflow["projected_revision"] = int(revision)
            state["workflow"] = workflow
            connection.execute("UPDATE active_inquiries SET state_json = ?, updated_at = ? WHERE inquiry_id = ?", (json.dumps(state, ensure_ascii=False, separators=(",", ":")), _now(), order_id))
            connection.execute("UPDATE workflow_projection_tasks SET status = 'PROJECTED', updated_at = ? WHERE inquiry_id = ? AND revision = ?", (_now(), order_id, int(revision)))
            return True

    def fail_workflow_projection(self, order_id: str, revision: int, error: str) -> None:
        with self._connection() as connection:
            connection.execute(
                "UPDATE workflow_projection_tasks SET status = 'FAILED', attempts = attempts + 1, last_error = ?, updated_at = ? "
                "WHERE inquiry_id = ? AND revision = ? AND status IN ('PENDING', 'FAILED')",
                (str(error)[:500], _now(), order_id, int(revision)),
            )

    def create_speech_audit(self, order_id: str, entry: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“create speech audit”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、entry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            audit = dict(entry)
            audit.setdefault("audit_id", hashlib.sha256(f"{order_id}\n{entry.get('context_version')}\n{entry.get('draft')}\n{_now()}".encode("utf-8")).hexdigest()[:20])
            audit.setdefault("created_at", _now())
            audit.setdefault("delivery_status", "approved")
            order["speech_audit"].append(audit)
            order["updated_at"] = _now()
            return dict(audit)
        return self._mutate(operation)

    def create_speech_intent(self, order_id: str, intent: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“create speech intent”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、intent；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            item = dict(intent)
            key = str(item.get("delivery_key") or "")
            if key:
                for existing in order["speech_intents"]:
                    if existing.get("delivery_key") == key:
                        return dict(existing)
            seed = "\n".join([order_id, key, str(item.get("purpose") or ""), str(item.get("source_message_id") or "")])
            item.setdefault("intent_id", "si-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:20])
            item.setdefault("status", "pending")
            item.setdefault("created_at", _now())
            item.setdefault("updated_at", item["created_at"])
            order["speech_intents"].append(item)
            order["updated_at"] = _now()
            return dict(item)
        return self._mutate(operation)

    def update_speech_intent(self, order_id: str, intent_id: str, **updates: Any) -> dict[str, Any]:
        """功能：执行“update speech intent”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、intent_id、**updates；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            for item in order["speech_intents"]:
                if item.get("intent_id") == intent_id:
                    item.update(updates)
                    item["updated_at"] = _now()
                    order["updated_at"] = _now()
                    return dict(item)
            raise KeyError(f"unknown speech intent: {intent_id}")
        return self._mutate(operation)

    def create_bridge(self, order_id: str, bridge: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“create bridge”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、bridge；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            item = dict(bridge)
            supplier = str(item.get("supplier") or "")
            if not supplier:
                raise ValueError("bridge supplier is required")
            key = str(item.get("delivery_key") or item.get("source_message_id") or "")
            bucket = order.setdefault("bridges", {}).setdefault(supplier, [])
            if key:
                for existing in bucket:
                    if existing.get("delivery_key") == key:
                        return dict(existing)
            seed = "\n".join([order_id, supplier, key, str(item.get("business_action") or "")])
            item.setdefault("bridge_id", "br-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:20])
            item.setdefault("status", "pending")
            item.setdefault("created_at", _now())
            bucket.append(item)
            order["updated_at"] = _now()
            return dict(item)
        return self._mutate(operation)

    def update_bridge(self, order_id: str, bridge_id: str, **updates: Any) -> dict[str, Any]:
        """功能：执行“update bridge”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、bridge_id、**updates；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            for bucket in order.get("bridges", {}).values():
                for item in bucket:
                    if item.get("bridge_id") == bridge_id:
                        item.update(updates)
                        item["updated_at"] = _now()
                        order["updated_at"] = _now()
                        return dict(item)
            raise KeyError(f"unknown bridge: {bridge_id}")
        return self._mutate(operation)

    def speech_audit(self, order_id: str, audit_id: str) -> dict[str, Any] | None:
        """功能：执行“speech audit”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、audit_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        order = self.context(order_id) or {}
        for item in order.get("speech_audit", []):
            if item.get("audit_id") == audit_id:
                return dict(item)
        return None

    def update_speech_delivery(self, order_id: str, audit_id: str, **updates: Any) -> dict[str, Any]:
        """功能：执行“update speech delivery”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、audit_id、**updates；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            for item in order["speech_audit"]:
                if item.get("audit_id") == audit_id:
                    item.update(updates)
                    item["updated_at"] = _now()
                    order["updated_at"] = _now()
                    return dict(item)
            raise KeyError(f"unknown speech audit: {audit_id}")
        return self._mutate(operation)

    def create_question(self, order_id: str, *, question_text: str, shipping_method: str = "", questioner_role: str, expected_responder_role: str, question_message_id: str, question_topic_id: str = "") -> dict[str, Any]:
        """功能：执行“create question”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、question_text、shipping_method、questioner_role、expected_responder_role、question_message_id、question_topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            for item in order["questions"]:
                if item.get("question_message_id") == question_message_id:
                    return dict(item)
            timestamp = _now()
            question = {
                "question_id": self._question_id(order_id, question_message_id, question_text),
                "question_text": question_text,
                "shipping_method": shipping_method,
                "questioner_role": questioner_role,
                "expected_responder_role": expected_responder_role,
                "question_message_id": question_message_id,
                "question_topic_id": question_topic_id,
                "answer_text": "",
                "answer_message_id": "",
                "answerer_role": "",
                "answer_confidence": "",
                "is_answered": False,
                "status": "awaiting_answer",
                "created_at": timestamp,
                "answered_at": None,
                "last_reminded_at": None,
                "next_reminder_at": (datetime.now(TZ) + timedelta(hours=24)).isoformat(),
                "reminder_count": 0,
            }
            order["questions"].append(question)
            order["updated_at"] = timestamp
            return dict(question)
        return self._mutate(operation)

    def open_questions(self, order_id: str, expected_responder_role: str) -> list[dict[str, Any]]:
        """功能：执行“open questions”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id、expected_responder_role；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        payload = self._read()
        order = payload["orders"].get(order_id, {})
        questions = order.get("questions", []) if isinstance(order, dict) else []
        return [dict(item) for item in questions if item.get("expected_responder_role") == expected_responder_role and item.get("status") == "awaiting_answer"]

    def answer_question(self, question_id: str, *, answer_text: str, answer_message_id: str, responder_role: str, confidence: str) -> dict[str, Any]:
        """功能：执行“answer question”对应的既有处理步骤，不改变调用约定。

关键参数：self、question_id、answer_text、answer_message_id、responder_role、confidence；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            for order in payload["orders"].values():
                if not isinstance(order, dict):
                    continue
                for item in order.get("questions", []):
                    if item.get("answer_message_id") == answer_message_id:
                        return dict(item)
                    if item.get("question_id") != question_id:
                        continue
                    if item.get("status") != "awaiting_answer":
                        return dict(item)
                    timestamp = _now()
                    item.update({
                        "answer_text": answer_text,
                        "answer_message_id": answer_message_id,
                        "answerer_role": responder_role,
                        "answer_confidence": confidence,
                        "is_answered": True,
                        "status": "answered_internal",
                        "answered_at": timestamp,
                    })
                    order["updated_at"] = timestamp
                    return dict(item)
            raise KeyError(f"unknown question_id: {question_id}")
        return self._mutate(operation)

    def answered_question_for_message(self, answer_message_id: str) -> dict[str, Any] | None:
        """功能：执行“answered question for message”对应的既有处理步骤，不改变调用约定。

关键参数：self、answer_message_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        payload = self._read()
        for order in payload["orders"].values():
            if not isinstance(order, dict):
                continue
            for item in order.get("questions", []):
                if item.get("answer_message_id") == answer_message_id and item.get("status") in {"answered_internal", "delivery_pending", "delivered_to_supplier"}:
                    return dict(item)
        return None

    def update_question_delivery(self, question_id: str, *, status: str, bridge_id: str = "", delivery_message_id: str = "") -> dict[str, Any]:
        """功能：执行“update question delivery”对应的既有处理步骤，不改变调用约定。

关键参数：self、question_id、status、bridge_id、delivery_message_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if status not in {"delivery_pending", "delivered_to_supplier"}:
            raise ValueError("invalid question delivery status")
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            for order in payload["orders"].values():
                if not isinstance(order, dict):
                    continue
                for item in order.get("questions", []):
                    if item.get("question_id") != question_id:
                        continue
                    item["status"] = status
                    if bridge_id:
                        item["bridge_id"] = bridge_id
                    if delivery_message_id:
                        item["delivery_message_id"] = delivery_message_id
                    item["updated_at"] = _now()
                    order["updated_at"] = _now()
                    return dict(item)
            raise KeyError(f"unknown question_id: {question_id}")
        return self._mutate(operation)

    def mark_question_reminded(self, question_id: str, *, reminded_at: datetime | None = None) -> dict[str, Any]:
        """功能：执行“mark question reminded”对应的既有处理步骤，不改变调用约定。

关键参数：self、question_id、reminded_at；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        moment = reminded_at.astimezone(TZ) if reminded_at else datetime.now(TZ)
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            for order in payload["orders"].values():
                if not isinstance(order, dict):
                    continue
                for item in order.get("questions", []):
                    if item.get("question_id") != question_id:
                        continue
                    if item.get("status") != "awaiting_answer":
                        return dict(item)
                    item["last_reminded_at"] = moment.isoformat()
                    item["next_reminder_at"] = (moment + timedelta(hours=24)).isoformat()
                    item["reminder_count"] = int(item.get("reminder_count") or 0) + 1
                    order["updated_at"] = moment.isoformat()
                    return dict(item)
            raise KeyError(f"unknown question_id: {question_id}")
        return self._mutate(operation)

    def delete_inquiry(self, order_id: str) -> dict[str, int]:
        """功能：执行“delete inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, int]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = payload["orders"].get(order_id)
            if not isinstance(order, dict):
                return {"deleted": 0, "total_questions": 0, "unanswered_questions": 0}
            questions = order.get("questions", [])
            result = {
                "deleted": 1,
                "total_questions": len(questions),
                "unanswered_questions": sum(1 for item in questions if item.get("status") == "awaiting_answer"),
            }
            del payload["orders"][order_id]
            return result
        return self._mutate(operation)

    def cancel_inquiry(self, order_id: str) -> dict[str, Any]:
        """功能：执行“cancel inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        def operation(payload: dict[str, Any]) -> dict[str, Any]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            order = self._ensure_order(payload, order_id)
            timestamp = _now()
            if order.get("status") == "cancelled":
                return {"cancelled": False, "already_cancelled": True}
            order["status"] = "cancelled"
            order["closed_at"] = timestamp
            for question in order.get("questions", []):
                if isinstance(question, dict) and question.get("status") == "awaiting_answer":
                    question["status"] = "cancelled"
                    question["updated_at"] = timestamp
            order["updated_at"] = timestamp
            return {"cancelled": True, "already_cancelled": False}
        return self._mutate(operation)

    def archive_all(self) -> dict[str, int]:
        """功能：执行“archive all”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        from logistics_runtime.lifecycle import InquiryLifecycle

        def operation(payload: dict[str, Any]) -> dict[str, int]:
            """功能：执行“operation”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            archived = 0
            cancelled_intents = 0
            for order_id, order in payload["orders"].items():
                if not isinstance(order, dict) or order.get("status") == "archived":
                    continue
                result = InquiryLifecycle.archive_order(order)
                cancelled_intents += sum(1 for old in order.get("speech_intents", []) if isinstance(old, dict) and old.get("status") in {"pending", "running"})
                payload["orders"][order_id] = result
                archived += 1
            return {"archived_orders": archived, "cancelled_intents": cancelled_intents}
        return self._mutate(operation)

    def summary(self, order_id: str) -> dict[str, int]:
        """功能：执行“summary”对应的既有处理步骤，不改变调用约定。

关键参数：self、order_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        payload = self._read()
        order = payload["orders"].get(order_id, {})
        questions = order.get("questions", []) if isinstance(order, dict) else []
        unanswered = sum(1 for item in questions if item.get("status") == "awaiting_answer")
        answered = sum(1 for item in questions if item.get("status") in {"answered", "answered_internal", "delivery_pending", "delivered_to_supplier"})
        return {"total_questions": len(questions), "unanswered_questions": unanswered, "answered_questions": answered}
