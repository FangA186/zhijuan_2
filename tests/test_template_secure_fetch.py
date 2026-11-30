"""Security regressions use controlled sockets and never contact real sources."""
import io
import socket
import time
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from services.template_search.secure_fetch import _PinnedConnection, fetch_url


def answers(*addresses):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (address, 443)) for address in addresses]


def response(body=b'%PDF-test', *, status=200, content_type='application/pdf', **headers):
    stream = io.BytesIO(body)
    result = Mock(status=status)
    values = {'Content-Type': content_type, **headers}
    result.getheader.side_effect = lambda name, default=None: values.get(name, default)
    result.read1.side_effect = stream.read
    result.__enter__ = Mock(return_value=result)
    result.__exit__ = Mock(return_value=False)
    return result


class SecureFetchTests(unittest.TestCase):
    def fetch(self, url='https://papers.example/paper.pdf', **options):
        return fetch_url(url, max_bytes=options.pop('max_bytes', 100),
                         allowed_mime=('application/pdf',), **options)

    def test_private_mixed_dns_and_ipv6_loopback_are_rejected(self):
        for addresses in [('127.0.0.1',), ('::1',), ('::ffff:127.0.0.1',),
                          ('93.184.216.34', '10.0.0.1'), ('169.254.169.254',),
                          ('2002:7f00:1::',), ('64:ff9b::7f00:1',), ('224.0.0.1',)]:
            with self.subTest(addresses=addresses), patch('socket.getaddrinfo', return_value=answers(*addresses)), \
                    patch('services.template_search.secure_fetch._PinnedConnection') as connection:
                with self.assertRaisesRegex(ValueError, '非公网'):
                    self.fetch()
                connection.assert_not_called()

    def test_redirect_revalidates_dns_and_blocks_private_target(self):
        with patch('socket.getaddrinfo', side_effect=[answers('93.184.216.34'), answers('10.0.0.1')]), \
                patch('services.template_search.secure_fetch._PinnedConnection') as connection:
            connection.return_value.getresponse.return_value = response(
                status=302, Location='https://internal.example/secret')
            with self.assertRaisesRegex(ValueError, '非公网'):
                self.fetch()
            self.assertEqual(connection.call_count, 1)

    def test_response_limits_mime_incomplete_and_redirect_limit(self):
        bad_responses = [response(b'12345', **{'Content-Length': '5'}), response(b'12345'),
                         response(content_type='text/html'), response(b'abc', **{'Content-Length': '4'}),
                         response(b''), response(status=302, Location='/again')]
        for item in bad_responses:
            with self.subTest(item=item), patch('socket.getaddrinfo', return_value=answers('93.184.216.34')), \
                    patch('services.template_search.secure_fetch._PinnedConnection') as connection:
                connection.return_value.getresponse.return_value = item
                with self.assertRaises(ValueError):
                    self.fetch(max_bytes=4, max_redirects=0)

    def test_success_uses_resolved_address_and_no_proxy_or_second_dns_lookup(self):
        with patch('socket.getaddrinfo', return_value=answers('93.184.216.34')) as dns, \
                patch('services.template_search.secure_fetch._PinnedConnection') as factory, \
                patch.dict('os.environ', {'HTTPS_PROXY': 'http://127.0.0.1:9999'}):
            factory.return_value.getresponse.return_value = response()
            got = self.fetch()
            self.assertEqual(got.body, b'%PDF-test')
            self.assertEqual(got.status_code, 200)
            self.assertEqual(factory.call_args.args[2], '93.184.216.34')
            dns.assert_called_once()
        transport, context = Mock(), Mock()
        with patch('socket.socket', return_value=transport), \
                patch('socket.getaddrinfo', side_effect=AssertionError('second DNS lookup')), \
                patch('ssl.create_default_context', return_value=context):
            connection = _PinnedConnection('papers.example', 443, '93.184.216.34', True, 2)
            connection.connect()
            transport.connect.assert_called_once_with(('93.184.216.34', 443))
            context.wrap_socket.assert_called_once_with(
                transport, server_hostname='papers.example', do_handshake_on_connect=False)
            connection.finish()
        with patch('socket.socket') as network:
            connection = _PinnedConnection('papers.example', 443, '93.184.216.34', True, 2)
            connection._abort()
            with self.assertRaises(TimeoutError):
                connection.connect()
            network.assert_not_called()
            connection.finish()

    def test_slow_dns_cannot_exceed_fetch_deadline(self):
        def slow_resolver(*args, **kwargs):
            time.sleep(0.15)
            return answers('93.184.216.34')
        started = time.monotonic()
        with patch('socket.getaddrinfo', side_effect=slow_resolver):
            with self.assertRaisesRegex(ValueError, '解析超时'):
                self.fetch(timeout_seconds=0.01)
        self.assertLess(time.monotonic() - started, 0.1)

    def test_dripping_http_headers_cannot_keep_request_alive(self):
        client, server = socket.socketpair()

        def send_headers():
            try:
                server.recv(4096)
                server.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nX-Slow:')
                for _ in range(60):
                    time.sleep(0.02)
                    server.sendall(b'x')
            except OSError:
                pass
            finally:
                server.close()

        def connect(connection):
            connection.sock = connection.network_socket = client

        sender = Thread(target=send_headers, daemon=True)
        sender.start()
        started = time.monotonic()
        with patch('socket.getaddrinfo', return_value=answers('93.184.216.34')), \
                patch.object(_PinnedConnection, 'connect', connect):
            with self.assertRaises(ValueError):
                self.fetch(timeout_seconds=0.05)
        self.assertLess(time.monotonic() - started, 0.5)
        sender.join(timeout=0.5)

    def test_invalid_url_and_expired_deadline_are_rejected(self):
        for url in ['file:///etc/passwd', 'https://user:secret@papers.example/a',
                    'https://papers.example/\nheader', 'http://localhost/a', 'https://papers.example:0/a']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.fetch(url)
        with patch('socket.getaddrinfo', return_value=answers('93.184.216.34')), \
                patch('services.template_search.secure_fetch.time.monotonic', side_effect=[1, 20]):
            with self.assertRaisesRegex(ValueError, '超时'):
                self.fetch(timeout_seconds=1)

    def test_explicit_doh_still_rejects_private_answers_and_unknown_mode(self):
        from services.template_search.secure_dns import public_addresses
        with patch.dict('os.environ', {'ZHIJUAN_TEMPLATE_DNS_MODE': 'cloudflare'}), \
                patch('services.template_search.secure_dns._cloudflare_addresses',
                      return_value=['93.184.216.34', '127.0.0.1']):
            with self.assertRaisesRegex(ValueError, '非公网'):
                public_addresses('papers.example', 443, 1)
        with patch.dict('os.environ', {'ZHIJUAN_TEMPLATE_DNS_MODE': 'untrusted'}):
            with self.assertRaisesRegex(ValueError, 'DNS配置'):
                public_addresses('papers.example', 443, 1)

    def test_unicode_file_paths_are_encoded_without_changing_existing_escapes(self):
        with patch('socket.getaddrinfo', return_value=answers('93.184.216.34')), \
                patch('services.template_search.secure_fetch._PinnedConnection') as factory:
            factory.return_value.getresponse.return_value = response()
            got = self.fetch('https://papers.example/语文%20试卷.pdf?地区=北京')
            request_path = factory.return_value.request.call_args.args[1]
            self.assertTrue(request_path.isascii())
            self.assertIn('%20', request_path)
            self.assertNotIn('%2520', request_path)
            self.assertEqual(got.final_url, 'https://papers.example' + request_path)


if __name__ == '__main__':
    unittest.main()
