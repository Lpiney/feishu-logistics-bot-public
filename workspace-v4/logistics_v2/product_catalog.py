"""职责：提供本模块的既有实现，供 V4 Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
# 配置常量 DEFAULT_CSV：值来自既有运行配置、官方接口约定或当前模块默认值。
DEFAULT_CSV = WORKSPACE_ROOT / "data" / "products-info.csv"
# 配置常量 DEFAULT_CATALOG：值来自既有运行配置、官方接口约定或当前模块默认值。
DEFAULT_CATALOG = WORKSPACE_ROOT / "data" / "product_catalog_v08.json"
# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")
# 配置常量 PRODUCT_DIMENSIONS_FIELD：值来自既有运行配置、官方接口约定或当前模块默认值。
PRODUCT_DIMENSIONS_FIELD = "外包装尺寸 (长x宽x高）"
# 配置常量 PRODUCT_WEIGHT_FIELD：值来自既有运行配置、官方接口约定或当前模块默认值。
PRODUCT_WEIGHT_FIELD = "重量"


class CatalogError(ValueError):
    pass


def _suffix(value: str) -> str:
    """功能：执行“ suffix”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = str(value or "").strip()
    if len(raw) < 4 or not raw[-4:].isdigit():
        raise CatalogError("SKU 必须以四位数字结尾")
    return raw[-4:]


def _catalog_weight(value: object, row_number: int) -> str:
    """功能：执行“ catalog weight”对应的既有处理步骤，不改变调用约定。

关键参数：value、row_number；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = str(value or "").strip().replace(" ", "")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)kg", raw, re.IGNORECASE)
    if not match:
        raise CatalogError(f"第 {row_number} 行重量必须是 kg 数值")
    return match.group(1)


def _catalog_volume(value: object, row_number: int) -> str:
    """功能：执行“ catalog volume”对应的既有处理步骤，不改变调用约定。

关键参数：value、row_number；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    raw = str(value or "").strip().replace("×", "*").replace("x", "*").replace("X", "*")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*\*\s*(\d+(?:\.\d+)?)\s*\*\s*(\d+(?:\.\d+)?)\s*cm", raw, re.IGNORECASE)
    if not match:
        raise CatalogError(f"第 {row_number} 行外包装尺寸必须是 cm 三边尺寸")
    return "*".join(match.groups()) + "cm"


def build_catalog(source: Path = DEFAULT_CSV, output: Path = DEFAULT_CATALOG) -> dict[str, Any]:
    """功能：执行“build catalog”对应的既有处理步骤，不改变调用约定。

关键参数：source、output；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        text = source.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise CatalogError(f"无法读取产品 CSV：{source}") from exc
    rows = list(csv.DictReader(text.splitlines()))
    items: list[dict[str, str]] = []
    keys: set[str] = set()
    for index, row in enumerate(rows, start=2):
        sku = str(row.get("SKU") or "").strip()
        if not sku:
            raise CatalogError(f"第 {index} 行 SKU 为空")
        key = _suffix(sku)
        if key in keys:
            raise CatalogError(f"简化 SKU 重复：{key}")
        keys.add(key)
        items.append({
            "sku": sku,
            "sku_suffix": key,
            "weight_kg": _catalog_weight(row.get(PRODUCT_WEIGHT_FIELD), index),
            "volume_raw": _catalog_volume(row.get(PRODUCT_DIMENSIONS_FIELD), index),
        })
    if not items:
        raise CatalogError("产品 CSV 没有可用 SKU")
    source_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(TZ).isoformat(),
        "source_csv": source.name,
        "source_sha256": source_sha256,
        "source_summary": {"filename": source.name, "sha256": source_sha256, "item_count": len(items)},
        "items": items,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "output": str(output), "item_count": len(items), "source_sha256": payload["source_sha256"]}


def load_catalog(path: Path = DEFAULT_CATALOG) -> dict[str, dict[str, str]]:
    """功能：执行“load catalog”对应的既有处理步骤，不改变调用约定。

关键参数：path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError("SKU 索引不存在或格式无效；请先生成 product_catalog_v08.json") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1 or not isinstance(payload.get("items"), list):
        raise CatalogError("SKU 索引 schema 无效")
    result: dict[str, dict[str, str]] = {}
    for item in payload["items"]:
        if not isinstance(item, dict):
            raise CatalogError("SKU 索引包含无效记录")
        sku, key = str(item.get("sku") or ""), str(item.get("sku_suffix") or "")
        weight = str(item.get("weight_kg") or "").strip()
        volume = str(item.get("volume_raw") or "").strip()
        if _suffix(sku) != key or key in result or not re.fullmatch(r"\d+(?:\.\d+)?", weight) or not re.fullmatch(r"\d+(?:\.\d+)?\*\d+(?:\.\d+)?\*\d+(?:\.\d+)?cm", volume, re.IGNORECASE):
            raise CatalogError("SKU 索引包含不一致或重复的简化码")
        result[key] = {"sku": sku, "sku_suffix": key, "weight_kg": weight, "volume_raw": volume}
    if not result:
        raise CatalogError("SKU 索引为空")
    return result


def match_sku_suffix(value: object, *, path: Path = DEFAULT_CATALOG) -> dict[str, str]:
    """功能：执行“match sku suffix”对应的既有处理步骤，不改变调用约定。

关键参数：value、path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    key = str(value or "").strip()
    if not key.isdigit() or len(key) != 4:
        raise CatalogError("简化 SKU 必须为四位数字")
    catalog = load_catalog(path)
    if key not in catalog:
        raise CatalogError(f"未找到简化 SKU：{key}")
    return catalog[key]


def last_line_sku_suffixes(raw_text: str) -> list[str]:
    """功能：执行“last line sku suffixes”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    lines = [line.strip() for line in str(raw_text or "").splitlines() if line.strip()]
    if not lines:
        return []
    last_line = lines[-1]
    if re.fullmatch(r"\d{4}", last_line):
        return [last_line]
    labelled = re.fullmatch(r"(?:SKU|货号|产品编码)\s*[:：]?\s*(\d{4}(?:[，,、\s]+\d{4})*)", last_line, re.IGNORECASE)
    return re.findall(r"\d{4}", labelled.group(1)) if labelled else []


def validate_inquiry_sku(raw_text: str, parsed_suffix: object, *, path: Path = DEFAULT_CATALOG) -> dict[str, str]:
    """功能：执行“validate inquiry sku”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text、parsed_suffix、path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    supplied = last_line_sku_suffixes(raw_text)
    if not supplied:
        raise CatalogError("最后一行缺少格式正确的四位简化 SKU")
    if len(supplied) != 1:
        raise CatalogError("最后一行包含多个简化 SKU；一次询价只能填写一个")
    if str(parsed_suffix or "").strip() != supplied[0]:
        raise CatalogError("未能识别最后一行的四位简化 SKU")
    return match_sku_suffix(supplied[0], path=path)
