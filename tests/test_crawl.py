import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from requests import Response
from src.crawl import crawl


class CrawlTest(unittest.TestCase):
    @patch('src.crawl.time.sleep')
    @patch('src.crawl.requests.Session.get')
    def test_scope(self, get, sleep):
        def response(text):
            result = Response()
            result.status_code = 200
            result.headers['Content-Type'] = 'text/html; charset=utf-8'
            result._content = text.encode()
            return result

        get.side_effect = [
            response('User-agent: *\nDisallow: /private'),
            response('<title>首页</title><nav><a href="https://other.test/">外部</a>'
                     '<a href="/private">禁用</a><a href="/2">下一页</a></nav>'
                     '<article>第一段<script>ignore</script><p>第二段</p></article>'),
            response('<main>下一篇</main>')]
        with TemporaryDirectory(dir='.') as tmp:
            path = Path(tmp) / 'result'
            crawl('https://example.test/', 5, path, lang='zh')
            rows = list(map(json.loads, path.read_text().splitlines()))
            self.assertEqual(rows[0]['lang'], 'zh')
            self.assertEqual([r['text'] for r in rows], ['第一段\n第二段', '下一篇'])
            self.assertEqual(get.call_args.args[0], 'https://example.test/2')
            self.assertEqual(get.call_count, 3)
