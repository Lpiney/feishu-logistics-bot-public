"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from .actions import ActionProposal, ActionValidationError, commit_action, propose_action
from .lifecycle import InquiryLifecycle, InquiryState

__all__ = [
    "ActionProposal",
    "ActionValidationError",
    "InquiryLifecycle",
    "InquiryState",
    "commit_action",
    "propose_action",
]
