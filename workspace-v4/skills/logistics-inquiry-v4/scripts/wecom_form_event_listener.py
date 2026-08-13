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
import threading
import time
from pathlib import Path
from typing import Any


# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
# 配置常量 SCRIPTS_DIR：值来自既有运行配置、官方接口约定或当前模块默认值。
SCRIPTS_DIR = Path(__file__).resolve().parent
for path in (WORKSPACE_ROOT, SCRIPTS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from feishu_client import load_feishu_config
from logistics_v2.config import load_runtime_config
from logistics_v2.tables import create_table_clients
from logistics_v2.wecom_form_events import accept_form_record_event, event_identity, process_pending_form_events
from logistics_v2.wecom_form_gateway import WecomFormGateway
from logistics_v2.wecom_form_ledger import recover_form_events
from llm_parser import parse_supplier_branch_history


def _payload(data: Any, lark: Any) -> dict[str, Any]:
    """功能：执行“ payload”对应的既有处理步骤，不改变调用约定。

关键参数：data、lark；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        value = json.loads(lark.JSON.marshal(data))
    except (TypeError, ValueError, AttributeError):
        return {}
    return value if isinstance(value, dict) else {}


def _parse_quote(config: dict[str, Any]):
    """功能：执行“ parse quote”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    def parse_quote(supplier: str, raw_text: str, inquiry: dict[str, object]) -> dict[str, object]:
        """功能：执行“parse quote”对应的既有处理步骤，不改变调用约定。

关键参数：supplier、raw_text、inquiry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        parsed, _analysis = parse_supplier_branch_history(
            supplier, [], raw_text, inquiry, carrier_aliases=config.get("carrier_aliases", {}),
        )
        return parsed
    return parse_quote


def _worker(*, clients: dict[str, Any], config: dict[str, Any], stop: threading.Event) -> None:
    """功能：执行“ worker”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、stop；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    gateway = WecomFormGateway(clients["main_table"].feishu)
    parse_quote = _parse_quote(config)
    while not stop.is_set():
        processed = process_pending_form_events(
            clients=clients, config=config, gateway=gateway, parse_quote=parse_quote, max_events=20,
        )
        if not processed:
            stop.wait(0.25)


def main() -> None:
    """功能：执行“main”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    config = load_runtime_config()
    features = config.get("features") if isinstance(config.get("features"), dict) else {}
    if not features.get("wecom_inquiry_form"):
        raise SystemExit("wecom_feature_disabled")
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        import lark_oapi as lark
    except ImportError as exc:
        raise SystemExit("missing dependency: install lark-oapi before starting the form event listener") from exc

    clients = create_table_clients(config)
    recover_form_events()
    stop = threading.Event()
    threading.Thread(target=_worker, kwargs={"clients": clients, "config": config, "stop": stop}, daemon=True).start()

    def on_bitable_record_changed(data: Any) -> None:
        """功能：执行“on bitable record changed”对应的既有处理步骤，不改变调用约定。

关键参数：data；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        payload = _payload(data, lark)
        identity = event_identity(payload)
        result = accept_form_record_event(payload)
        print(json.dumps({
            "event": "bitable_record_changed", "ok": bool(result.get("ok")),
            "reason": str(result.get("reason") or ""), "queued": bool(result.get("queued")),
            "duplicate": bool(result.get("duplicate")), "has_event_type": bool(identity["event_type"]),
            "has_action": bool(identity["action"]), "has_app_token": bool(identity["app_token"]),
            "has_table_id": bool(identity["table_id"]), "has_record_id": bool(identity["record_id"]),
        }, ensure_ascii=False), flush=True)

    dispatcher = lark.EventDispatcherHandler.builder("", "")
    register = getattr(dispatcher, "register_p2_drive_file_bitable_record_changed_v1", None)
    if not callable(register):
        raise SystemExit("installed lark-oapi SDK lacks drive.file.bitable_record_changed_v1 support")
    event_handler = register(on_bitable_record_changed).build()
    credentials = load_feishu_config()
    lark.ws.Client(credentials.app_id, credentials.app_secret, event_handler=event_handler).start()


if __name__ == "__main__":
    main()
