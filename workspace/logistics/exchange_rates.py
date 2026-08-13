"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .shadow_sqlite import UTC8, _json, _retrying_connection, shadow_sqlite_path


# 配置常量 SUPPORTED_CURRENCIES：值来自既有运行配置、官方接口约定或当前模块默认值。
SUPPORTED_CURRENCIES = ("CNY", "USD", "EUR", "JPY", "HKD")
# 配置常量 TAVILY_API_KEY_ENV：值来自既有运行配置、官方接口约定或当前模块默认值。
TAVILY_API_KEY_ENV = "TAVILY_API_KEY"
# 配置常量 WORKSPACE_ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
# 配置常量 SECRETS_ENV_PATH：值来自既有运行配置、官方接口约定或当前模块默认值。
SECRETS_ENV_PATH = WORKSPACE_ROOT / "secrets" / ".env"
# 配置常量 _RATE_PATTERN：值来自既有运行配置、官方接口约定或当前模块默认值。
_RATE_PATTERN = re.compile(r"(?:1\s*)?(?:USD|EUR|JPY|HKD)\s*(?:=|约为|约|equals?)\s*([0-9]+(?:\.[0-9]+)?)\s*(?:CNY|RMB|人民币)", re.I)


def _now() -> str:
    """功能：执行“ now”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return datetime.now(UTC8).isoformat()


def _secret_value(name: str) -> str:
    """功能：执行“ secret value”对应的既有处理步骤，不改变调用约定。

关键参数：name；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        lines = SECRETS_ENV_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, candidate = stripped.split("=", 1)
        if key.strip().removeprefix("export ").strip() != name:
            continue
        candidate = candidate.strip()
        if len(candidate) >= 2 and candidate[0] == candidate[-1] and candidate[0] in {"'", '"'}:
            candidate = candidate[1:-1]
        return candidate.strip()
    return ""


def latest_snapshot() -> dict[str, Any] | None:
    """功能：执行“latest snapshot”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    with _retrying_connection(shadow_sqlite_path()) as connection:
        ids = connection.execute(
            "SELECT snapshot_id FROM exchange_rate_snapshots GROUP BY snapshot_id "
            "HAVING COUNT(DISTINCT currency) = ? ORDER BY MAX(fetched_at) DESC",
            (len(SUPPORTED_CURRENCIES),),
        ).fetchall()
        if not ids:
            return None
        snapshot_id = str(ids[0][0])
        rows = connection.execute(
            "SELECT currency, rate_to_cny, source, source_url, fetched_at, evidence_json "
            "FROM exchange_rate_snapshots WHERE snapshot_id = ?", (snapshot_id,),
        ).fetchall()
    rates = {str(row[0]): float(row[1]) for row in rows}
    if set(rates) != set(SUPPORTED_CURRENCIES):
        return None
    return {
        "snapshot_id": snapshot_id,
        "rates_to_cny": rates,
        "fetched_at": max(str(row[4]) for row in rows),
        "sources": {str(row[0]): {"source": str(row[2]), "url": str(row[3]), "evidence": json.loads(str(row[5]))} for row in rows},
    }


def effective_snapshot(config: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“effective snapshot”对应的既有处理步骤，不改变调用约定。

关键参数：config；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    saved = latest_snapshot()
    if saved:
        return saved
    defaults = config.get("defaults", {}) if isinstance(config.get("defaults"), dict) else {}
    configured = defaults.get("exchange_rates_to_cny", {}) if isinstance(defaults.get("exchange_rates_to_cny"), dict) else {}
    rates = {"CNY": 1.0}
    for currency in SUPPORTED_CURRENCIES:
        if currency == "CNY":
            continue
        value = configured.get(currency)
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            rate = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(rate) and rate > 0:
            rates[currency] = rate
    return {"snapshot_id": "bootstrap-config", "rates_to_cny": rates, "fetched_at": "", "sources": {currency: {"source": "runtime_config", "url": "", "evidence": {}} for currency in rates}}


def rate_to_cny(currency: str, snapshot: dict[str, Any]) -> float | None:
    """功能：执行“rate to cny”对应的既有处理步骤，不改变调用约定。

关键参数：currency、snapshot；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    code = str(currency or "CNY").upper()
    if code == "RMB":
        code = "CNY"
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        rate = float((snapshot.get("rates_to_cny") or {}).get(code))
    except (TypeError, ValueError):
        return None
    return rate if math.isfinite(rate) and rate > 0 else None


