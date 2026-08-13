"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import time
from typing import Any

from feishu_client import FeishuApiError, FeishuClient


class WecomFormGateway:
    def __init__(self, feishu: FeishuClient) -> None:
        """功能：执行"  init  "对应的既有处理步骤，不改变调用约定。

关键参数：self、feishu；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._feishu = feishu

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        """功能：执行" request"对应的既有处理步骤，不改变调用约定。

关键参数：self、method、path、body；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._feishu.ensure_token()
        return self._feishu._request(method, path, body).get("data", {})

    def copy_and_publish(
        self, *, template_app_token: str, template_form_name: str, copied_app_name: str,
        inquiry_description: str, shared_limit: str = "anyone_editable", submit_limit_once: bool = False,
    ) -> dict[str, Any]:
        """功能：执行"copy and publish"对应的既有处理步骤，不改变调用约定。

关键参数：self、template_app_token、template_form_name、copied_app_name、inquiry_description、shared_limit、submit_limit_once；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        copied = self._request(
            "POST", f"/bitable/v1/apps/{template_app_token}/copy",
            {"name": copied_app_name, "without_content": True},
        )
        copied_app = copied.get("app") if isinstance(copied.get("app"), dict) else {}
        copied_app_token = str(copied_app.get("app_token") or copied.get("app_token") or copied.get("token") or "")
        if not copied_app_token:
            raise RuntimeError("copied_app_token_missing")
        table_id, form_id = self._locate_form(copied_app_token, template_form_name)
        form = self._request(
            "PATCH", f"/bitable/v1/apps/{copied_app_token}/tables/{table_id}/forms/{form_id}",
            {"name": template_form_name, "description": inquiry_description, "shared": True,
             "shared_limit": shared_limit, "submit_limit_once": submit_limit_once},
        ).get("form", {})
        public_url = str(form.get("shared_url") or "")
        if not public_url:
            raise RuntimeError("copied_form_public_url_missing")
        public_read = self.ensure_public_read(copied_app_token=copied_app_token)
        return {
            "copied_app_token": copied_app_token, "table_id": table_id, "form_id": form_id,
            "public_url": public_url, "public_read": public_read,
        }

    def ensure_public_read(self, *, copied_app_token: str) -> dict[str, Any]:
        """设置多维表格为链接公开可读，使拥有链接者无需飞书登录即可查看提交数据。

关键参数：self、copied_app_token；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return self._request(
            "PATCH", f"/drive/v1/permissions/{copied_app_token}/public?type=bitable",
            {"external_access": True, "link_share_entity": "anyone_readable"},
        )

    def revoke_public_read(self, *, copied_app_token: str) -> None:
        """关闭多维表格的公开可读权限。

关键参数：self、copied_app_token；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._request(
            "PATCH", f"/drive/v1/permissions/{copied_app_token}/public?type=bitable",
            {"link_share_entity": "closed", "external_access": False},
        )

    def close_public_form(self, *, copied_app_token: str, table_id: str, form_id: str) -> None:
        """功能：执行"close public form"对应的既有处理步骤，不改变调用约定。

关键参数：self、copied_app_token、table_id、form_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._request("PATCH", f"/bitable/v1/apps/{copied_app_token}/tables/{table_id}/forms/{form_id}", {"shared": False})
        self.revoke_public_read(copied_app_token=copied_app_token)

    def list_form_records(self, *, copied_app_token: str, table_id: str) -> list[dict[str, Any]]:
        """功能：执行"list form records"对应的既有处理步骤，不改变调用约定。

关键参数：self、copied_app_token、table_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        records: list[dict[str, Any]] = []
        page_token = ""
        while True:
            path = f"/bitable/v1/apps/{copied_app_token}/tables/{table_id}/records?page_size=500"
            if page_token:
                path += f"&page_token={page_token}"
            payload = self._request("GET", path)
            items = payload.get("items")
            if isinstance(items, list):
                records.extend(item for item in items if isinstance(item, dict))
            if not payload.get("has_more"):
                return records
            page_token = str(payload.get("page_token") or "")
            if not page_token:
                raise RuntimeError("form_records_page_token_missing")

    def get_form_record(self, *, copied_app_token: str, table_id: str, record_id: str) -> dict[str, Any]:
        """功能：执行"get form record"对应的既有处理步骤，不改变调用约定。

关键参数：self、copied_app_token、table_id、record_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if not record_id:
            raise ValueError("form_record_id_required")
        record = self._request(
            "GET", f"/bitable/v1/apps/{copied_app_token}/tables/{table_id}/records/{record_id}"
        ).get("record", {})
        if not isinstance(record, dict) or not record:
            raise RuntimeError("form_record_missing")
        return record

    # ==================== 云文档事件订阅 ====================
    def form_event_subscription_status(self, *, copied_app_token: str) -> bool:
        """功能：执行"form event subscription status"对应的既有处理步骤，不改变调用约定。

关键参数：self、copied_app_token；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        data = self._request(
            "GET", f"/drive/v1/files/{copied_app_token}/get_subscribe?file_type=bitable"
        )
        return bool(data.get("is_subscribe"))

    def ensure_form_event_subscription(self, *, copied_app_token: str) -> dict[str, bool]:
        """功能：执行"ensure form event subscription"对应的既有处理步骤，不改变调用约定。

关键参数：self、copied_app_token；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if self.form_event_subscription_status(copied_app_token=copied_app_token):
            return {"subscribed": True, "created": False}
        self._request("POST", f"/drive/v1/files/{copied_app_token}/subscribe?file_type=bitable")
        if not self.form_event_subscription_status(copied_app_token=copied_app_token):
            raise RuntimeError("form_event_subscription_not_confirmed")
        return {"subscribed": True, "created": True}

    def _locate_form(self, copied_app_token: str, expected_name: str) -> tuple[str, str]:
        """功能：执行" locate form"对应的既有处理步骤，不改变调用约定。

关键参数：self、copied_app_token、expected_name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        tables: list[dict[str, Any]] = []
        for attempt in range(30):
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                items = self._request("GET", f"/bitable/v1/apps/{copied_app_token}/tables?page_size=100").get("items", [])
            except FeishuApiError as exc:
                copying = "Bitable is copying" in str(exc) or "1254036" in str(exc.response_detail)
                if not (exc.is_transient or copying) or attempt == 29:
                    raise
                time.sleep(1)
                continue
            tables = [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []
            if tables:
                break
            if attempt < 29:
                time.sleep(1)
        if not tables:
            raise RuntimeError("copied_app_tables_not_ready")
        candidates: list[tuple[str, str]] = []
        for table in tables:
            table_id = str(table.get("table_id") or "")
            if not table_id:
                continue
            views = self._request("GET", f"/bitable/v1/apps/{copied_app_token}/tables/{table_id}/views?page_size=100").get("items", [])
            for view in views if isinstance(views, list) else []:
                if not isinstance(view, dict) or view.get("view_type") != "form":
                    continue
                form_id = str(view.get("view_id") or "")
                if not form_id:
                    continue
                form = self._request("GET", f"/bitable/v1/apps/{copied_app_token}/tables/{table_id}/forms/{form_id}").get("form", {})
                if str(form.get("name") or "") == expected_name:
                    return table_id, form_id
                candidates.append((table_id, form_id))
        if len(candidates) == 1:
            return candidates[0]
        raise RuntimeError("copied_app_expected_form_missing")
