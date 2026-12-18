"""Create a reusable, source-traceable JSONL corpus for RAG."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit


def source_key(source):
    """Match collected HTTP(S) URLs while leaving other corpus IDs intact."""
    if isinstance(source, str):
        try:
            url = urlsplit(source.strip())
            if url.scheme in ('http', 'https') and url.hostname and url.username is None:
                default_port = 443 if url.scheme == 'https' else 80
                port = url.port if url.port is not None else default_port
                return url.scheme, url.hostname.rstrip('.'), port, url.path or '/', url.query
        except ValueError:
            pass
    return source


def load_manifest(path):
    if not path:
        return {}
    meta = {}
    with path.open(encoding='utf-8-sig') as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            collection = row.get('collection')
            if collection is not None and collection != 'saved':
                continue
            url = row.get('saved_url') or row.get('url')
            if url:
                key = source_key(url)
                priority = 2 if collection == 'saved' else int(row.get('status') == 'ready')
                if key in meta and meta[key][0] >= priority:
                    continue
                meta[key] = priority, {
                    k: row[k]
                    for k in ('topic', 'publisher', 'rights', 'published')
                    if row.get(k) is not None
                }
    return {key: values for key, (_, values) in meta.items()}


def chunks(paths, max_chars=1000, overlap=0, min_chars=0, manifest=None, topic=None, stats=None):
    if max_chars < 1:
        raise ValueError('max_chars must be >= 1')
    if overlap < 0 or overlap >= max_chars:
        raise ValueError('overlap must be in [0, max_chars)')
    if not 0 <= min_chars <= max_chars:
        raise ValueError('min_chars must be in [0, max_chars]')
    meta_map = load_manifest(manifest)
    seen = set()
    if stats is None:
        stats = {}
    stats.update(inputs=0, empty=0, duplicate=0, short=0, chunks=0)
    min_split = max(1, max_chars // 2, min_chars - 1)
    for path in paths:
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                if not line.strip():
                    continue
                stats['inputs'] += 1
                row = json.loads(line)
                source = row.get('url') or row['source']
                text = (row.get('text') or row.get('text_en') or '').strip()
                if not text:
                    stats['empty'] += 1
                    continue
                if len(text) < min_chars:
                    stats['short'] += 1
                    continue
                key = (source, row.get('id'), text)
                if key in seen:
                    stats['duplicate'] += 1
                    continue
                seen.add(key)
                digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
                extra = dict(meta_map.get(source_key(source), {}))
                if topic and 'topic' not in extra:
                    extra['topic'] = topic
                start = 0
                while start < len(text):
                    end = min(start + max_chars, len(text))
                    if end < len(text):
                        split = max(text.rfind(c, start + min_split, end) for c in '\n。！？. ')
                        if split >= 0:
                            end = split + 1
                    item = dict(
                        id=f'{digest}-{start}',
                        source=source,
                        title=row.get('title') or row.get('name', ''),
                        text=text[start:end],
                        original_id=row.get('id'),
                        lang=row.get('lang') or ('en' if 'text_en' in row else 'und'),
                        summary_zh=row.get('summary_zh', ''),
                        **extra,
                    )
                    stats['chunks'] += 1
                    yield item
                    if end >= len(text):
                        break
                    next_start = max(start + 1, end - overlap)
                    # Extend a short final chunk backward without discarding the tail.
                    start = min(next_start, len(text) - min_chars)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--max-chars', type=int, default=1000, help='Maximum characters per chunk (default: 1000)')
    parser.add_argument('--overlap', type=int, default=0, help='Overlap characters between consecutive chunks (default: 0)')
    parser.add_argument('--min-chars', type=int, default=0, help='Minimum chunk length; skip shorter documents (default: 0)')
    parser.add_argument('--manifest', type=Path, help='Optional results.jsonl or sources.jsonl with source metadata')
    parser.add_argument('--topic', help='Optional topic label when not provided by manifest')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    stats = {}
    with args.output.open('x', encoding='utf8') as out:
        for item in chunks(
            args.inputs,
            max_chars=args.max_chars,
            overlap=args.overlap,
            min_chars=args.min_chars,
            manifest=args.manifest,
            topic=args.topic,
            stats=stats,
        ):
            print(json.dumps(item, ensure_ascii=False), file=out)
    print(
        f"{stats['chunks']} chunks "
        f"(inputs={stats['inputs']}, empty={stats['empty']}, "
        f"duplicate={stats['duplicate']}, short={stats['short']})"
    )
