#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每周文献速递 —— 抓取 Cell / Nature / Science 系期刊近一周相关文章，邮件推送。

数据源：PubMed E-utilities（免费，无需 API key）
配置：同目录 config.toml
密钥：环境变量 SMTP_USER / SMTP_PASS / MAIL_TO
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import os
import re
import smtplib
import ssl
import sys
import time
import tomllib
from email.message import EmailMessage

import requests

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TIMEOUT = 30
USER_AGENT = "paper-digest/1.0 (personal weekly literature alert)"
DEFAULT_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.toml")


# --------------------------------------------------------------------------- #
# PubMed 检索
# --------------------------------------------------------------------------- #
def _post(url: str, data: dict, tries: int = 3) -> requests.Response:
    last_err: Exception | None = None
    for i in range(tries):
        try:
            r = requests.post(
                url, data=data, timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}
            )
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except requests.RequestException as exc:  # noqa: PERF203
            last_err = exc
            time.sleep(2 ** i)
    raise SystemExit(f"请求 PubMed 失败: {last_err}")


def quote_term(term: str) -> str | None:
    """普通关键词按 title/abstract 精确短语匹配；含 '[' 的视为高级 PubMed 语法原样传入。"""
    term = term.strip()
    if not term:
        return None
    if "[" in term:
        return f"({term})"
    return f'"{term}"[tiab]'


def build_query(search: dict, start: dt.date, end: dt.date) -> str:
    journals = [j.strip() for j in search.get("journals", []) if j.strip()]
    keywords = [quote_term(k) for k in search.get("keywords", [])]
    keywords = [k for k in keywords if k]
    if not journals or not keywords:
        raise SystemExit("config.toml 里的 journals 和 keywords 都不能为空")

    journal_q = " OR ".join(f'"{j}"[ta]' for j in journals)
    mode = str(search.get("keyword_mode", "any")).lower()
    joiner = " AND " if mode == "all" else " OR "
    keyword_q = joiner.join(keywords)

    parts = [f"({journal_q})", f"({keyword_q})"]
    parts.append(f'("{start:%Y/%m/%d}"[edat] : "{end:%Y/%m/%d}"[edat])')

    pub_types = [p.strip() for p in search.get("pub_types", []) if p.strip()]
    if pub_types:
        pt_q = " OR ".join(f'"{p}"[pt]' for p in pub_types)
        parts.append(f"({pt_q})")

    query = " AND ".join(parts)

    exclude = [p.strip() for p in search.get("exclude_pub_types", []) if p.strip()]
    if exclude:
        exc_q = " OR ".join(f'"{p}"[pt]' for p in exclude)
        # 注意：PubMed 对 "AND NOT" 解析异常，必须写成 "(正项) NOT (排除项)"
        query = f"({query}) NOT ({exc_q})"

    return query


def esearch(query: str, retmax: int) -> tuple[list[str], int]:
    data = {
        "db": "pubmed",
        "term": query,
        "retmax": str(retmax),
        "retmode": "json",
        "sort": "pub_date",
        "tool": "paper-digest",
    }
    if os.environ.get("NCBI_EMAIL"):
        data["email"] = os.environ["NCBI_EMAIL"]
    r = _post(f"{EUTILS}/esearch.fcgi", data)
    payload = r.json().get("esearchresult", {})
    return payload.get("idlist", []), int(payload.get("count", 0))


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return html.unescape(text).strip()


def format_authors(authors: list[dict], limit: int = 3) -> str:
    names = [a.get("name", "").strip() for a in authors if a.get("name")]
    if not names:
        return ""
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + ", et al."


def esummary(pmids: list[str]) -> list[dict]:
    if not pmids:
        return []
    data = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json",
        "tool": "paper-digest",
    }
    r = _post(f"{EUTILS}/esummary.fcgi", data)
    result = r.json().get("result", {})

    items = []
    for pid in pmids:
        d = result.get(pid)
        if not isinstance(d, dict):
            continue

        doi = ""
        for aid in d.get("articleids", []):
            if aid.get("idtype") == "doi":
                doi = (aid.get("value") or "").strip()
                break
        if not doi:
            m = re.match(r"doi:\s*(\S+)", d.get("elocationid", "") or "", re.I)
            if m:
                doi = m.group(1)

        items.append(
            {
                "pmid": pid,
                "title": clean_text(d.get("title", "")),
                "journal": d.get("fulljournalname") or d.get("source", "") or "Other",
                "date": (d.get("pubdate", "") or "").strip(),
                "authors": format_authors(d.get("authors", [])),
                "doi": doi,
            }
        )
    return items


