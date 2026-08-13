"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations


# 配置常量 INQUIRY_BINDING_STAGES：值来自既有运行配置、官方接口约定或当前模块默认值。
INQUIRY_BINDING_STAGES = frozenset({
    "内部话题建单并转发",
    "运输方式变更创建独立询价",
})


def is_live_inquiry_binding(stage: str, status: str) -> bool:
    """功能：执行“is live inquiry binding”对应的既有处理步骤，不改变调用约定。

关键参数：stage、status；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return stage in INQUIRY_BINDING_STAGES and status == "success"


def is_supplier_branch_binding(stage: str) -> bool:
    """功能：执行“is supplier branch binding”对应的既有处理步骤，不改变调用约定。

关键参数：stage；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return stage in INQUIRY_BINDING_STAGES
