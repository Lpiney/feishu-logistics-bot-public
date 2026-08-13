"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from bitable_client import BitableClient, BitableTable
from feishu_client import FeishuClient

from .context import field_text


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
# 配置常量 CACHE_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
CACHE_PATH = WORKSPACE_ROOT / "data" / "admin_operators.json"
# 配置常量 SESSIONS_DIR：值来自既有运行配置、官方接口约定或当前模块默认值。
SESSIONS_DIR = Path.home() / ".openclaw" / "agents" / "main" / "sessions"


def _enabled(value: str) -> bool:
    """功能：执行“ enabled”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return value.strip().lower() in {"是", "yes", "true", "1", "启用", "enabled"}


def refresh_admin_cache(config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“refresh admin cache”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    bitable = config.get("bitable", {}) if isinstance(config.get("bitable"), dict) else {}
    table = bitable.get("operator_auth_table", {}) if isinstance(bitable.get("operator_auth_table"), dict) else {}
    app_token = str(table.get("app_token") or bitable.get("app_token") or "")
    table_id = str(table.get("table_id") or "")
    if not app_token or not table_id:
        raise ValueError("operator_auth_table_not_configured")
    client = BitableClient(FeishuClient(), BitableTable(app_token, table_id))
    admins = [{"open_id": field_text(record, "open_id"), "private_chat_id": field_text(record, "私聊ID"), "name": field_text(record, "名称")} for record in client.list_records(page_size=500) if _enabled(field_text(record, "是否启用")) and field_text(record, "open_id") and field_text(record, "私聊ID")]
    payload = {"version": 1, "refreshed_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(), "source": "operator_auth_table", "admins": admins}
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = CACHE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, CACHE_PATH)
    return {"path": str(CACHE_PATH), "admin_count": len(admins), "refreshed_at": payload["refreshed_at"]}


def cached_authorized(open_id: str) -> bool:
    """功能：执行“cached authorized”对应的既有处理步骤，不改变调用约定。

关键参数：open_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        payload = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    return any(str(item.get("open_id") or "") == open_id for item in payload.get("admins", []) if isinstance(item, dict))


def archive_and_reset_sessions(session_dir: Path = SESSIONS_DIR) -> dict[str, Any]:
    """功能：执行“archive and reset sessions”对应的既有处理步骤，不改变调用约定。

关键参数：session_dir；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not session_dir.exists():
        return {"ok": True, "archive_path": "", "archived_files": 0, "mapping_entries": 0}
    timestamp = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d-%H%M%S")
    archive = session_dir / "archive" / f"restart-{timestamp}"
    archive.mkdir(parents=True, exist_ok=False)
    mapping = session_dir / "sessions.json"
    entries = 0
    if mapping.exists():
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            data = json.loads(mapping.read_text(encoding="utf-8")); entries = len(data) if isinstance(data, dict) else 0
        except (OSError, ValueError, json.JSONDecodeError):
            pass
        shutil.copy2(mapping, archive / "sessions-before-reset.json")
    files = 0
    for item in session_dir.iterdir():
        if item.is_file() and item.name != "sessions.json":
            shutil.move(str(item), archive / item.name); files += 1
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=session_dir, delete=False) as handle:
        json.dump({}, handle, ensure_ascii=False, indent=2); handle.write("\n"); temporary = Path(handle.name)
    os.replace(temporary, mapping)
    return {"ok": True, "archive_path": str(archive), "archived_files": files, "mapping_entries": entries}


def restart_gateway(config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“restart gateway”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    maintenance = config.get("maintenance", {}) if isinstance(config.get("maintenance"), dict) else {}
    command = str(maintenance.get("openclaw_restart_command") or os.environ.get("OPENCLAW_RESTART_COMMAND") or "openclaw gateway restart").strip()
    completed = subprocess.run(command, shell=True, text=True, capture_output=True, timeout=60)
    return {"ok": completed.returncode == 0, "command": command, "returncode": completed.returncode, "stdout": completed.stdout[-1000:], "stderr": completed.stderr[-1000:]}
