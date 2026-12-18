"""Create a reusable, source-traceable JSONL corpus for RAG."""
import argparse
import hashlib
import json
from pathlib import Path


def load_manifest(path):
    if not path:
        return {}
    meta = {}
    with path.open(encoding='utf-8-sig') as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            url = row.get('saved_url') or row.get('url')
            if url:
                meta[url] = {
                    k: row[k]
                    for k in ('topic', 'publisher', 'rights', 'published')
                    if row.get(k) is not None
                }
    return meta


def chunks(paths, max_chars=1000, overlap=0, min_chars=0, manifest=None, topic=None, stats=None):
    if max_chars < 1:
        raise ValueError('max_chars must be >= 1')
    if overlap < 0 or overlap >= max_chars:
        raise ValueError('overlap must be in [0, max_chars)')
    meta_map = load_manifest(manifest)
    seen = set()
    if stats is None:
        stats = {}
    stats.update(inputs=0, empty=0, duplicate=0, short=0, chunks=0)
    min_split = max(1, max_chars // 2)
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
                extra = dict(meta_map.get(source, {}))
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
                    start = max(start + 1, end - overlap) if overlap else end


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--max-chars', type=int, default=1000, help='Maximum characters per chunk (default: 1000)')
    parser.add_argument('--overlap', type=int, default=0, help='Overlap characters between consecutive chunks (default: 0)')
    parser.add_argument('--min-chars', type=int, default=0, help='Skip documents shorter than this length (default: 0)')
    parser.add_argument('--manifest', type=Path, help='Optional sources.jsonl to attach topic/publisher/rights/published')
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
