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

    def test_noise_and_exclude_stripping(self):
        from bs4 import BeautifulSoup
        from src.crawl import extract

        html = (
            '<title>词条</title><main>'
            '<div class="ambox">版权提示</div>'
            '<p>核心正文<span class="mw-editsection">[编辑]</span></p>'
            '<div class="promo-banner">推广</div>'
            '<div class="reflist">参考文献 1</div>'
            '<footer>页脚</footer>'
            '</main>'
        )
        rec = extract(BeautifulSoup(html, 'html.parser'), 'https://example.test/doc',
                      selector='main', lang='zh', exclude='.promo-banner')
        self.assertEqual(rec['text'], '核心正文')
        self.assertEqual(rec['lang'], 'zh')
        self.assertEqual(rec['notices'], ['版权提示'])

    def test_preserves_selected_content_and_falls_back_from_empty_article(self):
        from bs4 import BeautifulSoup
        from src.crawl import extract

        for markup, selector in [
            ('<main><aside id="notes"><p>有效正文</p></aside></main>', '#notes'),
            ('<article><nav>导航</nav></article><main>有效正文</main>', None),
        ]:
            with self.subTest(selector=selector):
                page = BeautifulSoup(markup, 'html.parser')
                rec = extract(page, 'https://example.test/doc', selector=selector)
                self.assertEqual(rec['text'], '有效正文')
