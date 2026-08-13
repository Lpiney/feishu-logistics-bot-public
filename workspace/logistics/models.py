"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class InboundTopic:
    chat_id: str
    topic_id: str


@dataclass(frozen=True)
class RouteResult:
    route: Literal["supplier_reply", "internal_followup", "unbound_topic"]
    inquiry_id: str = ""
    company: str = ""
    supplier_targets: tuple[dict[str, str], ...] = ()
    group_role: str = "unknown"
    group_configured: bool = False

    def to_dict(self, inbound: InboundTopic) -> dict[str, Any]:
        """功能：执行“to dict”对应的既有处理步骤，不改变调用约定。

关键参数：self、inbound；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        result: dict[str, Any] = {
            "ok": True,
            "route": self.route,
            "chat_id": inbound.chat_id,
            "topic_id": inbound.topic_id,
            "group_role": self.group_role,
            "group_configured": self.group_configured,
        }
        if self.inquiry_id:
            result["inquiry_id"] = self.inquiry_id
        if self.company:
            result["company"] = self.company
        if self.route == "internal_followup":
            result["supplier_targets"] = list(self.supplier_targets)
        return result


@dataclass(frozen=True)
class RuntimeResponse:
    payload: dict[str, Any]
    exit_code: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