# --------------------------------------------------------------------------- #
# 邮件渲染
# --------------------------------------------------------------------------- #
def doi_url(item: dict) -> str:
    return f"https://doi.org/{item['doi']}" if item.get("doi") else ""


def pubmed_url(item: dict) -> str:
    return f"https://pubmed.ncbi.nlm.nih.gov/{item['pmid']}/"


def group_by_journal(items: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for it in items:
        groups.setdefault(it["journal"], []).append(it)
    return groups


def make_subject(items: list[dict], total: int, prefix: str) -> str:
    if total > len(items):
        return f"{prefix} 共 {total} 篇（显示前 {len(items)}）"
    return f"{prefix} {len(items)} 篇"


def render_text(items: list[dict], start: dt.date, end: dt.date, total: int) -> str:
    lines = [f"本周文献速递  {start:%Y/%m/%d} – {end:%Y/%m/%d}", ""]
    if not items:
        lines.append("本周没有命中关键词的新文章。")
        return "\n".join(lines)
    lines.append(f"共 {total} 篇" + (f"（仅显示前 {len(items)} 篇）" if total > len(items) else ""))
    lines.append("")
    for journal, arts in group_by_journal(items).items():
        lines.append(f"【{journal}】")
        for i, a in enumerate(arts, 1):
            lines.append(f"{i}. {a['title']}")
            meta = " · ".join(x for x in [a["date"], a["authors"]] if x)
            if meta:
                lines.append(f"   {meta}")
            lines.append(f"   {doi_url(a) or pubmed_url(a)}")
            lines.append("")
    return "\n".join(lines)


def render_html(items: list[dict], start: dt.date, end: dt.date, total: int) -> str:
    esc = html.escape
    font = (
        'font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,'
        '"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif;'
    )
    out = [
        '<!doctype html><html><head><meta charset="utf-8"></head>',
        f'<body style="margin:0;padding:24px;background:#f5f6f8;{font}color:#1f2328;">',
        '<div style="max-width:720px;margin:0 auto;background:#ffffff;border-radius:12px;'
        'padding:28px 30px;border:1px solid #e8eaee;">',
        '<div style="font-size:20px;font-weight:700;margin-bottom:4px;">📚 本周文献速递</div>',
        f'<div style="color:#6b7280;font-size:13px;margin-bottom:20px;">'
        f"{start:%Y/%m/%d} – {end:%Y/%m/%d}</div>",
    ]

    if not items:
        out.append('<p style="color:#6b7280;">本周没有命中关键词的新文章。</p>')
    else:
        note = f"共 <b>{total}</b> 篇"
        if total > len(items):
            note += f"（仅显示前 {len(items)} 篇，可在 config.toml 调大 max_results）"
        out.append(f'<p style="font-size:14px;color:#374151;margin:0 0 8px;">{note}</p>')

        for journal, arts in group_by_journal(items).items():
            out.append(
                '<div style="margin:26px 0 6px;font-size:15px;font-weight:700;color:#111827;'
                'border-bottom:2px solid #eef0f3;padding-bottom:6px;">'
                f"{esc(journal)}</div>"
            )
            for a in arts:
                doi = doi_url(a)
                link = doi or pubmed_url(a)
                meta = " · ".join(x for x in [a["date"], a["authors"]] if x)
                links = []
                if doi:
                    links.append(
                        f'<a href="{esc(doi)}" style="color:#2563eb;text-decoration:none;">DOI ↗</a>'
                    )
                links.append(
                    f'<a href="{esc(pubmed_url(a))}" style="color:#6b7280;text-decoration:none;">'
                    "PubMed</a>"
                )
                out.append(
                    '<div style="padding:12px 0;border-bottom:1px solid #f1f3f5;">'
                    f'<div style="font-size:15px;line-height:1.5;font-weight:600;">'
                    f'<a href="{esc(link)}" style="color:#111827;text-decoration:none;">'
                    f"{esc(a['title'])}</a></div>"
                    + (
                        f'<div style="font-size:12.5px;color:#6b7280;margin-top:4px;">{esc(meta)}</div>'
                        if meta
                        else ""
                    )
                    + f'<div style="font-size:12.5px;margin-top:6px;">{" &nbsp;·&nbsp; ".join(links)}</div>'
                    '</div>'
                )

    out.append("</div></body></html>")
    return "".join(out)


# --------------------------------------------------------------------------- #
# 发送
# --------------------------------------------------------------------------- #
def send_email(
    subject: str,
    text: str,
    html_body: str,
    recipients: list[str],
    smtp_cfg: dict,
) -> None:
    user = smtp_cfg["user"]
    password = smtp_cfg["password"]
    host = smtp_cfg["host"]
    port = smtp_cfg["port"]

    missing = [
        name
        for name, val in (
            ("发件邮箱", user),
            ("SMTP 授权码", password),
        )
        if not val
    ]
    if missing:
        raise SystemExit(
            f"缺少{'、'.join(missing)}：请先运行配置向导"
            "（Windows 双击 setup.bat，或运行 python setup.py），"
            "也可以设置 SMTP_USER / SMTP_PASS 环境变量"
        )
    if not recipients:
        raise SystemExit(
            "该订阅没有收件人：请在 config.toml 的 recipients 里填写，"
            "或设置 MAIL_TO 环境变量"
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"文献速递 <{user}>"
    msg["To"] = ", ".join(recipients)
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context) as smtp:
            smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=TIMEOUT) as smtp:
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.login(user, password)
            smtp.send_message(msg)


