#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配置向导：一步步生成 config.toml 和 secrets.toml。

Windows 用户双击 setup.bat 即可；macOS / Linux 运行 python setup.py。
"""

from __future__ import annotations

import getpass
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.toml"
SECRETS_PATH = HERE / "secrets.toml"
EXAMPLE_PATH = HERE / "config.example.toml"

FALLBACK_JOURNALS = ["Cell", "Nature", "Science"]
FALLBACK_PUB_TYPES = ["Journal Article", "Review"]
FALLBACK_EXCLUDE = [
    "Retraction of Publication",
    "Retraction Notice",
    "Retracted Publication",
    "Comment",
    "Editorial",
    "Published Erratum",
    "News",
]


def setup_console() -> None:
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        value = input(f"{prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消，没有修改任何文件。")
        sys.exit(1)
    return value or default


def ask_yes(prompt: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        value = ask(f"{prompt} ({hint})").lower()
        if not value:
            return default
        if value in ("y", "yes", "是", "1"):
            return True
        if value in ("n", "no", "否", "0"):
            return False
        print("请输入 y 或 n。")


def ask_email(prompt: str, default: str = "") -> str:
    while True:
        value = ask(prompt, default)
        if "@" in value and "." in value.split("@")[-1]:
            return value
        print("  邮箱格式看起来不对，请重新输入。")


def ask_emails(prompt: str, default: str = "") -> list[str]:
    while True:
        raw = ask(prompt, default)
        values = [x for x in re.split(r"[,，;；\s]+", raw) if x]
        bad = [x for x in values if "@" not in x or "." not in x.split("@")[-1]]
        if values and not bad:
            return values
        print("  请填写至少一个有效邮箱，多个用英文逗号分隔。")


def ask_int(
    prompt: str, default: int, lo: int = 1, hi: int = 10**9, label: str = "数字"
) -> int:
    while True:
        raw = ask(prompt, str(default))
        try:
            value = int(raw)
        except ValueError:
            print(f"  {label}必须是整数。")
            continue
        if lo <= value <= hi:
            return value
        print(f"  {label}范围是 {lo}-{hi}。")


def ask_port(prompt: str, default: int = 465) -> int:
    return ask_int(prompt, default, 1, 65535, "端口")


def ask_keywords() -> list[str]:
    print("关键词（英文；每行一个，也可用英文逗号分隔；输完直接回车）：")
    while True:
        keywords: list[str] = []
        while True:
            try:
                line = input("  > ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n已取消，没有修改任何文件。")
                sys.exit(1)
            if not line:
                break
            keywords.extend(x.strip() for x in re.split(r"[,，]", line) if x.strip())
        if keywords:
            return keywords
        print("  至少需要一个关键词。")


def toml_list(values: list[str], indent: str = "  ") -> str:
    if not values:
        return "[]"
    lines = ["["]
    lines += [f"{indent}{json.dumps(v, ensure_ascii=False)}," for v in values]
    lines.append("]")
    return "\n".join(lines)


def load_example_defaults() -> tuple[list[str], list[str], list[str]]:
    try:
        with open(EXAMPLE_PATH, "rb") as f:
            data = tomllib.load(f)
        search = data.get("search", {})
        return (
            list(search.get("journals", FALLBACK_JOURNALS)),
            list(search.get("pub_types", FALLBACK_PUB_TYPES)),
            list(search.get("exclude_pub_types", FALLBACK_EXCLUDE)),
        )
    except Exception:  # noqa: BLE001
        return FALLBACK_JOURNALS, FALLBACK_PUB_TYPES, FALLBACK_EXCLUDE


def write_config(
    *,
    journals: list[str],
    pub_types: list[str],
    exclude: list[str],
    days: int,
    max_results: int,
    prefix: str,
    name: str,
    recipients: list[str],
    keywords: list[str],
) -> None:
    body = f"""# 由 setup.py 生成。想改关键词、收件人、期刊，直接编辑本文件。
# 改完后下次运行 run.bat 或定时任务就会生效。

[search]
journals = {toml_list(journals)}
keyword_mode = "any"
lookback_days = {days}
max_results = {max_results}
pub_types = {toml_list(pub_types)}
exclude_pub_types = {toml_list(exclude)}

[email]
subject_prefix = {json.dumps(prefix, ensure_ascii=False)}
send_when_empty = true

