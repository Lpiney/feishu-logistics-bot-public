"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import re
import secrets
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from bitable_client import BitableClient

from .admin_cache import cached_authorized, restart_gateway
from .context import field_json, field_text
from .tables import group_config_table_client


# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")
# 配置常量 OPENCLAW_CONFIG_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
OPENCLAW_CONFIG_PATH = Path.home() / ".openclaw" / "openclaw.json"
# 配置常量 PLAN_TTL_HOURS：值来自既有运行配置、官方接口约定或当前模块默认值。
PLAN_TTL_HOURS = 2


def _now() -> datetime:
    """功能：执行“ now”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(TZ)


def _enabled(value: str) -> bool:
    """功能：执行“ enabled”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return value.strip().lower() in {"是", "yes", "true", "1", "启用", "enabled"}


def _explicit_add_command(text: str) -> bool:
    """功能：执行“ explicit add command”对应的既有处理步骤，不改变调用约定。

关键参数：text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    clean = re.sub(r"<at[^>]*>.*?</at>", " ", str(text or ""), flags=re.I | re.S)
    return bool(re.search(r"(^|\s)[!！]加群(?=$|\s|[，,。:：])", clean))


def _targets(text: str) -> list[str]:
    """功能：执行“ targets”对应的既有处理步骤，不改变调用约定。

关键参数：text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    clean = re.sub(r"<at[^>]*>.*?</at>", " ", str(text or ""), flags=re.I | re.S).strip()
    value = re.sub(r"^[!！]加群\s*", "", clean).strip()
    if not value or value.lower() in {"全部", "所有", "all"}:
        return []
    return [item for item in re.split(r"[\s,，、;；]+", value) if item]


def _summary(record: dict[str, Any]) -> dict[str, str]:
    """功能：执行“ summary”对应的既有处理步骤，不改变调用约定。

关键参数：record；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {"record_id": str(record.get("record_id") or ""), "group_name": field_text(record, "群名称"), "chat_id": field_text(record, "群ID"), "group_type": field_text(record, "群类型"), "chat_mode": field_text(record, "群聊模式"), "supplier_name": field_text(record, "供应商名称"), "enabled_text": field_text(record, "是否启用")}


def _selectable(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """功能：执行“ selectable”对应的既有处理步骤，不改变调用约定。

关键参数：records；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    selected = []
    for record in records:
        item = _summary(record)
        if not _enabled(item["enabled_text"]) or item["group_type"] not in {"内部群", "供应商群"} or not item["chat_id"].startswith("oc_"):
            continue
        if item["group_type"] == "供应商群" and not item["supplier_name"]:
            continue
        selected.append(record)
    return selected


def select_groups(records: list[dict[str, Any]], raw_text: str, existing: list[str]) -> tuple[list[dict[str, Any]], str]:
    """功能：执行“select groups”对应的既有处理步骤，不改变调用约定。

关键参数：records、raw_text、existing；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    candidates, wanted = _selectable(records), _targets(raw_text)
    if not wanted:
        missing = [record for record in candidates if _summary(record)["chat_id"] not in existing]
        return (missing, "" if missing else "no_missing_group")
    chosen: list[dict[str, Any]] = []
    seen: set[str] = set()
    for target in wanted:
        lower = target.lower()
        matched = [record for record in candidates if lower in {_summary(record)["group_name"].lower(), _summary(record)["supplier_name"].lower(), _summary(record)["chat_id"].lower()}]
        if len(matched) != 1:
            return [], "ambiguous_target" if matched else "target_not_found"
        record_id = str(matched[0].get("record_id") or _summary(matched[0])["chat_id"])
        if record_id not in seen:
            chosen.append(matched[0]); seen.add(record_id)
    return chosen, ""


def _feishu_config(data: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ feishu config”对应的既有处理步骤，不改变调用约定。

关键参数：data；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    channels = data.setdefault("channels", {})
    if not isinstance(channels, dict):
        raise ValueError("openclaw.json channels must be an object")
    feishu = channels.setdefault("feishu", {})
    if not isinstance(feishu, dict):
        raise ValueError("openclaw.json channels.feishu must be an object")
    return feishu


def _groups(data: dict[str, Any]) -> tuple[list[str], bool]:
    """功能：执行“ groups”对应的既有处理步骤，不改变调用约定。