# --------------------------------------------------------------------------- #
def load_config(path: str) -> dict:
    if not os.path.exists(path):
        raise SystemExit(
            f"找不到配置文件：{path}\n"
            "第一次使用请先运行配置向导：Windows 双击 setup.bat，"
            "或运行 python setup.py"
        )
    with open(path, "rb") as f:
        return tomllib.load(f)


def load_secrets(path: str) -> dict:
    """读取与 config.toml 同目录的 secrets.toml（不存在就返回空）。"""
    if not os.path.exists(path):
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def smtp_settings(secrets: dict) -> dict:
    """环境变量优先，其次 secrets.toml，最后用 163 默认值。"""
    s = secrets.get("smtp", {}) or {}
    user = str(os.environ.get("SMTP_USER") or s.get("user", "")).strip()
    password = str(os.environ.get("SMTP_PASS") or s.get("password", "")).strip()
    host = (
        str(os.environ.get("SMTP_HOST") or s.get("host", "")).strip() or "smtp.163.com"
    )
    port_raw = os.environ.get("SMTP_PORT") or s.get("port") or 465
    try:
        port = int(port_raw)
    except (TypeError, ValueError):
        port = 465
    return {"user": user, "password": password, "host": host, "port": port}


SEARCH_KEYS = (
    "journals",
    "keywords",
    "keyword_mode",
    "lookback_days",
    "max_results",
    "pub_types",
    "exclude_pub_types",
)


def merge_search(base: dict, sub: dict) -> dict:
    """以 [search] 为默认值，用订阅自己的同名项覆盖。"""
    merged = {k: base[k] for k in SEARCH_KEYS if k in base}
    for key in SEARCH_KEYS:
        if key in sub:
            merged[key] = sub[key]
    return merged


def resolve_subscriptions(cfg: dict) -> list[dict]:
    """把 [search] 全局默认 + [[subscriptions]] 解析成待执行的任务列表。

    没有 [[subscriptions]] 时退化为旧版单订阅配置：[search] + MAIL_TO。
    """
    search = cfg.get("search", {})
    email_cfg = cfg.get("email", {})
    raw_subs = cfg.get("subscriptions") or []

    if not raw_subs:
        raw_subs = [{"name": "default"}]

    env_recipients = [
        x.strip() for x in os.environ.get("MAIL_TO", "").split(",") if x.strip()
    ]

    subs = []
    for i, raw in enumerate(raw_subs, 1):
        name = str(raw.get("name") or f"sub{i}").strip() or f"sub{i}"
        recipients = [
            str(x).strip() for x in raw.get("recipients", []) if str(x).strip()
        ]
        if not recipients:
            # 兼容旧用法：订阅没写收件人时，沿用 MAIL_TO
            recipients = env_recipients
        subs.append(
            {
                "name": name,
                "search": merge_search(search, raw),
                "recipients": recipients,
                "subject_prefix": raw.get("subject_prefix")
                or email_cfg.get("subject_prefix", "[文献速递]"),
                "send_when_empty": bool(
                    raw.get("send_when_empty", email_cfg.get("send_when_empty", True))
                ),
            }
        )
    return subs


