"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import re
from typing import Any


# 配置常量 _DAYS：值来自既有运行配置、官方接口约定或当前模块默认值。
_DAYS = re.compile(r"(?P<days>\d+(?:\.\d+)?)\s*(?:天|日|工作日)\s*(?:内|以内|之内|到)")
# 配置常量 _WEEKS：值来自既有运行配置、官方接口约定或当前模块默认值。
_WEEKS = re.compile(r"(?P<weeks>\d+(?:\.\d+)?)\s*周\s*(?:内|以内|之内|到)")
# 配置常量 _CHINESE_WEEK：值来自既有运行配置、官方接口约定或当前模块默认值。
_CHINESE_WEEK = re.compile(r"一周\s*(?:内|以内|之内|到)")
# 配置常量 _REQUIREMENT_SIGNAL：值来自既有运行配置、官方接口约定或当前模块默认值。
_REQUIREMENT_SIGNAL = re.compile(r"必须|务必|要求|不得|不能超过|最晚|限定|需要")


def requirement_items(value: Any) -> list[dict[str, Any]]:
    """功能：执行“requirement items”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not isinstance(value, dict):
        return []
    items = value.get("items")
    return [dict(item) for item in items] if isinstance(items, list) else []


def extract_internal_requirements(text: str) -> list[dict[str, Any]]:
    """功能：执行“extract internal requirements”对应的既有处理步骤，不改变调用约定。

关键参数：text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = str(text or "").strip()
    if not raw or not _REQUIREMENT_SIGNAL.search(raw):
        return []
    max_days: float | None = None
    match = _DAYS.search(raw)
    if match:
        max_days = float(match.group("days"))
    else:
        match = _WEEKS.search(raw)
        if match:
            max_days = float(match.group("weeks")) * 7
        elif _CHINESE_WEEK.search(raw):
            max_days = 7
    if max_days is None or max_days <= 0:
        return []
    # 中文“一周”分支赋值为整数 7，先转 float 再判断整数性，避免 AttributeError。
    display = int(max_days) if float(max_days).is_integer() else max_days
    return [{
        "type": "max_transit_days",
        "text": raw,
        "max_transit_days": display,
        "source": "internal_topic",
        "status": "active",
    }]


def merge_internal_requirements(existing: Any, additions: list[dict[str, Any]]) -> dict[str, Any]:
    """功能：执行“merge internal requirements”对应的既有处理步骤，不改变调用约定。

关键参数：existing、additions；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    items = requirement_items(existing)
    known = {(str(item.get("type") or ""), str(item.get("text") or "")) for item in items}
    for item in additions:
        key = (str(item.get("type") or ""), str(item.get("text") or ""))
        if key not in known:
            items.append(dict(item))
            known.add(key)
    return {"version": 1, "items": items}


def maximum_transit_days(value: Any) -> float | None:
    """功能：执行“maximum transit days”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    limits = [
        float(item["max_transit_days"])
        for item in requirement_items(value)
        if item.get("type") == "max_transit_days"
        and isinstance(item.get("max_transit_days"), (int, float))
        and float(item["max_transit_days"]) > 0
    ]
    return min(limits) if limits else None


def supplier_requirement_lines(value: Any) -> list[str]:
    """功能：执行“supplier requirement lines”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return [str(item.get("text") or "").strip() for item in requirement_items(value) if str(item.get("status") or "active") == "active" and str(item.get("text") or "").strip()]
