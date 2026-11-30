"""Bounded public-network GET with DNS pinned through the actual connection."""
from dataclasses import dataclass
import http.client
import math
import socket
import ssl
from threading import Timer
import time
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from .secure_dns import public_addresses


@dataclass(frozen=True)
class FetchedResource:
    final_url: str
    content_type: str
    body: bytes
    status_code: int


class _PinnedConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, address: str, tls: bool, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self.address = address
        self.tls = tls
        self.network_socket = None
        self.expired = False
        self.watchdog = Timer(timeout, self._abort)
        self.watchdog.daemon = True
        self.watchdog.start()

    def _abort(self):
        self.expired = True
        if self.network_socket is not None:
            try:
                self.network_socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def finish(self):
        self.watchdog.cancel()
        self.close()

    def connect(self):
        # Numeric addresses prevent a second hostname lookup (DNS rebinding).
        if self.expired:
            raise TimeoutError('fetch deadline expired before connect')
        family = socket.AF_INET6 if ':' in self.address else socket.AF_INET
        transport = socket.socket(family, socket.SOCK_STREAM)
        try:
            self.network_socket = transport
            transport.settimeout(self.timeout)
            transport.connect((self.address, self.port))
            if self.tls:
                transport = ssl.create_default_context().wrap_socket(
                    transport, server_hostname=self.host, do_handshake_on_connect=False)
                self.network_socket = transport
                transport.do_handshake()
            self.sock = self.network_socket = transport
        except Exception:
            transport.close()
            raise


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ValueError('原卷获取超时')
    return remaining


def fetch_url(url: str, *, max_bytes: int, allowed_mime: tuple[str, ...],
              timeout_seconds: float = 10, max_redirects: int = 5) -> FetchedResource:
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError('原卷大小限制必须为正整数')
    if type(max_redirects) is not int or not 0 <= max_redirects <= 10:
        raise ValueError('重定向次数限制不合法')
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError('原卷获取时限不合法')
    allowed = {mime.lower().strip() for mime in allowed_mime}
    if not allowed:
        raise ValueError('必须明确允许的文件类型')
    deadline = time.monotonic() + timeout_seconds
    current = url
    for redirect in range(max_redirects + 1):
        if not isinstance(current, str) or len(current) > 8192 or any(ord(c) < 32 for c in current):
            raise ValueError('原卷来源地址不合法')
        try:
            parsed = urlsplit(current)
            host = parsed.hostname
            port = parsed.port if parsed.port is not None else (443 if parsed.scheme == 'https' else 80)
        except ValueError as exc:
            raise ValueError('原卷来源地址不合法') from exc
        if parsed.scheme not in {'http', 'https'} or not host or parsed.username is not None or port == 0:
            raise ValueError('原卷来源必须是无认证信息的HTTP或HTTPS地址')
        parsed = parsed._replace(path=quote(parsed.path, safe="/%:@!$&'()*+,;=-._~"),
                                 query=quote(parsed.query, safe="/?%:@!$&'()*+,;=-._~"))
        addresses = public_addresses(host, port, _remaining(deadline))
        current = urlunsplit(parsed._replace(fragment=''))
        connection = _PinnedConnection(host, port, addresses[0], parsed.scheme == 'https',
                                       _remaining(deadline))
        try:
            path = urlunsplit(('', '', parsed.path or '/', parsed.query, ''))
            connection.request('GET', path, headers={
                'User-Agent': 'Zhijuan-Template-Fetch/1', 'Accept-Encoding': 'identity',
            })
            with connection.getresponse() as response:
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.getheader('Location')
                    if not location or redirect == max_redirects:
                        raise ValueError('原卷重定向无效或超过次数限制')
                    current = urljoin(current, location)
                    continue
                if response.status != 200:
                    raise ValueError(f'原卷来源返回HTTP {response.status}')
                content_type = (response.getheader('Content-Type') or '').split(';')[0].strip().lower()
                if content_type not in allowed:
                    raise ValueError('原卷文件类型不在允许范围')
                if response.getheader('Content-Encoding', 'identity').lower() != 'identity':
                    raise ValueError('原卷来源使用了未支持的压缩传输')
                length = response.getheader('Content-Length')
                if length is not None and (len(length) > 20 or not length.isdigit()):
                    raise ValueError('原卷长度声明不合法')
                if length is not None and int(length) > max_bytes:
                    raise ValueError('原卷文件超过大小限制')
                body = bytearray()
                while True:
                    connection.network_socket.settimeout(_remaining(deadline))
                    chunk = response.read1(min(65536, max_bytes + 1 - len(body)))
                    if not chunk:
                        break
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        raise ValueError('原卷文件超过大小限制')
                _remaining(deadline)
                if not body or (length is not None and int(length) != len(body)):
                    raise ValueError('原卷为空或响应不完整')
                return FetchedResource(current, content_type, bytes(body), response.status)
        except (OSError, http.client.HTTPException) as exc:
            raise ValueError('原卷网络获取失败，未取得完整文件') from exc
        finally:
            connection.finish()
    raise ValueError('原卷重定向超过次数限制')
