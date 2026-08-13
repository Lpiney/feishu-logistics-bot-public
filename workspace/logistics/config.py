"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from bitable_client import BitableClient, BitableTable
from feishu_client import FeishuClient


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
# 配置常量 DEFAULT_CONFIG_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
DEFAULT_CONFIG_PATH = WORKSPACE_ROOT / "data" / "runtime_config.json"
# 配置常量 CONFIG_ENV：值来自既有运行配置、官方接口约定或当前模块默认值。
CONFIG_ENV = "LOGISTICS_RUNTIME_CONFIG_PATH"
# 配置常量 WECOM_FORM_ENV_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
WECOM_FORM_ENV_PATH = "WECOM_FORM_ENV_PATH"
# 配置常量 _PLACEHOLDER_RE：匹配“从 ENV_NAME 读取”形式的配置占位符。
_PLACEHOLDER_RE = re.compile(r"^从\s+([A-Za-z0-9_]+)\s+读取$")


def _env_file_values() -> dict[str, str]:
    """功能：执行“ env file values”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：无。
"""
    values: dict[str, str] = {}
    try:
        lines = (WORKSPACE_ROOT / "secrets" / ".env").read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values


def _resolve_placeholders(value: Any, env: dict[str, str]) -> Any:
    """功能：执行“ resolve placeholders”对应的既有处理步骤，不改变调用约定。

关键参数：value、env；参数含义以现有调用方和类型标注为准。

可能的异常：无。
"""
    if isinstance(value, dict):
        return {key: _resolve_placeholders(item, env) for key, item in value.items()}
    if isinstance(value, list):
        return [_resolve_placeholders(item, env) for item in value]
    if not isinstance(value, str):
        return value
    match = _PLACEHOLDER_RE.match(value.strip())
    if not match:
        return value
    name = match.group(1)
    return os.environ.get(name) or env.get(name) or value


def _text(record: dict[str, Any], name: str) -> str:
    """功能：执行“ text”对应的既有处理步骤，不改变调用约定。

关键参数：record、name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    value = record.get("fields", {}).get(name, "")
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    return "" if value is None else str(value)


def _enabled(value: str) -> bool:
    """功能：执行“ enabled”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return str(value or "").strip().lower() in {"是", "yes", "true", "1", "启用", "enabled"}


def _aliases(value: str) -> list[str]:
    """功能：执行“ aliases”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return [part.strip() for part in re.split(r"[\n,，、/|;；]+", str(value or "")) if part.strip()]


def _chat_mode(chat: dict[str, Any]) -> str:
    """功能：执行“ chat mode”对应的既有处理步骤，不改变调用约定。

关键参数：chat；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    mode = str(chat.get("chat_mode") or "").strip().lower()
    message_type = str(chat.get("group_message_type") or "").strip().lower()
    if mode == "topic" or (mode == "group" and message_type == "topic"):
        return "话题式"
    if mode == "group" and message_type in {"", "chat", "normal"}:
        return "对话式"
    return ""


def _supplier_im(value: str) -> str:
    """功能：执行“ supplier im”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return "企业微信" if str(value or "").strip() == "企业微信" else "飞书"


def _required_fields(table: dict[str, Any]) -> list[Any]:
    """功能：执行“ required fields”对应的既有处理步骤，不改变调用约定。

关键参数：table；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    values = table.get("required_fields", [])
    if not isinstance(values, list):
        return []
    return [
        item if isinstance(item, dict) else str(item)
        for item in values
        if (isinstance(item, dict) and str(item.get("field_name") or "").strip())
        or (not isinstance(item, dict) and str(item).strip())
    ]


def _wecom_form_env_path() -> Path:
    """功能：执行“ wecom form env path”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    configured = os.environ.get(WECOM_FORM_ENV_PATH, "").strip()
    return Path(configured) if configured else WORKSPACE_ROOT.parent / "wecom-form.env"


def _wecom_template_token() -> str:
    """功能：执行“ wecom template token”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    token = os.environ.get("WECOM_FORM_TEMPLATE_APP_TOKEN", "").strip()
    if token:
        return token
    path = _wecom_form_env_path()
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        match = re.match(r"\s*(?:export\s+)?WECOM_FORM_TEMPLATE_APP_TOKEN\s*=\s*(.*?)\s*$", line)
        if not match:
            continue
        value = match.group(1).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        return value.strip()
    return ""


