import unittest
from unittest.mock import patch
import httpx
from services.web_materials import provider


class WebMaterialsTests(unittest.TestCase):
    def test_documented_requests_and_billable_nonempty_results(self):
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-only"}), patch.object(httpx, "post") as post:
            post.return_value = httpx.Response(200, json={"results": [
                {"title":"官方说明","url":"https://example.org/notice","summary":"考试时间"}]})
            items, billed = provider.call("search","考纲")
            self.assertEqual(items[0]["text"], "考试时间")
            self.assertTrue(billed)
            self.assertEqual(post.call_args.args[0], "https://api.deepseek.com/v1/tools/search")
            self.assertEqual(post.call_args.kwargs["json"], {"query":"考纲","need_content":True,"count":5})
            post.return_value = httpx.Response(200, json={"results":[]})
            self.assertEqual(provider.call("search","无结果"), ([],False))
            post.return_value = httpx.Response(200, json={"title":"正文","content":"字"*12001})
            items, billed = provider.call("fetch","https://example.org/notice")
            self.assertTrue(items[0]["truncated"] and billed)
            self.assertEqual(post.call_args.kwargs["json"], {"url":"https://example.org/notice"})

    def test_refusals_and_unknown_results(self):
        for url in ["file:///tmp/test", "http://127.0.0.1/test", "https://example.org/?token=test",
                    "https://user:pass@example.org/page"]:
            with self.assertRaises(provider.ToolFailure):
                provider.checked_value("fetch",url)
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-only"}), patch.object(httpx,"post") as post:
            post.side_effect = httpx.ReadTimeout("timeout")
            with self.assertRaises(provider.ToolFailure) as failure:
                provider.call("fetch","https://example.org/page")
            self.assertTrue(failure.exception.uncertain)
            post.assert_called_once()
