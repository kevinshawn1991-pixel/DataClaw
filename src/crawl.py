import argparse
import json
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


class SkippedPage(ValueError):
    """The requested URL did not yield an eligible HTML page."""


class Site:
    """Reuse one origin's robots rules and pacing across approved URLs."""

    def __init__(self, session, start):
        self.origin = urlsplit(start)[:2]
        self.session = session
        self.agent = 'DataClaw'
        session.headers['User-Agent'] = self.agent + '/1.0'
        robots = self.fetch(urljoin(start, '/robots.txt'))
        if robots.status_code != 404:
            robots.raise_for_status()
        self.rules = RobotFileParser()
        self.rules.parse([] if robots.status_code == 404 else robots.text.splitlines())
        self.delay = max(1, self.rules.crawl_delay(self.agent) or 0)

    def fetch(self, url):
        if urlsplit(url)[:2] != self.origin:
            raise ValueError('网址与 robots.txt 不同源')
        response = self.session.get(url, timeout=20, allow_redirects=False)
        if 300 <= response.status_code < 400:
            raise ValueError(f'请直接使用跳转后的网址 {response.headers.get("Location")}')
        return response

    def read(self, url):
        if not self.rules.can_fetch(self.agent, url):
            raise SkippedPage('robots.txt 禁止访问')
        time.sleep(self.delay)
        response = self.fetch(url)
        response.raise_for_status()
        content_type = response.headers.get('Content-Type', '').lower()
        if 'text/html' not in content_type:
            raise SkippedPage('非 HTML 页面')
        encoding = None
        if 'charset=' in content_type:
            encoding = requests.utils.get_encoding_from_headers(response.headers)
        return BeautifulSoup(response.content, 'html.parser', from_encoding=encoding)


DEFAULT_NOISE = (
    'script, style, nav, noscript, template, footer, aside, [role="navigation"], '
    '.mw-editsection, .navbox, .reflist, .references, .ambox, .catlinks, .printfooter'
)


def extract(page, url, selector=None, lang=None, exclude=None):
    for node in page.select(DEFAULT_NOISE):
        node.decompose()
    if exclude:
        for node in page.select(exclude):
            node.decompose()
    body = page.select_one(selector) if selector else (page.article or page.main or page.body)
    if body:
        # Syntax highlighting often wraps each token in its own span.
        for block in body.select('pre'):
            block.string = block.get_text()
    text = body.get_text('\n', strip=True) if body else ''
    if not text:
        raise SkippedPage('未匹配正文')
    title = page.title or page.h1
    record = dict(url=url, title=title.get_text(strip=True) if title else '', text=text)
    if lang:
        record['lang'] = lang
    return record


def crawl(start, limit, output, selector=None, lang=None, exclude=None):
    origin = urlsplit(start)
    if origin.scheme not in ('http', 'https') or not origin.hostname or limit < 1:
        raise ValueError('请指定 HTTP(S) 网址和正整数页数')
    start = urldefrag(start).url
    queue = deque([start])
    seen = {start}
    output.parent.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session, output.open('x', encoding='utf8') as file:
        site = Site(session, start)
        for _ in range(limit):
            if not queue:
                break
            url = queue.popleft()
            try:
                page = site.read(url)
            except SkippedPage as error:
                print(error, url)
                continue
            for link in page.select('a[href]'):
                target = urldefrag(urljoin(url, link['href'])).url
                if len(seen) >= limit:
                    break
                if target not in seen and urlsplit(target)[:2] == origin[:2]:
                    seen.add(target)
                    queue.append(target)
            try:
                record = extract(page, url, selector, lang, exclude)
            except SkippedPage as error:
                print(error, url)
                continue
            file.write(json.dumps(record, ensure_ascii=False) + '\n')
            print('已保存', url)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('url')
    parser.add_argument('--limit', type=int, default=1)
    parser.add_argument('--selector')
    parser.add_argument('--exclude', help='CSS selector for extra non-content elements to strip')
    parser.add_argument('--output', type=Path, default=Path('data/pages.jsonl'))
    parser.add_argument("--lang", help="Verified language for all pages in this batch")
    args = parser.parse_args()
    crawl(args.url, args.limit, args.output, args.selector, args.lang, args.exclude)
