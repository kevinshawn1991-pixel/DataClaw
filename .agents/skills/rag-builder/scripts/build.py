"""Create a reusable JSONL corpus from web pages or DataClaw exercise records."""
import argparse
import hashlib
import json
from pathlib import Path


def chunks(paths):
    seen = set()
    for path in paths:
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                row = json.loads(line)
                source = row.get('url') or row['source']
                text = (row.get('text') or row.get('text_en') or '').strip()
                key = (source, row.get('id'), text)
                if not text or key in seen:
                    continue
                seen.add(key)
                digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
                start = 0
                while start < len(text):
                    end = min(start + 1000, len(text))
                    if end < len(text):
                        split = max(text.rfind(c, start + 500, end) for c in '\n。！？. ')
                        if split >= 0:
                            end = split + 1
                    yield dict(id=f'{digest}-{start}', source=source,
                               title=row.get('title') or row.get('name', ''),
                               text=text[start:end], original_id=row.get('id'),
                               lang=row.get('lang') or ('en' if 'text_en' in row else 'und'),
                               summary_zh=row.get('summary_zh', ''))
                    start = end


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('inputs', nargs='+', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf8') as out:
        count = 0
        for count, item in enumerate(chunks(args.inputs), 1):
            print(json.dumps(item, ensure_ascii=False), file=out)
    print(f'{count} chunks')