def _load_dynamic_groups(config: dict[str, Any], *, reconcile_group_modes: bool = True) -> dict[str, Any]:
    """功能：执行“ load dynamic groups”对应的既有处理步骤，不改变调用约定。

关键参数：config、reconcile_group_modes；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    testing = config.get("testing", {})
    if isinstance(testing, dict) and testing.get("disable_dynamic_group_config"):
        result = dict(config)
        result["group_config_status"] = {"source": "static-test-config"}
        return result
    bitable = config.get("bitable", {})
    table = bitable.get("group_config_table", {}) if isinstance(bitable, dict) else {}
    app_token = str(table.get("app_token") or bitable.get("app_token") or "") if isinstance(table, dict) else ""
    table_id = str(table.get("table_id") or "") if isinstance(table, dict) else ""
    result = dict(config)
    result["groups"] = {"internal": "", "internals": [], "suppliers": {}}
    result["supplier_aliases"], result["carrier_aliases"], result["supplier_directory"] = {}, {}, {}
    if not app_token or not table_id:
        result["group_config_status"] = {"source": "unavailable", "error": "missing group_config_table configuration"}
        return result
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        feishu = FeishuClient()
        client = BitableClient(feishu, BitableTable(
            app_token, table_id, str(table.get("table_name") or ""), _required_fields(table),
        ))
        if reconcile_group_modes:
            client.ensure_fields()
        records = client.list_records(page_size=500)
        mode_cache: dict[str, str] = {}
        for record in records:
            chat_id = _text(record, "群ID").strip()
            if not chat_id.startswith("oc_"):
                continue
            if chat_id not in mode_cache:
                mode_cache[chat_id] = _chat_mode(feishu.get_chat(chat_id))
            mode = mode_cache[chat_id]
            if reconcile_group_modes and mode and _text(record, "群聊模式").strip() != mode:
                client.update_record(str(record.get("record_id") or ""), {"群聊模式": mode})
                record.setdefault("fields", {})["群聊模式"] = mode
    except Exception as exc:
        result["group_config_status"] = {"source": "unavailable", "error": str(exc)[:500]}
        return result
    suppliers: dict[str, str] = {}
    supplier_modes: dict[str, str] = {}
    supplier_aliases: dict[str, str] = {}
    carrier_aliases: dict[str, str] = {}
    supplier_directory: dict[str, dict[str, Any]] = {}
    internal_groups: list[str] = []
    for record in records:
        if not _enabled(_text(record, "是否启用")):
            continue
        chat_id, group_type = _text(record, "群ID").strip(), _text(record, "群类型").strip()
        supplier = _text(record, "供应商名称").strip()
        if group_type == "供应商群" and supplier and supplier != "空":
            supplier_directory[supplier] = {
                "im": _supplier_im(_text(record, "IM")),
                "aliases": _aliases(_text(record, "供应商别名")),
                "has_feishu_chat": chat_id.startswith("oc_"),
            }
        if not chat_id.startswith("oc_"):
            continue
        if group_type == "内部群":
            if chat_id not in internal_groups:
                internal_groups.append(chat_id)
            continue
        if group_type != "供应商群":
            continue
        if not supplier or supplier == "空":
            continue
        suppliers[supplier] = chat_id
        supplier_aliases[supplier] = supplier
        for alias in _aliases(_text(record, "供应商别名")):
            supplier_aliases[alias] = supplier
        carrier = _text(record, "物流公司名称").strip() or supplier
        carrier_aliases[carrier] = carrier
        for alias in _aliases(_text(record, "物流公司别名")):
            carrier_aliases[alias] = carrier
        mode = _text(record, "群聊模式").strip()
        if mode:
            supplier_modes[supplier] = mode
    result["groups"] = {"internal": internal_groups[0] if internal_groups else "", "internals": internal_groups, "suppliers": suppliers, "supplier_chat_modes": supplier_modes}
    result["supplier_aliases"], result["carrier_aliases"], result["supplier_directory"] = supplier_aliases, carrier_aliases, supplier_directory
    result["group_config_status"] = {"source": "bitable", "table_id": table_id, "internal_group_count": len(internal_groups), "supplier_count": len(suppliers), "supplier_directory_count": len(supplier_directory)}
    return result


def load_runtime_config() -> dict[str, Any]:
    """功能：执行“load runtime config”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    path = Path(os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG_PATH)
    config = json.loads(path.read_text(encoding="utf-8"))
    config = _resolve_placeholders(config, _env_file_values())
    form = dict(config.get("wecom_form") or {})
    token = _wecom_template_token()
    if token:
        form["template_app_token"] = token
    if form:
        config["wecom_form"] = form
    return _load_dynamic_groups(config)


