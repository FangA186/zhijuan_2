"""Explicit resolver choice with public-address validation and bounded DNS calls."""
import ipaddress
import http.client
import json
import os
from queue import Empty, Queue
import socket
from threading import BoundedSemaphore, Thread
import time
from urllib.parse import urlencode


def _cloudflare_addresses(host: str, timeout: float) -> list[str]:
    # Explicit deployment choice, never an automatic fallback after private DNS.
    from .secure_fetch import _PinnedConnection
    deadline = time.monotonic() + timeout
    addresses = []
    try:
        return [str(ipaddress.ip_address(host))]
    except ValueError:
        pass
    for record_type in (1, 28):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError('原卷域名解析超时')
        connection = _PinnedConnection('cloudflare-dns.com', 443, '1.1.1.1', True, remaining)
        try:
            query = urlencode({'name': host, 'type': record_type})
            connection.request('GET', '/dns-query?' + query, headers={'Accept': 'application/dns-json'})
            with connection.getresponse() as response:
                body = response.read(65537)
                if response.status != 200 or len(body) > 65536:
                    raise ValueError('受信DNS服务响应异常')
                payload = json.loads(body)
                if not isinstance(payload, dict) or payload.get('Status') != 0 or payload.get('TC') is not False:
                    raise ValueError('受信DNS解析失败或返回截断结果')
                records = payload.get('Answer', [])
                if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
                    raise ValueError('受信DNS记录格式不合法')
                addresses.extend(item['data'] for item in records
                                 if item.get('type') == record_type)
        except (OSError, http.client.HTTPException, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError('受信DNS服务不可用') from exc
        finally:
            connection.finish()
    return addresses

# ponytail: four pending OS resolutions; use an async resolver if concurrency grows.
_DNS_SLOTS = BoundedSemaphore(4)


def _resolve(host: str, port: int, timeout: float):
    if not _DNS_SLOTS.acquire(blocking=False):
        raise ValueError('域名解析繁忙，请稍后重试')
    results = Queue(maxsize=1)

    def run():
        try:
            results.put(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
        except Exception as exc:
            results.put(exc)
        finally:
            _DNS_SLOTS.release()

    Thread(target=run, daemon=True).start()
    try:
        result = results.get(timeout=timeout)
    except Empty as exc:
        raise ValueError('原卷域名解析超时') from exc
    if isinstance(result, Exception):
        raise ValueError('原卷来源域名解析失败') from result
    return result


def public_addresses(host: str, port: int, timeout: float) -> list[str]:
    if '%' in host or host.rstrip('.').lower() == 'localhost':
        raise ValueError('不允许访问本机或带作用域的网络地址')
    mode = os.getenv('ZHIJUAN_TEMPLATE_DNS_MODE', 'system')
    if mode == 'system':
        addresses = [answer[4][0] for answer in _resolve(host, port, timeout)]
    elif mode == 'cloudflare':
        addresses = _cloudflare_addresses(host, timeout)
    else:
        raise ValueError('未支持的受信DNS配置')
    addresses = list(dict.fromkeys(addresses))
    if not addresses:
        raise ValueError('原卷来源没有可用网络地址')
    for address in addresses:
        ip = ipaddress.ip_address(address)
        effective = ip.ipv4_mapped if isinstance(ip, ipaddress.IPv6Address) else None
        if isinstance(ip, ipaddress.IPv6Address):
            effective = effective or ip.sixtofour
            if ip in ipaddress.ip_network('64:ff9b::/96'):
                effective = ipaddress.ip_address(ip.packed[-4:])
            if ip.teredo is not None:
                raise ValueError('不支持非公网保证的Teredo地址')
        if not ip.is_global or ip.is_multicast or (
                effective is not None and (not effective.is_global or effective.is_multicast)):
            raise ValueError('原卷来源包含非公网地址')
    return sorted(addresses, key=lambda address: ipaddress.ip_address(address).version)
