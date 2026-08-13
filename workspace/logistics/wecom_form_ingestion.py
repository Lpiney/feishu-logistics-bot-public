"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any
import re


def _text(value: Any) -> str:
    """功能：执行“ text”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if isinstance(value, list):
        return ",".join(_text(item.get("text") or item.get("name") or item) if isinstance(item, dict) else _text(item) for item in value)
    return str(value or "").strip()


def submission_time(fields: dict[str, Any]) -> str:
    """功能：执行“submission time”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    for name in ("提交时间", "提交日期", "created_time"):
        value = fields.get(name)
        if value not in (None, ""):
            return _text(value)
    return ""


def _first_text(fields: dict[str, Any], *names: str) -> str:
    """功能：执行“ first text”对应的既有处理步骤，不改变调用约定。

关键参数：fields、*names；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    for name in names:
        value = _text(fields.get(name))
        if value:
            return value
    return ""


def form_record_to_supplier_text(fields: dict[str, Any]) -> tuple[str, bool]:
    """功能：执行“form record to supplier text”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # The approved template's current label is ``状态``.  Retain the original
    service = _first_text(fields, "状态", "可否提供服务")
    if service == "无服务":
        return "无服务", True
    lines = [f"可否提供服务：{service}"]
    if service == "替代方案":
        keys = (
            (("替换运输方式", "新运输方式"), "新运输方式"),
            (("替代方案报价", "报价（替代方案）"), "报价"),
            (("替代方案时效", "时效（替代方案）"), "时效"),
        )
    else:
        keys = ((("报价",), "报价"), (("时效",), "时效"))
    for fields_to_try, label in keys:
        value = _first_text(fields, *fields_to_try)
        if value:
            lines.append(f"{label}：{value}")
    note = _text(fields.get("备注"))
    if note:
        lines.append(f"备注：{note}")
    return "\n".join(lines), False


def explicit_form_quote_facts(fields: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“explicit form quote facts”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    quote = _first_text(fields, "报价", "报价（标准方案）")
    facts: dict[str, Any] = {}
    price = re.search(r"(?:人民币|RMB|CNY|￥|¥)?\s*(\d+(?:\.\d+)?)\s*/\s*kg\b", quote, re.I)
    if price:
        facts["unit_price"] = float(price.group(1))
        facts["price_unit"] = "kg"
    customs = re.search(r"(?:报关费|清关费)\s*(\d+(?:\.\d+)?)|(?<!\d)(\d+(?:\.\d+)?)\s*(?:报关费|清关费)", quote, re.I)
    if customs:
        facts["customs_fee"] = float(customs.group(1) or customs.group(2))
    insurance = re.search(r"保险(?:费|费用)?\s*(\d+(?:\.\d+)?)\s*/\s*kg\b", quote, re.I)
    if insurance:
        facts["insurance_fee_per_kg"] = float(insurance.group(1))
    return facts