def load_runtime_config_for_health() -> dict[str, Any]:
    """功能：执行“load runtime config for health”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    path = Path(os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG_PATH)
    config = json.loads(path.read_text(encoding="utf-8"))
    config = _resolve_placeholders(config, _env_file_values())
    form = dict(config.get("wecom_form") or {})
    if _wecom_template_token():
        form["template_app_token"] = "configured"
    if form:
        config["wecom_form"] = form
    return _load_dynamic_groups(config, reconcile_group_modes=False)


def config_readiness_report() -> dict[str, Any]:
    """功能：执行“config readiness report”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：配置文件不可读时返回失败信息，不抛出异常。
"""
    import sqlite3 as _sqlite3
    from .shadow_sqlite import shadow_sqlite_path

    report: dict[str, Any] = {"ok": True, "python": {"version": ".".join(map(str, sys.version_info[:3]))}}
    report["python"]["meets_minimum"] = sys.version_info >= (3, 11)
    path = Path(os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG_PATH)
    report["config_path"] = str(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "python": report["python"], "config_path": str(path), "error": f"config_unreadable: {exc}"}
    env = _env_file_values()
    resolved, missing = [], []
    for item in raw.values():
        _collect_placeholders(item, os.environ, env, resolved, missing)
    report["placeholders"] = {"resolved": sorted(resolved), "missing": sorted(missing)}
    try:
        ledger_path = Path(shadow_sqlite_path())
        with _sqlite3.connect(str(ledger_path), timeout=1) as connection:
            connection.execute("SELECT COUNT(*) FROM technical_records").fetchone()
        report["sqlite"] = {"path": str(ledger_path), "writable": True}
    except Exception as exc:
        report["sqlite"] = {"path": str(ledger_path) if "ledger_path" in dir() else str(shadow_sqlite_path()), "writable": False, "error": str(exc)[:300]}
    feishu_env = {str(key): bool(os.environ.get(key) or env.get(key)) for key in ("FEISHU_APP_ID", "FEISHU_APP_SECRET")}
    report["credentials"] = {"feishu": feishu_env}
    if report["placeholders"]["missing"] or not report["sqlite"]["writable"] or not all(feishu_env.values()):
        report["ok"] = False
    return report


def _collect_placeholders(value: Any, os_env: dict[str, str], file_env: dict[str, str], resolved: list[str], missing: list[str]) -> None:
    """功能：执行“collect placeholders”对应的既有处理步骤，不改变调用约定。

关键参数：value、os_env、file_env、resolved、missing；参数含义以现有调用方和类型标注为准。

可能的异常：无。
"""
    if isinstance(value, dict):
        for item in value.values():
            _collect_placeholders(item, os_env, file_env, resolved, missing)
        return
    if isinstance(value, list):
        for item in value:
            _collect_placeholders(item, os_env, file_env, resolved, missing)
        return
    if not isinstance(value, str):
        return
    match = _PLACEHOLDER_RE.match(value.strip())
    if not match:
        return
    name = match.group(1)
    if os_env.get(name) or file_env.get(name):
        if name not in resolved:
            resolved.append(name)
    elif name not in missing:
        missing.append(name)
