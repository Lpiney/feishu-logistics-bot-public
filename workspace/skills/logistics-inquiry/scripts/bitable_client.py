#!/usr/bin/env python3
"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib import parse

from feishu_client import FeishuClient


# ==================== 数据契约 ====================
@dataclass
class BitableTable:
    """一张飞书多维表格的定位信息。

    ``required_fields`` 只描述运行所需字段；是否允许补字段由上层运维命令决定。
    """
    app_token: str
    table_id: str
    table_name: str = ""
    required_fields: list[Any] | None = None


# ==================== 表格客户端 ====================
class BitableClient:
    """飞书多维表格 HTTP 客户端。

    依赖：已配置的 ``FeishuClient`` 和 ``BitableTable``。
    副作用：创建、更新、删除或补字段方法会修改飞书表；读取方法不做本地缓存。
    """
    def __init__(self, feishu: FeishuClient, table: BitableTable) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、feishu、table；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.feishu = feishu
        self.table = table

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        """功能：执行“ request”对应的既有处理步骤，不改变调用约定。

关键参数：self、method、path、body；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.feishu.ensure_token()
        payload = self.feishu._request(method, path, body)
        return payload.get("data", payload)

    def _serialize_value(self, value: Any) -> Any:
        """功能：执行“ serialize value”对应的既有处理步骤，不改变调用约定。

关键参数：self、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if value is None:
            return ""
        if isinstance(value, bool):
            return value
        # 数字列要求 JSON 数字；转成字符串会导致飞书数字字段拒绝写入。
        if isinstance(value, (int, float)):
            return value
        if isinstance(value, str):
            return value
        if isinstance(value, (dict, list, tuple)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    def _serialize_fields(self, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“ serialize fields”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return {key: self._serialize_value(value) for key, value in fields.items()}

    def list_fields(self) -> list[dict[str, Any]]:
        """功能：执行“list fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        data = self._request(
            "GET",
            f"/bitable/v1/apps/{self.table.app_token}/tables/{self.table.table_id}/fields?page_size=500",
        )
        return data.get("items", [])

    def ensure_fields(self) -> None:
        """功能：执行“ensure fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        existing = {item.get("field_name") for item in self.list_fields()}
        for required in self.table.required_fields or []:
            if isinstance(required, dict):
                field_name = str(required.get("field_name") or "").strip()
                payload = dict(required)
            else:
                field_name = str(required or "").strip()
                payload = {"field_name": field_name, "type": 1}
            if not field_name:
                continue
            if field_name in existing:
                continue
            self._request(
                "POST",
                f"/bitable/v1/apps/{self.table.app_token}/tables/{self.table.table_id}/fields",
                payload,
            )

    def list_records(self, page_size: int = 100, filter_expr: str | None = None) -> list[dict[str, Any]]:
        """功能：执行“list records”对应的既有处理步骤，不改变调用约定。

关键参数：self、page_size、filter_expr；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        query: dict[str, Any] = {"page_size": page_size}
        if filter_expr:
            query["filter"] = filter_expr
        records: list[dict[str, Any]] = []
        page_token = ""
        while True:
            if page_token:
                query["page_token"] = page_token
            data = self._request(
                "GET",
                f"/bitable/v1/apps/{self.table.app_token}/tables/{self.table.table_id}/records?"
                + parse.urlencode(query),
            )
            items = data.get("items")
            if isinstance(items, list):
                records.extend(items)
            if not data.get("has_more"):
                return records
            page_token = data.get("page_token", "")
            if not page_token:
                return records

    def find_one_by_field(self, field_name: str, value: str) -> dict[str, Any] | None:
        """功能：执行“find one by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、field_name、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        escaped = str(value).replace('"', '\\"')
        filter_expr = f'CurrentValue.[{field_name}] = "{escaped}"'
        items = self.list_records(page_size=1, filter_expr=filter_expr)
        return items[0] if items else None

    def create_record(self, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        data = self._request(
            "POST",
            f"/bitable/v1/apps/{self.table.app_token}/tables/{self.table.table_id}/records",
            {"fields": self._serialize_fields(fields)},
        )
        return data.get("record", data)

    def update_record(self, record_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“update record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        data = self._request(
            "PUT",
            f"/bitable/v1/apps/{self.table.app_token}/tables/{self.table.table_id}/records/{record_id}",
            {"fields": self._serialize_fields(fields)},
        )
        return data.get("record", data)

    def delete_record(self, record_id: str) -> dict[str, Any]:
        """功能：执行“delete record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        data = self._request(
            "DELETE",
            f"/bitable/v1/apps/{self.table.app_token}/tables/{self.table.table_id}/records/{record_id}",
        )
        return data

    def upsert_by_field(self, field_name: str, value: str, fields: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“upsert by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、field_name、value、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        existing = self.find_one_by_field(field_name, value)
        if existing:
            return self.update_record(existing["record_id"], fields)
        return self.create_record(fields)
