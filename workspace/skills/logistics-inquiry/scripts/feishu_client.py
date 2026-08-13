#!/usr/bin/env python3
"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error, parse, request


# ==================== 常量区 ====================
# 飞书 OpenAPI 固定入口；所有 path 由客户端在此基础上拼接。
# 配置常量 OPENAPI_BASE：值来自既有运行配置、官方接口约定或当前模块默认值。
OPENAPI_BASE = "https://open.feishu.cn/open-apis"
# 当前脚本位于 Logistics skill 下，向上三级可定位工作区而不依赖启动目录。
# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
# 本机私密配置文件；内容不应被日志、异常或返回值输出。
# 配置常量 ENV_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
ENV_PATH = WORKSPACE_ROOT / "secrets" / ".env"
# 仅网络抖动或服务端过载可自动重试；普通业务错误必须立即交给调用方处理。
# 配置常量 TRANSIENT_HTTP_CODES：值来自既有运行配置、官方接口约定或当前模块默认值。
TRANSIENT_HTTP_CODES = {408, 429, 500, 502, 503, 504}
# 区分“自动使用缓存 tenant token”和“调用方显式指定不带 token/其他 token”。
# 配置常量 _USE_TENANT_TOKEN：值来自既有运行配置、官方接口约定或当前模块默认值。
_USE_TENANT_TOKEN = object()


# ==================== 异常与配置 ====================
@dataclass
class FeishuApiError(RuntimeError):
    """飞书 API 调用失败时使用的统一异常。

    功能：保留 method、path、状态码和重试次数，供上层记录审计或判断是否恢复。
    安全边界：``response_detail`` 仅截取响应摘要，调用方不得把其中内容原样发到业务群。
    """

    message: str
    method: str = ""
    path: str = ""
    status_code: int | None = None
    attempts: int = 1
    reason: str = ""
    response_detail: str = ""
    is_transient: bool = False

    def __post_init__(self) -> None:
        """功能：执行“  post init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        super().__init__(self.message)

    def to_summary(self) -> dict[str, Any]:
        """功能：执行“to summary”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return {
            "error_type": type(self).__name__,
            "message": self.message,
            "method": self.method,
            "path": self.path,
            "status_code": self.status_code,
            "attempts": self.attempts,
            "reason": self.reason,
            "response_detail": self.response_detail,
            "is_transient": self.is_transient,
        }


@dataclass
class FeishuConfig:
    """飞书应用凭证容器；实际值来自环境变量或仅本机 `.env` 文件。"""
    app_id: str
    app_secret: str


def _load_env_file(path: Path) -> dict[str, str]:
    """功能：执行“ load env file”对应的既有处理步骤，不改变调用约定。

关键参数：path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    payload: dict[str, str] = {}
    if not path.exists():
        return payload
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        payload[key.strip()] = value.strip()
    return payload


def load_feishu_config() -> FeishuConfig:
    """功能：执行“load feishu config”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    env_file = _load_env_file(ENV_PATH)
    app_id = os.environ.get("FEISHU_APP_ID") or env_file.get("FEISHU_APP_ID")
    app_secret = os.environ.get("FEISHU_APP_SECRET") or env_file.get("FEISHU_APP_SECRET")
    if not app_id or not app_secret:
        raise FeishuApiError("missing FEISHU_APP_ID or FEISHU_APP_SECRET")
    return FeishuConfig(app_id=app_id, app_secret=app_secret)


