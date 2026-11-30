"""Official DeepSeek Search/Fetch JSON endpoints; no model or automatic retry."""
import ipaddress
import os
import re
from typing import Literal
from urllib.parse import urlsplit
import httpx
from services.template_search.records import _display_url

Operation = Literal["search", "fetch"]
TEXT_LIMIT = 12000


class ToolFailure(Exception):
    def __init__(self, status, message, *, uncertain=False):
        super().__init__(message)
        self.status = status
        self.uncertain = uncertain


def public_url(value):
    if not isinstance(value, str) or re.search(r"[\s\\\x00-\x1f]", value):
        return None
    normalized = _display_url(value)
    if not normalized:
        return None
    host = urlsplit(normalized).hostname
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not host or "." not in host or host.rstrip(".").endswith((".localhost", ".local", ".internal")):
            return None
        try:
            labels = host.encode("idna").decode().rstrip(".").split(".")
        except UnicodeError:
            return None
        if not labels[-1][0:1].isalpha() or not all(re.fullmatch(r"[A-Za-z0-9-]{1,63}", label) for label in labels):
            return None
    else:
        if not address.is_global:
            return None
    return normalized


def checked_value(operation, value):
    value = value.strip()
    if operation == "search":
        if not 1 <= len(value) <= 128:
            raise ToolFailure(422, "请输入 1 至 128 个字符的搜索词")
    elif len(value) > 8192 or not (value := public_url(value)):
        raise ToolFailure(422, "请输入不含凭据的公开 HTTP 或 HTTPS 网页地址")
    return value


def source(title, url, content, date=None):
    text = content.strip() if isinstance(content, str) else ""
    return {"title": str(title or urlsplit(url).hostname)[:300], "url": url,
            "text": text[:TEXT_LIMIT], "truncated": len(text) > TEXT_LIMIT,
            "date": date[:10] if isinstance(date, str) else ""}


def call(operation: Operation, value: str):
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not key:
        raise ToolFailure(503, "本机服务尚未配置 DeepSeek 官方 API Key")
    body = {"query": value, "count": 5, "need_content": True} if operation == "search" else {"url": value}
    try:
        response = httpx.post("https://api.deepseek.com/v1/tools/" + operation,
                              headers={"Authorization": "Bearer " + key}, json=body,
                              timeout=25, follow_redirects=False)
    except httpx.HTTPError as exc:
        raise ToolFailure(502, "DeepSeek 请求结果未知，未自动重试", uncertain=True) from exc
    if response.status_code != 200:
        message = {401: "DeepSeek 官方密钥无效", 402: "DeepSeek 账户余额不足", 403: "网页访问被拒绝",
                   404: "网页没有可抓取的正文", 429: "DeepSeek 请求过于频繁"}.get(
                       response.status_code, "DeepSeek 未完成本次请求")
        raise ToolFailure(response.status_code if 400 <= response.status_code < 600 else 502, message)
    try:
        data = response.json()
        if operation == "fetch":
            if not isinstance(data["content"], str):
                raise ValueError()
            item = source(data.get("title"), value, data["content"])
            return ([item] if item["text"] else []), bool(data["content"].strip())
        rows = data["results"]
        if not isinstance(rows, list):
            raise ValueError()
        items = []
        for row in rows[:5]:
            url = public_url(row.get("url"))
            if url:
                items.append(source(row.get("title"), url, row.get("content") or row.get("summary")
                                    or row.get("snippet"), row.get("date")))
        return items, bool(rows)
    except (AttributeError, TypeError, KeyError, ValueError) as exc:
        raise ToolFailure(502, "DeepSeek 返回的数据无效，计费结果待核对", uncertain=True) from exc
