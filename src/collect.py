"""Collect reviewed HTML sources from one DataClaw topic search."""

import argparse
import hashlib
import ipaddress
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import requests
from soupsieve import SelectorSyntaxError

from .crawl import Site, SkippedPage, extract


def page_url(value):
    parts = urlsplit(value.strip())
    host = (parts.hostname or '').rstrip('.')
    if (parts.scheme not in ('https', 'http') or not host or parts.username is not None
            or '\\' in parts.netloc or '%' in parts.netloc):
        raise ValueError('需要无凭据的公开 HTTP(S) 网址')
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if '.' not in host or host.endswith(('.local', '.localhost')) or host.split('.')[-1].isdigit():
            raise ValueError('跳过本地地址')
    else:
        if not address.is_global or address.is_multicast:
            raise ValueError('跳过非公网 IP')
    port = parts.port
    if port == (443 if parts.scheme == 'https' else 80):
        port = None
    name = f'[{host}]' if ':' in host else host
    return parts._replace(netloc=f'{name}:{port}' if port else name,
                          path=parts.path or '/', fragment='').geturl()


def collect_rows(sources, session, pages):
    sites = {}
    stopped = {}
    collected_urls = {}
    texts = {}
    for source in sources:
        if source.get('status') != 'ready' or source.get('kind') != 'html':
            yield dict(source, collection='skipped', collection_reason='仅采集 ready HTML')
            continue
        try:
            url = page_url(source['url'])
            origin = urlsplit(url)[:2]
            if url in collected_urls:
                yield dict(source, collection='duplicate', collection_reason='重复网址',
                           duplicate_of=collected_urls[url])
                continue
            if origin in stopped:
                raise SkippedPage(stopped[origin])
            if origin not in sites:
                sites[origin] = Site(session, url)
            page = sites[origin].read(url)
            record = extract(page, url, source.get('selector'), source.get('lang'), source.get('exclude'))
        except SkippedPage as error:
            yield dict(source, collection='skipped', collection_reason=str(error))
            continue
        except requests.HTTPError as error:
            if error.response.status_code in (403, 429):
                stopped[origin] = f'同站收到 HTTP {error.response.status_code}，停止采集'
            yield dict(source, collection='failed', collection_reason=str(error))
            continue
        except (requests.RequestException, ValueError, SelectorSyntaxError) as error:
            yield dict(source, collection='failed', collection_reason=str(error))
            continue

        digest = hashlib.sha256(record['text'].encode('utf-8')).digest()
        if digest in texts:
            collected_urls[url] = texts[digest]
            yield dict(source, collection='duplicate', collection_reason='重复正文', duplicate_of=texts[digest])
            continue
        print(json.dumps(record, ensure_ascii=False), file=pages)
        texts[digest] = url
        collected_urls[url] = url
        result = dict(source, collection='saved', saved_url=url)
        if 'notices' in record:
            result['notices'] = record['notices']
        yield result


def collect(manifest):
    sources = []
    with manifest.open(encoding='utf-8-sig') as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get('url'), str):
                raise ValueError(f'清单第 {number} 行缺少网址')
            for key in ('selector', 'lang', 'exclude'):
                if row.get(key) is not None and not isinstance(row[key], str):
                    raise ValueError(f'清单第 {number} 行的 {key} 应为字符串')
            sources.append(row)

    folder = manifest.parent / 'collected'
    folder.mkdir(exist_ok=False)
    counts = Counter()
    with (requests.Session() as session,
          (folder / 'pages.jsonl').open('x', encoding='utf-8') as pages,
          (folder / 'results.jsonl').open('x', encoding='utf-8') as results):
        for row in collect_rows(sources, session, pages):
            counts[row['collection']] += 1
            print(json.dumps(row, ensure_ascii=False), file=results)
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='本批已核实的 sources.jsonl')
    args = parser.parse_args()
    print(json.dumps(collect(args.manifest)))
