"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""
from __future__ import annotations

from enum import StrEnum


class InquiryState(StrEnum):
    # 配置常量 ACTIVE：值来自既有运行配置、官方接口约定或当前模块默认值。
    ACTIVE = "active"
    # 配置常量 WAITING_QUOTES：值来自既有运行配置、官方接口约定或当前模块默认值。
    WAITING_QUOTES = "waiting_quotes"
    # 配置常量 WAITING_INTERNAL：值来自既有运行配置、官方接口约定或当前模块默认值。
    WAITING_INTERNAL = "waiting_internal"
    # 配置常量 WAITING_REQUOTE：值来自既有运行配置、官方接口约定或当前模块默认值。
    WAITING_REQUOTE = "waiting_requote"
    # 配置常量 READY_FOR_SELECTION：值来自既有运行配置、官方接口约定或当前模块默认值。
    READY_FOR_SELECTION = "ready_for_selection"
    # 配置常量 COMPLETED：值来自既有运行配置、官方接口约定或当前模块默认值。
    COMPLETED = "completed"
    # 配置常量 ARCHIVED：值来自既有运行配置、官方接口约定或当前模块默认值。
    ARCHIVED = "archived"


class InquiryLifecycle:
    """Reject invalid terminal/archived transitions deterministically."""

    _allowed = {
        InquiryState.ACTIVE: {InquiryState.WAITING_QUOTES, InquiryState.WAITING_INTERNAL, InquiryState.ARCHIVED},
        InquiryState.WAITING_QUOTES: {InquiryState.WAITING_INTERNAL, InquiryState.READY_FOR_SELECTION, InquiryState.ARCHIVED},
        InquiryState.WAITING_INTERNAL: {InquiryState.WAITING_REQUOTE, InquiryState.READY_FOR_SELECTION, InquiryState.ARCHIVED},
        InquiryState.WAITING_REQUOTE: {InquiryState.WAITING_QUOTES, InquiryState.ARCHIVED},
        InquiryState.READY_FOR_SELECTION: {InquiryState.COMPLETED, InquiryState.WAITING_REQUOTE, InquiryState.ARCHIVED},
        InquiryState.COMPLETED: {InquiryState.ARCHIVED},
        InquiryState.ARCHIVED: set(),
    }

    @classmethod
    def can_transition(cls, current: str, target: str) -> bool:
        """功能：执行“can transition”对应的既有处理步骤，不改变调用约定。

关键参数：cls、current、target；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            return InquiryState(target) in cls._allowed[InquiryState(current)]
        except ValueError:
            return False

    @classmethod
    def archive_order(cls, order: dict[str, object]) -> dict[str, object]:
        """功能：执行“archive order”对应的既有处理步骤，不改变调用约定。

关键参数：cls、order；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        archived = dict(order)
        archived["status"] = InquiryState.ARCHIVED.value
        archived["archived_at"] = archived.get("archived_at") or "now"
        for intent in archived.get("speech_intents", []) if isinstance(archived.get("speech_intents"), list) else []:
            if isinstance(intent, dict) and intent.get("status") in {"pending", "running"}:
                intent["status"] = "cancelled_by_archive"
        return archived