关键参数：data；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    value = _feishu_config(data).get("groups")
    if isinstance(value, dict):
        return [str(key) for key in value if str(key).strip()], True
    return ([str(item) for item in value if str(item).strip()] if isinstance(value, list) else []), False


def _sender_issues(data: dict[str, Any]) -> list[str]:
    """功能：执行“ sender issues”对应的既有处理步骤，不改变调用约定。

关键参数：data；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    feishu, issues = _feishu_config(data), []
    if not (isinstance(feishu.get("groupAllowFrom"), list) and "*" in feishu["groupAllowFrom"]):
        issues.append("channels.feishu.groupAllowFrom")
    if "groupSenderAllowFrom" in feishu:
        issues.append("channels.feishu.groupSenderAllowFrom")
    for chat_id, details in (feishu.get("groups") or {}).items() if isinstance(feishu.get("groups"), dict) else []:
        if isinstance(details, dict):
            issues.extend(f"channels.feishu.groups.{chat_id}.{key}" for key in ("allowFrom", "senderAllowFrom", "groupAllowFrom", "groupSenderAllowFrom") if key in details)
    return issues


def _apply_sender_policy(data: dict[str, Any]) -> list[str]:
    """功能：执行“ apply sender policy”对应的既有处理步骤，不改变调用约定。

关键参数：data；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    feishu, changed = _feishu_config(data), []
    if not (isinstance(feishu.get("groupAllowFrom"), list) and "*" in feishu["groupAllowFrom"]):
        feishu["groupAllowFrom"] = ["*"]; changed.append("channels.feishu.groupAllowFrom")
    for key in ("groupSenderAllowFrom",):
        if key in feishu:
            feishu.pop(key); changed.append(f"channels.feishu.{key}")
    if isinstance(feishu.get("groups"), dict):
        for chat_id, details in feishu["groups"].items():
            if isinstance(details, dict):
                for key in ("allowFrom", "senderAllowFrom", "groupAllowFrom", "groupSenderAllowFrom"):
                    if key in details:
                        details.pop(key); changed.append(f"channels.feishu.groups.{chat_id}.{key}")
    return changed


def _plan_id(key: str, message_id: str) -> str:
    """功能：执行“ plan id”对应的既有处理步骤，不改变调用约定。

关键参数：key、message_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    target = re.sub(r"\W+", "", key) or "group"
    suffix = re.sub(r"\W+", "", message_id)[-8:] or secrets.token_hex(4)
    return f"maintenance-{target}-{suffix}"


def _ledger_record(args: Any, stage: str, status: str, summary: dict[str, Any], error: str = "") -> dict[str, Any]:
    """功能：执行“ ledger record”对应的既有处理步骤，不改变调用约定。

关键参数：args、stage、status、summary、error；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {"技术记录ID": f"tech-maintenance-{int(_now().timestamp() * 1000)}", "处理阶段": stage, "脚本执行状态": status, "脚本输出摘要": summary, "错误信息": error, "消息ID": args.message_id, "群ID": args.chat_id, "群类型": "私聊", "发送人ID": args.sender_id, "发送人名称": args.sender_name or args.sender_id, "原始消息内容": args.raw_text, "幂等键": f"{stage}:{args.message_id}", "创建时间": _now().isoformat(), "更新时间": _now().isoformat(), "internal_topic_chat_id": args.chat_id, "internal_topic_message_id": args.message_id}


def _authorized(config: dict[str, Any], sender_id: str) -> bool:
    """功能：执行“ authorized”对应的既有处理步骤，不改变调用约定。

关键参数：config、sender_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if cached_authorized(sender_id):
        return True
    from .admin_cache import CACHE_PATH, refresh_admin_cache
    if CACHE_PATH.exists():
        return False
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        refresh_admin_cache(config)
    except Exception:
        return False
    return cached_authorized(sender_id)


def _reply(feishu: Any, message_id: str, text: str) -> str:
    """功能：执行“ reply”对应的既有处理步骤，不改变调用约定。

关键参数：feishu、message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return str(feishu.reply_text(message_id, text).get("message_id") or "")