def write_html(path: str, html_body: str, name: str, multiple: bool) -> str:
    """多个订阅写同一个 --out 时，按订阅名加后缀，避免互相覆盖。"""
    if multiple:
        stem, ext = os.path.splitext(path)
        path = f"{stem}-{name}{ext or '.html'}"
    with open(path, "w", encoding="utf-8") as f:
        f.write(html_body)
    return path


def send_test_mail(smtp_cfg: dict, subs: list[dict]) -> None:
    for sub in subs:
        if not sub["recipients"]:
            raise SystemExit(
                f"订阅 {sub['name']!r} 没有收件人，请先运行配置向导（setup.bat）"
            )
        subject = f"{sub['subject_prefix']} 配置测试"
        text = (
            "这是一封配置测试邮件。\n\n"
            f"订阅：{sub['name']}\n"
            "收到这封邮件说明发件邮箱和收件地址都配置正确。\n"
        )
        html_body = (
            '<html><body style="font-family:sans-serif;">'
            "<h2>✅ 配置测试成功</h2>"
            f"<p>订阅：{html.escape(sub['name'])}</p>"
            "<p>收到这封邮件说明发件邮箱和收件地址都配置正确。</p>"
            "</body></html>"
        )
        send_email(subject, text, html_body, sub["recipients"], smtp_cfg)
        print(
            f"[{sub['name']}] 测试邮件已发送 -> {', '.join(sub['recipients'])}",
            file=sys.stderr,
        )


def run_one(
    sub: dict, args: argparse.Namespace, multiple: bool, smtp_cfg: dict
) -> None:
    name = sub["name"]
    search = sub["search"]
    days = args.days if args.days is not None else int(search.get("lookback_days", 7))
    end = dt.date.today()
    start = end - dt.timedelta(days=days)

    try:
        query = build_query(search, start, end)
    except SystemExit as exc:
        raise SystemExit(f"订阅 {name!r}: {exc}") from None
    print(f"[{name}] query: {query}", file=sys.stderr)

    pmids, total = esearch(query, int(search.get("max_results", 150)))
    items = esummary(pmids)
    print(f"[{name}] 命中 {total} 篇，拉取 {len(items)} 篇", file=sys.stderr)

    if not items and not sub["send_when_empty"]:
        print(f"[{name}] 无结果且 send_when_empty=false，跳过", file=sys.stderr)
        return

    subject = make_subject(items, total, sub["subject_prefix"])
    text = render_text(items, start, end, total)
    html_body = render_html(items, start, end, total)

    if args.out:
        path = write_html(args.out, html_body, name, multiple)
        print(f"[{name}] HTML 已写入 {path}", file=sys.stderr)

    if args.dry_run:
        print(f"\n===== 订阅：{name} =====")
        print(text)
        return

    send_email(subject, text, html_body, sub["recipients"], smtp_cfg)
    print(
        f"[{name}] 已发送: {subject} -> {', '.join(sub['recipients'])}",
        file=sys.stderr,
    )


def main() -> None:
    # Windows 终端默认 cp936，统一成 UTF-8，避免本地运行时中文乱码
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="每周文献速递（本地便携版）")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="config.toml 路径")
    parser.add_argument("--days", type=int, help="覆盖所有订阅的 lookback_days")
    parser.add_argument("--dry-run", action="store_true", help="只抓取并输出，不发邮件")
    parser.add_argument("--out", help="把 HTML 写到指定文件（多订阅时自动加订阅名后缀）")
    parser.add_argument("--only", help="只运行指定 name 的订阅")
    parser.add_argument(
        "--test-mail", action="store_true", help="只发一封配置测试邮件，不检索文献"
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    secrets_path = os.path.join(
        os.path.dirname(os.path.abspath(args.config)), "secrets.toml"
    )
    smtp_cfg = smtp_settings(load_secrets(secrets_path))
    subs = resolve_subscriptions(cfg)

    if args.only:
        subs = [s for s in subs if s["name"] == args.only]
        if not subs:
            raise SystemExit(f"config.toml 中没有 name 为 {args.only!r} 的订阅")

    if args.test_mail:
        send_test_mail(smtp_cfg, subs)
        return

    multiple = len(subs) > 1
    for sub in subs:
        run_one(sub, args, multiple, smtp_cfg)

    if args.dry_run:
        print(f"\n[dry-run] 未发送邮件（共 {len(subs)} 个订阅）", file=sys.stderr)


if __name__ == "__main__":
    main()
