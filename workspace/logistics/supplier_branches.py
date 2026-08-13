"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any

from .wecom_form_ledger import form_tasks_for_inquiry


def effective_supplier_branches(
    *, inquiry_id: str, bindings: dict[str, Any], include_wecom_forms: bool,
) -> dict[str, dict[str, Any]]:
    """功能：执行“effective supplier branches”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、bindings、include_wecom_forms；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    result: dict[str, dict[str, Any]] = {}
    topics = bindings.get("supplier_topics") if isinstance(bindings, dict) else {}
    for supplier, metadata in (topics.items() if isinstance(topics, dict) else []):
        name = str(supplier).strip()
        if name:
            result[name] = {"kind": "feishu_topic", "metadata": dict(metadata) if isinstance(metadata, dict) else {}}
    if include_wecom_forms:
        for task in form_tasks_for_inquiry(inquiry_id):
            name = str(task.get("supplier") or "").strip()
            if name:
                result[name] = {"kind": "wecom_form", "metadata": task}
    return result
