"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping


# 配置常量 ALLOWED_ACTIONS：值来自既有运行配置、官方接口约定或当前模块默认值。
ALLOWED_ACTIONS = frozenset({
    "create_inquiry",
    "record_supplier_quote",
    "create_supplier_question",
    "answer_supplier_question",
    "ask_supplier",
    "confirm_transport_change",
    "reject_transport_change",
    "create_transport_change_inquiry",
    "confirm_final_supplier",
    "accept_anomalous_quote",
    "reject_anomalous_quote",
    "cancel_inquiry",
    "unknown",
})


class ActionValidationError(ValueError):
    """Raised when a structured action cannot be safely committed."""


@dataclass(frozen=True)
class ActionProposal:
    inquiry_id: str
    source_message_id: str
    actor_role: str
    action: str
    supplier: str = ""
    arguments: Mapping[str, Any] = field(default_factory=dict)
    evidence: Mapping[str, Any] = field(default_factory=dict)
    confidence: str = "low"

    def __post_init__(self) -> None:
        """功能：执行“  post init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        if not self.inquiry_id:
            raise ActionValidationError("inquiry_id is required")
        if not self.source_message_id:
            raise ActionValidationError("source_message_id is required")
        if self.action not in ALLOWED_ACTIONS:
            raise ActionValidationError(f"unsupported action: {self.action}")
        if self.actor_role not in {"internal", "supplier", "operator"}:
            raise ActionValidationError(f"unsupported actor_role: {self.actor_role}")
        if self.confidence not in {"high", "medium", "low"}:
            raise ActionValidationError(f"unsupported confidence: {self.confidence}")

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "ActionProposal":
        """功能：执行“from mapping”对应的既有处理步骤，不改变调用约定。

关键参数：cls、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return cls(
            inquiry_id=str(payload.get("inquiry_id") or ""),
            source_message_id=str(payload.get("source_message_id") or ""),
            actor_role=str(payload.get("actor_role") or ""),
            action=str(payload.get("action") or ""),
            supplier=str(payload.get("supplier") or ""),
            arguments=dict(payload.get("arguments") or {}),
            evidence=dict(payload.get("evidence") or {}),
            confidence=str(payload.get("confidence") or "low"),
        )

    def to_dict(self) -> dict[str, Any]:
        """功能：执行“to dict”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return {
            "inquiry_id": self.inquiry_id,
            "source_message_id": self.source_message_id,
            "actor_role": self.actor_role,
            "action": self.action,
            "supplier": self.supplier,
            "arguments": dict(self.arguments),
            "evidence": dict(self.evidence),
            "confidence": self.confidence,
        }


def propose_action(payload: Mapping[str, Any]) -> ActionProposal:
    """功能：执行“propose action”对应的既有处理步骤，不改变调用约定。

关键参数：payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return ActionProposal.from_mapping(payload)


def commit_action(
    proposal: ActionProposal,
    *,
    validate: Callable[[ActionProposal], None],
    handlers: Mapping[str, Callable[[ActionProposal], Mapping[str, Any]]],
) -> dict[str, Any]:
    """功能：执行“commit action”对应的既有处理步骤，不改变调用约定。

关键参数：proposal、validate、handlers；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    validate(proposal)
    handler = handlers.get(proposal.action)
    if handler is None:
        raise ActionValidationError(f"no handler registered for: {proposal.action}")
    result = dict(handler(proposal))
    result.setdefault("action", proposal.action)
    result.setdefault("inquiry_id", proposal.inquiry_id)
    return result