def _preview_text(plan: dict[str, Any]) -> str:
    """功能：执行“ preview text”对应的既有处理步骤，不改变调用约定。

关键参数：plan；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    groups = plan["groups"]
    lines = ["识别为：" + ("批量新增群聊" if len(groups) > 1 else ("新增内部群" if groups[0]["group_type"] == "内部群" else "新增供应商群")), "", "多维表格："]
    lines.extend(f"- {item['group_name'] or '空'} / {item['chat_id']} / {item['group_type']} / 群聊模式：{item['chat_mode'] or '未知'} / 供应商名称：{item['supplier_name'] or '空'} / {'已启用' if _enabled(item['enabled_text']) else '未启用'}" for item in groups)
    lines.extend(["", "云端监听配置：", f"- 待加入：{len([item for item in groups if item['chat_id'] not in plan['existing_groups']])} 个"])
    if plan["groups_config_format"] != "map": lines.append("- 检测到 Openclaw groups 配置不是标准 map 结构，当前需要修复")
    if plan["group_sender_issues"]: lines.append("- 检测到群内发送人放行配置不完整，当前会拦截群成员消息")
    lines.extend(["", "计划：", "- 写入 Feishu group allowlist 并在必要时重启 gateway", "", "请回复：", f"确认加群 {plan['confirm_key']}"])
    return "\n".join(lines)


def preview_add_group(args: Any, clients: dict[str, BitableClient], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“preview add group”对应的既有处理步骤，不改变调用约定。

关键参数：args、clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if not _explicit_add_command(args.raw_text): return {"ok": True, "ignored": True, "reason": "not_explicit_add_group_command"}
    feishu, ledger = clients["main_table"].feishu, clients["runtime_ledger"]
    if not _authorized(config, args.sender_id):
        return {"ok": False, "rejected": True, "reason": "unauthorized", "reply_message_id": _reply(feishu, args.message_id, "你还没有 Openclaw 维护权限。请先发送 !我的ID 完成绑定，并让管理员在多维表格勾选“是否启用”。")}
    group_client = group_config_table_client(config)
    if group_client is None: return {"ok": False, "rejected": True, "reason": "group_config_unavailable", "reply_message_id": _reply(feishu, args.message_id, "无法读取群配置：group_config_table_not_configured")}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        group_client.ensure_fields(); records = group_client.list_records(page_size=500)
        data = json.loads(OPENCLAW_CONFIG_PATH.read_text(encoding="utf-8")); existing, map_format = _groups(data); issues = _sender_issues(data)
    except Exception as exc:
        return {"ok": False, "rejected": True, "reason": "openclaw_config_unavailable", "reply_message_id": _reply(feishu, args.message_id, f"无法读取云端 Openclaw 配置：{str(exc)[:500]}")}
    selected, reason = select_groups(records, args.raw_text, existing if map_format else [])
    if not selected and reason == "no_missing_group" and issues: selected = _selectable(records)
    if not selected:
        message = "群配置中启用且字段完整的群都已经在 Openclaw allowlist 中。" if reason == "no_missing_group" else "没有在群配置中找到匹配的已启用群。请确认群名称、群ID、群类型、供应商名称和是否启用。"
        return {"ok": False, "rejected": True, "reason": reason or "group_not_found", "reply_message_id": _reply(feishu, args.message_id, message)}
    groups = [_summary(row) for row in selected]; key = groups[0]["supplier_name"] or groups[0]["group_name"] or groups[0]["chat_id"] if len(groups) == 1 else "全部"
    plan = {"plan_id": _plan_id(key, args.message_id), "status": "preview", "action": "add_group_allowlist", "sender_id": args.sender_id, "sender_name": args.sender_name or args.sender_id, "chat_id": args.chat_id, "source_message_id": args.message_id, "source_text": args.raw_text, "confirm_key": key, "group": groups[0], "groups": groups, "already_in_allowlist": groups[0]["chat_id"] in existing, "existing_groups": existing, "groups_config_format": "map" if map_format else "invalid", "group_sender_issues": issues, "expires_at": (_now() + timedelta(hours=PLAN_TTL_HOURS)).isoformat()}
    reply_id = _reply(feishu, args.message_id, _preview_text(plan)); ledger.create_record(_ledger_record(args, "私聊维护加群预览", "success", plan))
    return {"ok": True, "action": "preview_add_group", "group_type": groups[0]["group_type"], "chat_id": groups[0]["chat_id"], "group_count": len(groups), "chat_ids": [item["chat_id"] for item in groups], "reply_message_id": reply_id}


def _latest_plan(ledger: BitableClient, args: Any, key: str) -> dict[str, Any] | None:
    """功能：执行“ latest plan”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、args、key；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    matches = [field_json(row, "脚本输出摘要") for row in ledger.list_records(page_size=500) if field_text(row, "处理阶段") == "私聊维护加群预览" and field_text(row, "脚本执行状态") == "success" and field_text(row, "internal_topic_chat_id") == args.chat_id and str(field_json(row, "脚本输出摘要").get("confirm_key") or "").lower() == key.lower()]
    return matches[-1] if matches else None


