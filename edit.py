#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配置编辑器：修改期刊范围、关键词、收件人、定时时间、发件邮箱。

Windows 双击 edit.bat；macOS / Linux 运行 python3 edit.py。
"""

from __future__ import annotations

import getpass
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import configgen
import setup as wizard

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.toml"
SECRETS_PATH = HERE / "secrets.toml"
SCHEDULE_PS1 = HERE / "install_schedule.ps1"

CONFIG_HEADER = """\
# 本文件由 edit.py 生成，也可以直接用记事本修改。
# 发件邮箱和授权码不在这里，而在同目录的 secrets.toml。"""

SECRETS_HEADER = """\
# 私密文件：保存发件邮箱和授权码。
# 不要发给别人，不要上传到网盘 / GitHub。"""

CELL = [
    "Cell", "Cancer Cell", "Cell Rep", "Cell Metab", "Cell Stem Cell",
    "Cell Chem Biol", "Cell Host Microbe", "Cell Syst", "Cell Genom",
    "Cell Rep Med", "Immunity", "Mol Cell", "Dev Cell", "Neuron",
    "Cell Death Differ", "Med",
]
NATURE = [
    "Nature", "Nat Med", "Nat Cancer", "Nat Genet", "Nat Cell Biol",
    "Nat Biotechnol", "Nat Immunol", "Nat Metab", "Nat Commun",
    "Nat Rev Cancer", "Nat Rev Drug Discov", "Nat Chem Biol",
    "Nat Struct Mol Biol", "Nat Methods", "Nat Aging", "Nat Neurosci",
    "Nat Microbiol",
]
SCIENCE = [
    "Science", "Sci Transl Med", "Sci Adv", "Sci Signal", "Sci Immunol",
]
FLAGSHIP = ["Cell", "Nature", "Science"]

