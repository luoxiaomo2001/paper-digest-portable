# -*- coding: utf-8 -*-
"""把配置字典写回 TOML（只覆盖本项目用到的几种类型）。"""

from __future__ import annotations

import json


def format_value(value, indent: str = "  ") -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        if not value:
            return "[]"
        items = "\n".join(
            f"{indent}{format_value(item, indent)}," for item in value
        )
        return "[\n" + items + "\n]"
    raise TypeError(f"不支持的配置类型: {type(value)!r}")


def _is_table_array(value) -> bool:
    return isinstance(value, list) and bool(value) and all(
        isinstance(item, dict) for item in value
    )


def dumps(data: dict, header: str = "") -> str:
    lines: list[str] = []
    if header:
        lines.extend(header.rstrip("\n").splitlines())
        lines.append("")

    # TOML 要求顶层标量写在任何表之前
    for key, value in data.items():
        if not isinstance(value, dict) and not _is_table_array(value):
            lines.append(f"{key} = {format_value(value)}")
    if lines and lines[-1] != "":
        lines.append("")

    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"[{key}]")
            for sub_key, sub_value in value.items():
                lines.append(f"{sub_key} = {format_value(sub_value)}")
            lines.append("")
        elif _is_table_array(value):
            for item in value:
                lines.append(f"[[{key}]]")
                for sub_key, sub_value in item.items():
                    lines.append(f"{sub_key} = {format_value(sub_value)}")
                lines.append("")

    return "\n".join(lines).rstrip() + "\n"