def _apply(plan: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“ apply”对应的既有处理步骤，不改变调用约定。

关键参数：plan、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    chat_ids = [str(item.get("chat_id") or "") for item in plan["groups"]]
    if not chat_ids or any(not item.startswith("oc_") for item in chat_ids): return {"ok": False, "reason": "invalid_chat_id"}
    data = json.loads(OPENCLAW_CONFIG_PATH.read_text(encoding="utf-8")); existing, map_format = _groups(data); added = [item for item in chat_ids if item not in existing]
    changes = _apply_sender_policy(data); needs_write = bool(added or changes or not map_format); backup = ""
    if needs_write:
        backup_path = OPENCLAW_CONFIG_PATH.with_name(f"{OPENCLAW_CONFIG_PATH.name}.bak-{_now().strftime('%Y%m%d%H%M%S')}"); shutil.copy2(OPENCLAW_CONFIG_PATH, backup_path); backup = str(backup_path)
        feishu = _feishu_config(data); existing_map = feishu.get("groups") if isinstance(feishu.get("groups"), dict) else {}; feishu["groups"] = {chat_id: (existing_map.get(chat_id) if isinstance(existing_map.get(chat_id), dict) else {}) for chat_id in [*existing, *added]}
        OPENCLAW_CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    restart = {"ok": True, "skipped": True, "reason": "already_in_allowlist"} if not needs_write else restart_gateway(config)
    return {"ok": bool(not needs_write or restart.get("ok") or restart.get("skipped")), "already_in_allowlist": not added, "chat_id": chat_ids[0], "chat_ids": chat_ids, "added_chat_ids": added, "already_chat_ids": [item for item in chat_ids if item in existing], "group_sender_allow_changes": changes, "backup_path": backup, "restart": restart}


def confirm_add_group(args: Any, clients: dict[str, BitableClient], config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“confirm add group”对应的既有处理步骤，不改变调用约定。

关键参数：args、clients、config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    match = re.search(r"确认加群\s+(.+)", str(args.raw_text or "").strip())
    if not match: return {"ok": True, "ignored": True, "reason": "not_confirm_add_group"}
    feishu, ledger, key = clients["main_table"].feishu, clients["runtime_ledger"], match.group(1).strip()
    if not _authorized(config, args.sender_id): return {"ok": False, "rejected": True, "reason": "unauthorized", "reply_message_id": _reply(feishu, args.message_id, "你还没有 Openclaw 维护权限，不能确认加群。")}
    plan = _latest_plan(ledger, args, key)
    if not plan: return {"ok": False, "rejected": True, "reason": "plan_not_found", "reply_message_id": _reply(feishu, args.message_id, "没有找到可确认的加群预览，请先发送 !加群。")}
    if str(plan.get("sender_id") or "") != str(args.sender_id or ""): return {"ok": False, "rejected": True, "reason": "sender_mismatch", "reply_message_id": _reply(feishu, args.message_id, "这条加群预览不是由你发起的，不能确认执行。")}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try: valid = _now() <= datetime.fromisoformat(str(plan["expires_at"])).astimezone(TZ)
    except (KeyError, ValueError): valid = False
    if not valid: return {"ok": False, "rejected": True, "reason": "expired", "reply_message_id": _reply(feishu, args.message_id, "这条加群预览已过期，请重新发送 !加群。")}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try: result = _apply(plan, config)
    except Exception as exc: result = {"ok": False, "reason": str(exc)[:500], "error_type": type(exc).__name__}
    text = "已处理：新增群聊\n结果：" + ("已处理 Openclaw allowlist。" if result.get("ok") else f"执行失败，原因 {result.get('reason', 'unknown')}")
    reply_id = _reply(feishu, args.message_id, text); ledger.create_record(_ledger_record(args, "私聊维护加群确认", "success" if result.get("ok") else "failed", {**plan, "confirm_result": result, "reply_message_id": reply_id}, "" if result.get("ok") else str(result.get("reason") or "")))
    return {"ok": bool(result.get("ok")), "action": "confirm_add_group", "result": result, "reply_message_id": reply_id}