DAYS = {
    "1": ("Monday", "周一"),
    "2": ("Tuesday", "周二"),
    "3": ("Wednesday", "周三"),
    "4": ("Thursday", "周四"),
    "5": ("Friday", "周五"),
    "6": ("Saturday", "周六"),
    "7": ("Sunday", "周日"),
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        print("还没有配置文件，请先运行 setup.bat（Windows）或 python setup.py。")
        raise SystemExit(1)
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


def load_secrets() -> dict:
    if not SECRETS_PATH.exists():
        return {}
    with open(SECRETS_PATH, "rb") as f:
        return tomllib.load(f)


def save_config(cfg: dict) -> None:
    if CONFIG_PATH.exists():
        CONFIG_PATH.with_suffix(".toml.bak").write_bytes(CONFIG_PATH.read_bytes())
    CONFIG_PATH.write_text(
        configgen.dumps(cfg, header=CONFIG_HEADER), encoding="utf-8"
    )
    print(f"✅ 已保存 {CONFIG_PATH.name}")


def save_secrets(data: dict) -> None:
    SECRETS_PATH.write_text(
        configgen.dumps(data, header=SECRETS_HEADER), encoding="utf-8"
    )
    try:
        os.chmod(SECRETS_PATH, 0o600)
    except OSError:
        pass
    print(f"✅ 已保存 {SECRETS_PATH.name}")


def pick_subscription(cfg: dict) -> int:
    subs = cfg.get("subscriptions") or []
    if not subs:
        raise SystemExit("config.toml 里没有 [[subscriptions]]，请先运行配置向导。")
    if len(subs) == 1:
        return 0
    print("  当前订阅：")
    for i, sub in enumerate(subs, 1):
        print(f"    {i}. {sub.get('name', f'sub{i}')}")
    while True:
        raw = wizard.ask("  选择订阅编号", "1")
        try:
            index = int(raw) - 1
        except ValueError:
            index = -1
        if 0 <= index < len(subs):
            return index
        print("  编号无效，请重新输入。")


def show_journals(cfg: dict) -> None:
    journals = cfg.get("search", {}).get("journals", [])
    preview = ", ".join(journals[:8])
    if len(journals) > 8:
        preview += f" 等 {len(journals)} 个"
    print(f"  当前期刊：{preview or '（空）'}")


def edit_journals(cfg: dict) -> None:
    print("\n修改期刊范围（会应用到所有订阅）")
    show_journals(cfg)
    print("  1. 三大刊 + 主要子刊（推荐）")
    print("  2. 只要旗舰三刊：Cell / Nature / Science")
    print("  3. 只要 Cell 系")
    print("  4. 只要 Nature 系")
    print("  5. 只要 Science 系")
    print("  6. 自定义（填写 PubMed 期刊缩写）")
    print("  0. 返回")
    choice = wizard.ask("  请选择", "0")

    if choice == "0":
        return
    if choice == "1":
        journals = CELL + NATURE + SCIENCE
    elif choice == "2":
        journals = FLAGSHIP
    elif choice == "3":
        journals = CELL
    elif choice == "4":
        journals = NATURE
    elif choice == "5":
        journals = SCIENCE
    elif choice == "6":
        raw = wizard.ask("  期刊缩写（用英文逗号分隔，如 Nature,Science,Cell")
        journals = [x.strip() for x in re.split(r"[,，;；]", raw) if x.strip()]
        if not journals:
            print("  没有输入期刊，已取消。")
            return
    else:
        print("  无效选项。")
        return

    cfg.setdefault("search", {})["journals"] = journals

    overrides = [s for s in cfg.get("subscriptions", []) if "journals" in s]
    if overrides:
        names = ", ".join(str(s.get("name", "?")) for s in overrides)
        if wizard.ask_yes(
            f"  这些订阅单独设置过期刊：{names}。要清除它们的单独设置吗？",
            default=True,
        ):
            for sub in overrides:
                sub.pop("journals", None)
            print("  已清除订阅里的期刊覆盖项。")

    save_config(cfg)


def edit_keywords(cfg: dict) -> None:
    index = pick_subscription(cfg)
    sub = cfg["subscriptions"][index]
    name = sub.get("name", f"sub{index + 1}")

    while True:
        keywords = list(sub.get("keywords", []))
        print(f"\n订阅「{name}」的关键词（{len(keywords)} 个）")
        for i, kw in enumerate(keywords, 1):
            print(f"  {i}. {kw}")
        print("  a. 全部重新输入")
        print("  b. 追加")
        print("  d. 删除")
        print("  0. 返回")
        choice = wizard.ask("  请选择", "0").lower()

        if choice == "0":
            return
        if choice == "a":
            keywords = wizard.ask_keywords()
        elif choice == "b":
            keywords.extend(wizard.ask_keywords())
        elif choice == "d":
            raw = wizard.ask("  要删除的编号（逗号分隔，如 1,3）")
            remove = set()
            for part in re.split(r"[,，;；\s]+", raw):
                try:
                    number = int(part)
                except ValueError:
                    continue
                if 1 <= number <= len(keywords):
                    remove.add(number - 1)
            if not remove:
                print("  没有有效的编号。")
                continue
            keywords = [k for i, k in enumerate(keywords) if i not in remove]
            if not keywords:
                print("  至少保留一个关键词，已取消删除。")
                continue
        else:
            print("  无效选项。")
            continue

        sub["keywords"] = keywords
        save_config(cfg)
        print(f"  当前共 {len(keywords)} 个关键词。")


def edit_recipients(cfg: dict) -> None:
    index = pick_subscription(cfg)
    sub = cfg["subscriptions"][index]
    name = sub.get("name", f"sub{index + 1}")
    current = sub.get("recipients", [])
    print(f"\n订阅「{name}」当前收件人：{', '.join(current) or '（空，使用 MAIL_TO）'}")
    recipients = wizard.ask_emails(
        "  新的收件邮箱（多个用英文逗号分隔）", ", ".join(current)
    )
    sub["recipients"] = recipients
    save_config(cfg)


def edit_smtp() -> None:
    secrets = load_secrets()
    current = secrets.get("smtp", {}) or {}
    print("\n修改发件邮箱（授权码不是登录密码）")
    host = wizard.ask("  SMTP 服务器", current.get("host", "smtp.163.com"))
    port = wizard.ask_int("  SMTP 端口", int(current.get("port", 465)), 1, 65535, "端口")
    user = wizard.ask_email("  发件邮箱", current.get("user", ""))

    old_password = str(current.get("password", ""))
    prompt = "  SMTP 授权码（留空保持不变）: "
    password = getpass.getpass(prompt).strip() or old_password
    if not password:
        print("  授权码为空，已取消。")
        return

    save_secrets(
        {
            "smtp": {
                "host": host,
                "port": port,
                "user": user,
                "password": password,
            }
        }
    )

    if wizard.ask_yes("  现在发送一封测试邮件？", default=True):
        subprocess.run(
            [
                sys.executable,
                str(HERE / "digest.py"),
                "--config",
                str(CONFIG_PATH),
                "--test-mail",
            ],
            check=False,
        )


def normalize_time(raw: str) -> str | None:
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", raw.strip())
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"
    return None


def edit_schedule() -> None:
    print("\n修改定时发送时间")
    if os.name != "nt":
        print("  当前系统不是 Windows。可以用 cron 定时，例如每周一 09:00：")
        print(f'  0 9 * * 1 cd "{HERE}" && python3 digest.py >> digest.log 2>&1')
        return
    if not SCHEDULE_PS1.exists():
        print("  找不到 install_schedule.ps1，无法修改定时任务。")
        return

    raw_days = wizard.ask(
        "  运行日：1=周一 … 7=周日，可多选（如 1,3）", "1"
    )
    day_keys = [x.strip() for x in re.split(r"[,，;；\s]+", raw_days) if x.strip()]
    if not day_keys or any(d not in DAYS for d in day_keys):
        print("  星期格式不对，已取消。")
        return

    raw_time = wizard.ask("  运行时间（24 小时制 HH:MM）", "09:00")
    time_str = normalize_time(raw_time)
    if not time_str:
        print("  时间格式不对，请用 09:00 这样的格式。")
        return

    english_days = ",".join(DAYS[d][0] for d in day_keys)
    chinese_days = "、".join(DAYS[d][1] for d in day_keys)
    print(f"  正在设置为：每{chinese_days} {time_str} …")
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCHEDULE_PS1),
            "-Time",
            time_str,
            "-Days",
            english_days,
        ],
        check=False,
    )
    if result.returncode == 0:
        print("  ✅ 定时任务已更新（任务名：PaperDigestWeekly）")
    else:
        print("  ❌ 设置失败。可以右键「以管理员身份运行」edit.bat 再试一次。")


