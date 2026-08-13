"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .shadow_sqlite import audit_events_for_inquiry, delete_audit_events, record_event


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]


def audit_log_directory() -> Path:
    """功能：执行“audit log directory”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return Path(os.environ.get("LOGISTICS_AUDIT_LOG_DIR") or WORKSPACE_ROOT / "data" / "logs")


def _safe(value: Any) -> Any:
    """功能：执行“ safe”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def _path(inquiry_id: str) -> Path:
    """功能：执行“ path”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return audit_log_directory() / f"{inquiry_id}.json"


def _load(path: Path, inquiry_id: str) -> dict[str, Any]:
    """功能：执行“ load”对应的既有处理步骤，不改变调用约定。

关键参数：path、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not path.exists():
        return {"schema_version": 1, "inquiry_id": inquiry_id, "events": []}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) and isinstance(value.get("events"), list) else {"schema_version": 1, "inquiry_id": inquiry_id, "events": []}
    except (OSError, json.JSONDecodeError):
        return {"schema_version": 1, "inquiry_id": inquiry_id, "events": []}


def append_event(inquiry_id: str, *, event_key: str, operation: str, actor: str, raw_text: str = "", analysis: Any = None, result: Any = None, context: dict[str, Any] | None = None) -> None:
    """功能：执行“append event”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、event_key、operation、actor、raw_text、analysis、result、context；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not inquiry_id:
        return
    event = {"event_key": event_key, "timestamp": datetime.now(timezone.utc).astimezone().isoformat(), "operation": operation, "actor": actor, "raw_text": raw_text, "analysis": _safe(analysis), "result": _safe(result), "context": _safe(context or {})}
    record_event(inquiry_id, **event)


def pending_key(chat_id: str, topic_id: str) -> str:
    """功能：执行“pending key”对应的既有处理步骤，不改变调用约定。

关键参数：chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return hashlib.sha256(f"{chat_id}:{topic_id}".encode()).hexdigest()[:16]


def append_pending_event(chat_id: str, topic_id: str, **event: Any) -> None:
    """功能：执行“append pending event”对应的既有处理步骤，不改变调用约定。

关键参数：chat_id、topic_id、**event；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    append_event(f"_pending_{pending_key(chat_id, topic_id)}", context={"chat_id": chat_id, "topic_id": topic_id, **(event.pop("context", {}) or {})}, **event)


def promote_pending_events(inquiry_id: str, chat_id: str, topic_id: str) -> None:
    """功能：执行“promote pending events”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    pending_id = f"_pending_{pending_key(chat_id, topic_id)}"
    for item in audit_events_for_inquiry(pending_id):
        promoted_key = f"promoted:{pending_id}:{item.get('event_key') or ''}"
        append_event(inquiry_id, event_key=promoted_key, operation=str(item.get("operation") or ""), actor=str(item.get("actor") or ""), raw_text=str(item.get("raw_text") or ""), analysis=item.get("analysis"), result=item.get("result"), context=item.get("context") if isinstance(item.get("context"), dict) else {})
    delete_audit_events(pending_id)
