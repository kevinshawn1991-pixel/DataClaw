import argparse
import json
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


def crawl(start, limit, output, selector=None, lang=None):
    origin = urlsplit(start)
    if origin.scheme not in ('http', 'https') or not origin.hostname or limit < 1:
        raise ValueError('请指定 HTTP(S) 网址和正整数页数')
    session = requests.Session()
    agent = 'DataClaw'
    session.headers['User-Agent'] = agent + '/1.0'

    def fetch(url):
        response = session.get(url, timeout=20, allow_redirects=False)
        if 300 <= response.status_code < 400:
            raise ValueError(f'请直接使用跳转后的网址 {response.headers.get("Location")}')
        return response

    rules = RobotFileParser()
    robots = fetch(urljoin(start, '/robots.txt'))
    if robots.status_code != 404:
        robots.raise_for_status()
    rules.parse([] if robots.status_code == 404 else robots.text.splitlines())
    delay = max(1, rules.crawl_delay(agent) or 0)
    start = urldefrag(start).url
    queue = deque([start])
    seen = {start}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf8') as file:
        for _ in range(limit):
            if not queue:
                break
            url = queue.popleft()
            if not rules.can_fetch(agent, url):
                print('robots.txt 禁止访问', url)
                continue
            time.sleep(delay)
            response = fetch(url)
            response.raise_for_status()
            if 'text/html' not in response.headers.get('Content-Type', '').lower():
                continue
            page = BeautifulSoup(response.content, 'html.parser',
                                 from_encoding=requests.utils.get_encoding_from_headers(response.headers)
                                 if 'charset=' in response.headers.get('Content-Type', '').lower() else None)
            for link in page.select('a[href]'):
                target = urldefrag(urljoin(url, link['href'])).url
                if len(seen) >= limit:
                    break
                if target not in seen and urlsplit(target)[:2] == origin[:2]:
                    seen.add(target)
                    queue.append(target)
            for node in page.select('script, style, nav, noscript, template'):
                node.decompose()
            body = page.select_one(selector) if selector else (
                page.article or page.main or page.body)
            if body:
                title = page.title or page.h1
                record = dict(url=url, title=title.get_text(strip=True) if title else '',
                              text=body.get_text('\n', strip=True))
                if lang:
                    record["lang"] = lang
                file.write(json.dumps(record, ensure_ascii=False) + '\n')
                print('已保存', url)
            else:
                print('未匹配正文', url)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('url')
    parser.add_argument('--limit', type=int, default=1)
    parser.add_argument('--selector')
    parser.add_argument('--output', type=Path, default=Path('data/pages.jsonl'))
    parser.add_argument("--lang", help="Verified language for all pages in this batch")
    args = parser.parse_args()
    crawl(args.url, args.limit, args.output, args.selector, args.lang)
