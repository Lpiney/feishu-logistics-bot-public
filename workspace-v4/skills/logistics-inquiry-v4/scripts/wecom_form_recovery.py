#!/usr/bin/env python3
"""职责：提供本模块的既有实现，供 V4 Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
# 配置常量 SCRIPTS_DIR：值来自既有运行配置、官方接口约定或当前模块默认值。
SCRIPTS_DIR = Path(__file__).resolve().parent
for path in (WORKSPACE_ROOT, SCRIPTS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from logistics_v2.config import load_runtime_config
from logistics_v2.tables import create_table_clients
from logistics_v2.wecom_form_events import process_pending_form_events
from logistics_v2.wecom_form_gateway import WecomFormGateway
from logistics_v2.wecom_form_ledger import recover_form_events
from logistics_v2.wecom_form_polling import process_wecom_forms
from llm_parser import parse_supplier_branch_history


def main() -> None:
    """功能：执行“main”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    features = config.get("features") if isinstance(config.get("features"), dict) else {}
    if not features.get("wecom_inquiry_form"):
        print(json.dumps({"ok": True, "ignored": True, "reason": "wecom_feature_disabled"}, ensure_ascii=False))
        return
    clients = create_table_clients(config)

    def parse_quote(supplier: str, raw_text: str, inquiry: dict[str, object]) -> dict[str, object]:
        """功能：执行“parse quote”对应的既有处理步骤，不改变调用约定。

关键参数：supplier、raw_text、inquiry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        parsed, _analysis = parse_supplier_branch_history(
            supplier, [], raw_text, inquiry, carrier_aliases=config.get("carrier_aliases", {}),
        )
        return parsed

    gateway = WecomFormGateway(clients["main_table"].feishu)
    recovered_events = recover_form_events(include_failed=True)
    event_processed = process_pending_form_events(clients=clients, config=config, gateway=gateway, parse_quote=parse_quote)
    reconciliation = process_wecom_forms(clients=clients, config=config, gateway=gateway, parse_quote=parse_quote)
    print(json.dumps({**reconciliation, "recovered_events": recovered_events, "event_processed": event_processed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