def rate_display(snapshot: dict[str, Any], currencies: set[str]) -> str:
    """功能：执行“rate display”对应的既有处理步骤，不改变调用约定。

关键参数：snapshot、currencies；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    parts = []
    for currency in sorted({str(item or "CNY").upper().replace("RMB", "CNY") for item in currencies}):
        rate = rate_to_cny(currency, snapshot)
        if rate is not None:
            parts.append(f"{currency}→CNY {rate:.6f}")
    stamp = str(snapshot.get("fetched_at") or "")[:10]
    return "；".join(parts) + (f"（快照 {stamp}）" if parts and stamp else "")


def _tavily_search(currency: str, api_key: str) -> dict[str, Any]:
    """功能：执行“ tavily search”对应的既有处理步骤，不改变调用约定。

关键参数：currency、api_key；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    query = f"1 {currency} to CNY exchange rate today"
    request = urllib.request.Request(
        "https://api.tavily.com/search",
        data=json.dumps({"api_key": api_key, "query": query, "search_depth": "advanced", "max_results": 5, "include_answer": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def _extract_tavily_rate(currency: str, payload: dict[str, Any]) -> tuple[float, str, dict[str, Any]]:
    """功能：执行“ extract tavily rate”对应的既有处理步骤，不改变调用约定。

关键参数：currency、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    texts: list[tuple[str, str]] = [(str(payload.get("answer") or ""), "")]
    for result in payload.get("results") if isinstance(payload.get("results"), list) else []:
        if isinstance(result, dict):
            texts.append((str(result.get("content") or ""), str(result.get("url") or "")))
    target = r"(?:CNY|RMB|人民币|Chinese\s+Yuan|Yuan)"
    patterns = (
        re.compile(rf"(?:1\s*)?{re.escape(currency)}\s*(?:=|约为|约|equals?|is|worth)\s*([0-9]+(?:\.[0-9]+)?)\s*{target}", re.I),
        re.compile(rf"([0-9]+(?:\.[0-9]+)?)\s*{target}\s*(?:per|for|/|等于|=)\s*(?:1\s*)?{re.escape(currency)}", re.I),
    )
    for text, source_url in texts:
        for pattern_index, pattern in enumerate(patterns):
            match = pattern.search(text)
            if not match:
                continue
            rate = float(match.group(1))
            if math.isfinite(rate) and rate > 0:
                fallback = next((item for item in payload.get("results", []) if isinstance(item, dict) and item.get("url")), {})
                return rate, source_url or str(fallback.get("url") or ""), {"answer": payload.get("answer", ""), "matched_text": text[:500], "matched_pattern": pattern_index}
    raise ValueError(f"tavily_rate_not_found:{currency}")


def refresh_tavily_snapshot(*, api_key: str | None = None) -> dict[str, Any]:
    """功能：执行“refresh tavily snapshot”对应的既有处理步骤，不改变调用约定。

关键参数：api_key；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    key = str(api_key or _secret_value(TAVILY_API_KEY_ENV) or "").strip()
    if not key:
        return {"ok": False, "reason": "tavily_api_key_missing"}
    gathered: dict[str, tuple[float, str, dict[str, Any]]] = {"CNY": (1.0, "", {"fixed": True})}
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        for currency in ("USD", "EUR", "JPY", "HKD"):
            gathered[currency] = _extract_tavily_rate(currency, _tavily_search(currency, key))
    except Exception as exc:
        return {"ok": False, "reason": "exchange_rate_refresh_failed", "error": str(exc)[:300], "retained_snapshot": (latest_snapshot() or {}).get("snapshot_id", "")}
    snapshot_id = f"fx-{datetime.now(UTC8).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
    fetched_at = _now()
    with _retrying_connection(shadow_sqlite_path()) as connection:
        for currency, (rate, source_url, evidence) in gathered.items():
            connection.execute(
                "INSERT INTO exchange_rate_snapshots (snapshot_id, currency, rate_to_cny, source, source_url, fetched_at, evidence_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (snapshot_id, currency, rate, "tavily", source_url, fetched_at, _json(evidence)),
            )
    snapshot = latest_snapshot() or {}
    return {"ok": True, "snapshot_id": snapshot_id, "rates_to_cny": snapshot.get("rates_to_cny", {}), "fetched_at": fetched_at}
