import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch

from requests import Response

from src.collect import collect


def response(text='', status=200):
    result = Response()
    result.status_code = status
    result.headers['Content-Type'] = 'text/html; charset=utf-8'
    result._content = text.encode()
    return result


def source(url, **options):
    return {'url': url, 'status': 'ready', 'kind': 'html', **options}


@patch('src.crawl.time.sleep')
@patch('src.crawl.requests.Session.get')
class CollectTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.manifest = Path(folder.name) / 'sources.jsonl'

    def run_batch(self, *rows):
        self.manifest.write_text(''.join(json.dumps(row) + '\n' for row in rows))
        return collect(self.manifest)

    def output(self, name):
        path = self.manifest.parent / 'collected' / name
        return [json.loads(line) for line in path.read_text().splitlines()]

    def test_review_scope_and_dedup(self, get, sleep):
        html = '<title>测试</title><article>无关</article><main><pre><span>x</span> = 1</pre></main>'
        get.side_effect = [response('User-agent: *\nDisallow: /private\nCrawl-delay: 3'),
                           response(html), response(html), response('<main> </main>')]
        counts = self.run_batch(
            source('https://example.org/a', status='metadata'),
            source('https://example.org/a', kind='pdf'),
            source('https://EXAMPLE.org:443/a#part', lang='zh', selector='main'),
            source('https://example.org/a'),
            source('https://example.org/a?v=1', selector='main'),
            source('https://example.org/private'),
            source('https://example.org/empty'))
        self.assertEqual(counts, {'saved': 1, 'skipped': 4, 'duplicate': 2})
        self.assertEqual([args.args[0] for args in get.call_args_list], [
            'https://example.org/robots.txt', 'https://example.org/a',
            'https://example.org/a?v=1', 'https://example.org/empty'])
        self.assertEqual(sleep.call_args_list, [call(3)] * 3)
        self.assertEqual(self.output('pages.jsonl'), [dict(
            title='测试', url='https://example.org/a', text='x = 1', lang='zh')])
        self.assertEqual(self.output('results.jsonl')[4]['duplicate_of'], 'https://example.org/a')
        with self.assertRaises(FileExistsError):
            collect(self.manifest)

    def test_limit_one_origin_and_continue_elsewhere(self, get, sleep):
        get.side_effect = [response(), response(status=429), response(status=404),
                           response(status=302), response('<main>ok</main>')]
        counts = self.run_batch(
            source('https://a.test/start'), source('https://a.test/other'),
            source('https://b.test/redirect'), source('https://b.test/content'))
        self.assertEqual(counts, {'failed': 2, 'skipped': 1, 'saved': 1})
        self.assertEqual(self.output('pages.jsonl')[0]['url'], 'https://b.test/content')
        self.assertTrue(all(not item.kwargs['allow_redirects'] for item in get.call_args_list))

    def test_invalid_targets_make_no_requests(self, get, sleep):
        counts = self.run_batch(source('file:///tmp/a'), source('http://127.0.0.1/'),
                                source('http://[::1]/'), source('https://user@example.org/'),
                                source('https://a.test/', status='blocked'))
        self.assertEqual(counts, {'failed': 4, 'skipped': 1})
        get.assert_not_called()

    def test_quarantines_verification_pages_and_copyright_disputes(self, get, sleep):
        get.side_effect = [
            response(),
            response('<h1>Checking your browser</h1>'),
            response('<title>Just a moment...</title><form id="challenge-form"></form>'),
            response('<main><div class="ambox">本条目疑似侵犯著作权。</div><p>待核对正文</p></main>'),
            response('<main><h1>Checking your browser version</h1><p>Open the Help menu.</p></main>'),
        ]
        urls = [f'https://example.org/{path}' for path in ('check', 'challenge', 'rights', 'guide')]
        counts = self.run_batch(*(source(url, exclude='.ambox') for url in urls))
        self.assertEqual(counts, {'skipped': 3, 'saved': 1})
        self.assertEqual([row['url'] for row in self.output('pages.jsonl')], [urls[-1]])
        results = self.output('results.jsonl')
        for row in results[:2]:
            self.assertIn('访问验证', row['collection_reason'])
        self.assertIn('疑似侵犯著作权', results[2]['collection_reason'])

    def test_retries_url_when_first_selector_has_no_content(self, get, sleep):
        html = '<main>正文</main>'
        get.side_effect = [response(), response(html), response(html)]
        counts = self.run_batch(
            source('https://EXAMPLE.org:443/guide#anchor', selector='.missing'),
            source('https://example.org/guide', selector='main'),
            source('https://example.org/guide'))
        self.assertEqual(counts, {'skipped': 1, 'saved': 1, 'duplicate': 1})
        results = self.output('results.jsonl')
        self.assertEqual(results[2]['duplicate_of'], results[1]['saved_url'])
        self.assertEqual(self.output('pages.jsonl')[0]['text'], '正文')
        self.assertEqual(get.call_count, 3)
