"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any

from bitable_client import BitableClient, BitableTable
from feishu_client import FeishuClient

from .shadow_sqlite import SQLiteRuntimeLedger
from .cached_bitable import CachedBitableClient


def _table(config: dict[str, Any], name: str) -> BitableTable:
    """功能：执行“ table”对应的既有处理步骤，不改变调用约定。

关键参数：config、name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    bitable = config.get("bitable", {})
    if not isinstance(bitable, dict):
        raise ValueError("missing bitable configuration")
    table = bitable.get(name, {})
    if not isinstance(table, dict):
        raise ValueError(f"missing bitable.{name} configuration")
    return BitableTable(
        str(table.get("app_token") or bitable.get("app_token") or ""),
        str(table.get("table_id") or ""),
        str(table.get("table_name") or ""),
        [item if isinstance(item, dict) else str(item) for item in table.get("required_fields", []) if (isinstance(item, dict) and str(item.get("field_name") or "").strip()) or (not isinstance(item, dict) and str(item).strip())] if isinstance(table.get("required_fields", []), list) else [],
    )


def create_table_clients(config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“create table clients”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    feishu = FeishuClient()
    clients = {
        "main_table": CachedBitableClient(BitableClient(feishu, _table(config, "main_table")), "main_table"),
        "supplier_table": CachedBitableClient(BitableClient(feishu, _table(config, "supplier_table")), "supplier_table"),
        "runtime_ledger": SQLiteRuntimeLedger(),
    }
    bitable = config.get("bitable", {})
    if isinstance(bitable, dict) and isinstance(bitable.get("final_summary_table"), dict):
        clients["final_summary_table"] = BitableClient(feishu, _table(config, "final_summary_table"))
    return clients


def group_config_table_client(config: dict[str, Any]) -> BitableClient | None:
    """功能：执行“group config table client”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    bitable = config.get("bitable", {})
    if not isinstance(bitable, dict) or not isinstance(bitable.get("group_config_table"), dict):
        return None
    return BitableClient(FeishuClient(), _table(config, "group_config_table"))