def show_config(cfg: dict) -> None:
    search = cfg.get("search", {})
    email_cfg = cfg.get("email", {})
    print("\n—— 当前配置 ——")
    show_journals(cfg)
    print(f"  关键词模式：{search.get('keyword_mode', 'any')}")
    print(f"  回看天数：{search.get('lookback_days', 7)}")
    print(f"  最多篇数：{search.get('max_results', 150)}")
    print(f"  标题前缀：{email_cfg.get('subject_prefix', '[文献速递]')}")
    for sub in cfg.get("subscriptions", []):
        name = sub.get("name", "?")
        recipients = ", ".join(sub.get("recipients", [])) or "（使用 MAIL_TO）"
        keywords = sub.get("keywords", [])
        preview = ", ".join(keywords[:3])
        if len(keywords) > 3:
            preview += f" …（共 {len(keywords)} 个）"
        print(f"  · {name}")
        print(f"      收件人：{recipients}")
        print(f"      关键词：{preview or '（空）'}")


def main() -> None:
    wizard.setup_console()
    if sys.version_info < (3, 11):
        print("需要 Python 3.11 或更高版本。")
        raise SystemExit(1)

    print("=" * 56)
    print("  每周文献速递 · 配置编辑器")
    print("=" * 56)
    print("改完会自动保存，下次运行时生效。")

    while True:
        cfg = load_config()
        print("\n【主菜单】")
        print("  1. 修改期刊范围")
        print("  2. 修改关键词")
        print("  3. 修改收件人")
        print("  4. 修改定时时间")
        print("  5. 修改发件邮箱 / 授权码")
        print("  6. 查看当前配置")
        print("  0. 退出")
        choice = wizard.ask("请选择", "0")

        if choice == "0":
            print("已退出。")
            return
        if choice == "1":
            edit_journals(cfg)
        elif choice == "2":
            edit_keywords(cfg)
        elif choice == "3":
            edit_recipients(cfg)
        elif choice == "4":
            edit_schedule()
        elif choice == "5":
            edit_smtp()
        elif choice == "6":
            show_config(cfg)
        else:
            print("无效选项。")


if __name__ == "__main__":
    main()
