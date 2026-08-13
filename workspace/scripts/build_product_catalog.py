#!/usr/bin/env python3
"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# 配置常量 ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from logistics.product_catalog import CatalogError, DEFAULT_CATALOG, DEFAULT_CSV, build_catalog


def main() -> None:
    """功能：执行“main”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    parser = argparse.ArgumentParser(description="Build Logistics v1.0.0 SKU catalog")
    parser.add_argument("--source", default=str(DEFAULT_CSV))
    parser.add_argument("--output", default=str(DEFAULT_CATALOG))
    args = parser.parse_args()
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        print(json.dumps(build_catalog(Path(args.source), Path(args.output)), ensure_ascii=False))
    except CatalogError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