# ==================== 飞书客户端 ====================
class FeishuClient:
    """飞书 OpenAPI 客户端，封装 token 缓存和常用消息接口。

    依赖：``FeishuConfig``、网络访问和飞书应用权限。
    副作用：所有发送/回复/表情/建话题方法都会调用飞书接口；本类不写 SQLite 或 Bitable。
    使用：可自动加载本机配置，也可在测试中显式注入 ``FeishuConfig``。
    """
    def __init__(self, config: FeishuConfig | None = None) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.config = config or load_feishu_config()
        self._tenant_access_token: str | None = None

    def _request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        access_token: object | str | None = _USE_TENANT_TOKEN,
    ) -> dict[str, Any]:
        """功能：执行“ request”对应的既有处理步骤，不改变调用约定。

关键参数：self、method、path、body、access_token；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        url = f"{OPENAPI_BASE}{path}"
        headers = {"Content-Type": "application/json; charset=utf-8"}
        token = self._tenant_access_token if access_token is _USE_TENANT_TOKEN else access_token
        if isinstance(token, str) and token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        last_error: Exception | None = None
        for attempt in range(1, 4):
            # 最多三次：只重试可恢复的网络/服务端错误，避免重复业务发送。
            req = request.Request(url, data=data, method=method, headers=headers)
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                with request.urlopen(req, timeout=20) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                # HTTP 成功不等于飞书业务成功；非零 code 必须立即失败而非盲目重发。
                if payload.get("code") not in (0, "0", None):
                    raise FeishuApiError(
                        f"{method} {path} returned error: {payload}",
                        method=method,
                        path=path,
                        attempts=attempt,
                        response_detail=json.dumps(payload, ensure_ascii=False)[:500],
                    )
                return payload
            except error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="ignore")
                # “Data not ready” 是飞书已知的短暂就绪状态，和可重试 HTTP 状态同处理。
                transient_http = exc.code in TRANSIENT_HTTP_CODES or (
                    exc.code == 400 and "Data not ready, please try again later" in detail
                )
                last_error = FeishuApiError(
                    f"{method} {path} failed: HTTP {exc.code} {detail}",
                    method=method,
                    path=path,
                    status_code=exc.code,
                    attempts=attempt,
                    reason=f"HTTP {exc.code}",
                    response_detail=detail[:500],
                    is_transient=transient_http,
                )
                if not transient_http or attempt == 3:
                    raise last_error from exc
            except error.URLError as exc:
                last_error = FeishuApiError(
                    f"{method} {path} failed: {exc.reason}",
                    method=method,
                    path=path,
                    attempts=attempt,
                    reason=str(exc.reason),
                    is_transient=True,
                )
                if attempt == 3:
                    raise last_error from exc
            # 线性退避 1/2/3 秒，降低服务端过载时的连续重试压力。
            time.sleep(attempt)
        assert last_error is not None
        raise last_error

    @staticmethod
    def _payload_data(payload: dict[str, Any]) -> dict[str, Any]:
        """功能：执行“ payload data”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        data = payload.get("data")
        return data if isinstance(data, dict) else payload

    def ensure_token(self) -> str:
        """功能：执行“ensure token”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if self._tenant_access_token:
            return self._tenant_access_token
        payload = self._request(
            "POST",
            "/auth/v3/tenant_access_token/internal",
            {"app_id": self.config.app_id, "app_secret": self.config.app_secret},
        )
        token = payload.get("tenant_access_token")
        if not token:
            raise FeishuApiError("tenant_access_token missing in response")
        self._tenant_access_token = token
        return token

    def _reply_text(self, message_id: str, text: str, *, reply_in_thread: bool = False) -> dict[str, Any]:
        """功能：执行“ reply text”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、text、reply_in_thread；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.ensure_token()
        body: dict[str, Any] = {
            "msg_type": "text",
            "content": json.dumps({"text": text}, ensure_ascii=False),
        }
        if reply_in_thread:
            body["reply_in_thread"] = True
        payload = self._request(
            "POST",
            f"/im/v1/messages/{message_id}/reply",
            body,
        )
        return self._payload_data(payload)

    def send_text_to_chat(self, chat_id: str, text: str) -> dict[str, Any]:
        """功能：执行“send text to chat”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.ensure_token()
        payload = self._request(
            "POST",
            "/im/v1/messages?" + parse.urlencode({"receive_id_type": "chat_id"}),
            {"receive_id": chat_id, "msg_type": "text", "content": json.dumps({"text": text}, ensure_ascii=False)},
        )
        return self._payload_data(payload)

    def get_chat(self, chat_id: str) -> dict[str, Any]:
        """功能：执行“get chat”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.ensure_token()
        payload = self._request("GET", f"/im/v1/chats/{chat_id}")
        return self._payload_data(payload)

    def reply_text(self, message_id: str, text: str) -> dict[str, Any]:
        """功能：执行“reply text”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return self._reply_text(message_id, text)

    def reply_text_in_thread(self, message_id: str, text: str) -> dict[str, Any]:
        """功能：执行“reply text in thread”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return self._reply_text(message_id, text, reply_in_thread=True)

    def add_message_reaction(self, message_id: str, emoji_type: str) -> dict[str, Any]:
        """功能：执行“add message reaction”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、emoji_type；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.ensure_token()
        payload = self._request(
            "POST",
            f"/im/v1/messages/{parse.quote(message_id, safe='')}/reactions",
            {"reaction_type": {"emoji_type": emoji_type}},
        )
        return self._payload_data(payload)

    def create_topic(self, chat_id: str, text: str) -> dict[str, Any]:
        """功能：执行“create topic”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""

        sent = self.send_text_to_chat(chat_id, text)
        # 不同群类型返回字段不同；最后回退根消息 ID，确保后续仍可回复同一分支。
        topic_id = sent.get("topic_id") or sent.get("thread_id") or sent.get("root_id") or sent.get("message_id", "")
        return {
            **sent,
            "topic_id": str(topic_id),
            "root_message_id": str(sent.get("message_id", "")),
        }

    def reply_in_topic(self, root_message_id: str, text: str) -> dict[str, Any]:
        """功能：执行“reply in topic”对应的既有处理步骤，不改变调用约定。

关键参数：self、root_message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return self.reply_text(root_message_id, text)

    def reply_card_in_topic(self, root_message_id: str, card: dict[str, Any]) -> dict[str, Any]:
        """Reply with an interactive card in an existing topic."""
        self.ensure_token()
        payload = self._request(
            "POST",
            f"/im/v1/messages/{root_message_id}/reply",
            {"msg_type": "interactive", "content": json.dumps(card, ensure_ascii=False)},
        )
        return self._payload_data(payload)

    def upload_message_file(self, filename: str, content: bytes, content_type: str = "application/octet-stream") -> dict[str, Any]:
        """Upload a small generated file for use in an IM file message."""
        if not filename or not content:
            raise ValueError("message_file_name_and_content_required")
        token = self.ensure_token()
        boundary = f"----feishu-{uuid.uuid4().hex}"
        parts: list[bytes] = []
        def field(name: str, value: str) -> None:
            parts.extend([f"--{boundary}\r\n".encode(), f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(), value.encode(), b"\r\n"])
        field("file_type", "stream")
        field("file_name", filename)
        parts.extend([f"--{boundary}\r\n".encode(), f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode(), f"Content-Type: {content_type}\r\n\r\n".encode(), content, b"\r\n", f"--{boundary}--\r\n".encode()])
        req = request.Request(f"{OPENAPI_BASE}/im/v1/files", data=b"".join(parts), method="POST", headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
        with request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if payload.get("code") not in (0, "0", None):
            raise FeishuApiError(f"upload message file failed: {payload}", method="POST", path="/im/v1/files", response_detail=json.dumps(payload, ensure_ascii=False)[:500])
        return self._payload_data(payload)

    def reply_file_in_topic(self, root_message_id: str, file_key: str) -> dict[str, Any]:
        self.ensure_token()
        payload = self._request("POST", f"/im/v1/messages/{root_message_id}/reply", {"msg_type": "file", "content": json.dumps({"file_key": file_key}, ensure_ascii=False)})
        return self._payload_data(payload)
