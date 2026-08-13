"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from dataclasses import dataclass
import re


# 配置常量 FEISHU：值来自既有运行配置、官方接口约定或当前模块默认值。
FEISHU = "飞书"
# 配置常量 WECOM：值来自既有运行配置、官方接口约定或当前模块默认值。
WECOM = "企业微信"
# 配置常量 _DIRECTIVE：值来自既有运行配置、官方接口约定或当前模块默认值。
_DIRECTIVE = re.compile(r"^\s*(企业微信|飞书)\s*[:：]\s*(.*?)\s*$")
# 配置常量 _SEPARATORS：值来自既有运行配置、官方接口约定或当前模块默认值。
_SEPARATORS = re.compile(r"[,，、]")


class ChannelDirectiveError(ValueError):
    """An explicit channel line is malformed or assigns a supplier twice."""


@dataclass(frozen=True)
class ChannelDirectives:
    """The clean inquiry text and supplier names from older list lines."""

    clean_text: str
    assignments: tuple[tuple[str, str], ...]
    has_directives: bool

    def suppliers_for(self, channel: str) -> tuple[str, ...]:
        """功能：执行“suppliers for”对应的既有处理步骤，不改变调用约定。

关键参数：self、channel；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return tuple(supplier for supplier, assigned in self.assignments if assigned == channel)


def extract_channel_directives(raw_text: str) -> ChannelDirectives:
    """功能：执行“extract channel directives”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""

    retained: list[str] = []
    assignments: list[tuple[str, str]] = []
    seen: set[str] = set()
    has_directives = False
    for line in str(raw_text or "").splitlines():
        match = _DIRECTIVE.match(line)
        if not match:
            retained.append(line)
            continue
        has_directives = True
        channel, value = match.group(1), match.group(2)
        suppliers = [part.strip() for part in _SEPARATORS.split(value) if part.strip()]
        if not suppliers:
            raise ChannelDirectiveError(f"{channel}渠道行没有供应商")
        for supplier in suppliers:
            key = supplier.casefold()
            if key in seen:
                raise ChannelDirectiveError(f"供应商重复指定渠道：{supplier}")
            seen.add(key)
            assignments.append((supplier, channel))
    return ChannelDirectives("\n".join(retained).strip(), tuple(assignments), has_directives)


def resolve_channel_assignments(directives: ChannelDirectives, supplier_directory: dict[str, object]) -> tuple[tuple[str, str], ...]:
    """功能：执行“resolve channel assignments”对应的既有处理步骤，不改变调用约定。

关键参数：directives、supplier_directory；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return resolve_configured_supplier_assignments(
        [supplier for supplier, _channel in directives.assignments], supplier_directory,
    )


def resolve_configured_supplier_assignments(values: object, supplier_directory: dict[str, object]) -> tuple[tuple[str, str], ...]:
    """功能：执行“resolve configured supplier assignments”对应的既有处理步骤，不改变调用约定。

关键参数：values、supplier_directory；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    resolved: list[tuple[str, str]] = []
    for value in values if isinstance(values, list) else []:
        supplied = str(value or "").strip()
        if not supplied:
            continue
        matches: list[str] = []
        for supplier, details in supplier_directory.items():
            detail = details if isinstance(details, dict) else {}
            labels = [supplier, *(detail.get("aliases") if isinstance(detail.get("aliases"), list) else [])]
            if any(str(label).casefold() == supplied.casefold() for label in labels):
                matches.append(str(supplier))
        if len(matches) != 1:
            raise ChannelDirectiveError(f"供应商不存在或名称不唯一：{supplied}")
        supplier = matches[0]
        details = supplier_directory.get(supplier)
        configured = str(details.get("im") or "") if isinstance(details, dict) else ""
        channel = configured or FEISHU
        if channel == FEISHU and not bool(details.get("has_feishu_chat")):
            raise ChannelDirectiveError(f"供应商 {supplier} 缺少飞书群配置")
        if supplier not in {name for name, _assigned in resolved}:
            resolved.append((supplier, channel))
    return tuple(resolved)