[[subscriptions]]
name = {json.dumps(name, ensure_ascii=False)}
recipients = {toml_list(recipients)}
keywords = {toml_list(keywords)}
"""
    CONFIG_PATH.write_text(body, encoding="utf-8")


def write_secrets(*, host: str, port: int, user: str, password: str) -> None:
    body = f"""# 私密文件：保存发件邮箱和授权码。
# 不要发给别人，不要上传到网盘 / GitHub。
# 如果泄露，请到邮箱设置里重置 SMTP 授权码。

[smtp]
host = {json.dumps(host)}
port = {port}
user = {json.dumps(user, ensure_ascii=False)}
password = {json.dumps(password)}
"""
    SECRETS_PATH.write_text(body, encoding="utf-8")
    try:
        os.chmod(SECRETS_PATH, 0o600)
    except OSError:
        pass


def main() -> None:
    setup_console()

    if sys.version_info < (3, 11):
        print(
            "需要 Python 3.11 或更高版本，"
            f"当前是 {sys.version.split()[0]}。请先升级 Python。"
        )
        raise SystemExit(1)

    print("=" * 56)
    print("  每周文献速递 · 配置向导")
    print("=" * 56)
    print("这个向导会问你 4 组信息，然后生成两个文件：")
    print("  config.toml   检索内容（关键词、期刊、收件人）")
    print("  secrets.toml  发件邮箱和授权码（私密，别外传）")
    print()

    existing = [p.name for p in (CONFIG_PATH, SECRETS_PATH) if p.exists()]
    if existing:
        print(f"检测到已存在：{', '.join(existing)}")
        if not ask_yes("要重新配置并覆盖它们吗？", default=False):
            print("已取消，没有修改任何文件。")
            return
        print()

    print("【1/4】发件邮箱（SMTP）")
    print("  163 邮箱：smtp.163.com，端口 465")
    print("  QQ 邮箱：smtp.qq.com，端口 465")
    print("  Gmail：smtp.gmail.com，端口 465（需应用专用密码）")
    print("  Outlook：smtp.office365.com，端口 587")
    host = ask("SMTP 服务器", "smtp.163.com")
    port = ask_port("SMTP 端口", 465)
    user = ask_email("发件邮箱地址")
    while True:
        password = getpass.getpass("SMTP 授权码 / 应用专用密码（输入不显示）: ").strip()
        if password:
            break
        print("  授权码不能为空。注意它不是邮箱登录密码。")

    print()
    print("【2/4】收件人")
    recipients = ask_emails("收件邮箱（多个用英文逗号分隔）", user)

    print()
    print("【3/4】检索内容")
    name = ask("订阅名称（英文短名，日志里区分用）", "me")
    keywords = ask_keywords()
    days = ask_int("回看天数", 7, 1, 3650, "天数")
    max_results = ask_int("每封邮件最多几篇", 150, 1, 5000, "篇数")

    print()
    print("【4/4】邮件标题")
    prefix = ask("邮件标题前缀（直接回车用 [文献速递]）") or "[文献速递]"

    journals, pub_types, exclude = load_example_defaults()
    write_config(
        journals=journals,
        pub_types=pub_types,
        exclude=exclude,
        days=days,
        max_results=max_results,
        prefix=prefix,
        name=name,
        recipients=recipients,
        keywords=keywords,
    )
    write_secrets(host=host, port=port, user=user, password=password)

    print()
    print("✅ 配置已写入：")
    print(f"   {CONFIG_PATH}")
    print(f"   {SECRETS_PATH}")
    print()
    print("接下来：")
    print("  · 双击 run.bat 立即抓取并发送一次")
    print("  · 双击 install_schedule.bat 设置每周一 09:00 自动发送")
    print("  · 以后想改关键词，直接编辑 config.toml")
    print()

    if ask_yes("现在试运行一次（只抓取、不发信）？", default=True):
        print()
        subprocess.run(
            [sys.executable, str(HERE / "digest.py"), "--config", str(CONFIG_PATH), "--dry-run"],
            check=False,
        )

    print()
    if ask_yes("现在发送一封配置测试邮件（会真的发出）？", default=True):
        print()
        subprocess.run(
            [sys.executable, str(HERE / "digest.py"), "--config", str(CONFIG_PATH), "--test-mail"],
            check=False,
        )

    print()
    print("配置完成。祝阅读愉快！")


if __name__ == "__main__":
    main()
