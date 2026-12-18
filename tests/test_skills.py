import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents/skills'


class Skills(unittest.TestCase):
    def test_metadata(self):
        for name in ['topic-search', 'source-discovery', 'web-crawler', 'rag-builder']:
            doc = (SKILLS / name / 'SKILL.md').read_text()
            self.assertTrue(doc.startswith(f'---\nname: {name}\ndescription: '))
            self.assertIn('\n---\n', doc)

    def test_crawl_to_chunks(self):
        with tempfile.TemporaryDirectory() as folder:
            pages = Path(folder) / 'pages'
            output = Path(folder) / 'chunks'
            row = dict(url='https://example.org/', title='健身', text='运动 Fitness ' * 200)
            pages.write_text((json.dumps(row) + '\n') * 2)
            cmd = [sys.executable, SKILLS / 'rag-builder/scripts/build.py', pages, output]
            subprocess.run(cmd, check=True)
            chunks = list(map(json.loads, output.read_text().splitlines()))
            self.assertGreater(len(chunks), 1)
            self.assertEqual(''.join(c['text'] for c in chunks), row['text'].strip())
            self.assertTrue(all(c['source'] == row['url'] for c in chunks))
            self.assertEqual(len({c['id'] for c in chunks}), len(chunks))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_build_manifest_overlap_and_min_chars(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pages = root / 'pages.jsonl'
            manifest = root / 'sources.jsonl'
            output = root / 'chunks.jsonl'
            long_text = 'Sentence one about distributed systems. ' * 40
            pages.write_text(
                json.dumps({'url': 'https://example.org/short', 'title': '短', 'text': '太短'}) + '\n'
                + json.dumps({'url': 'https://example.org/doc', 'title': 'Guide', 'text': long_text, 'lang': 'en'}) + '\n',
                encoding='utf-8',
            )
            manifest.write_text(
                json.dumps({
                    'url': 'https://example.org/doc',
                    'topic': '分布式系统',
                    'publisher': 'Example Org',
                    'rights': 'CC BY 4.0',
                    'published': '2026-01-01',
                }) + '\n',
                encoding='utf-8',
            )
            cmd = [
                sys.executable, str(SKILLS / 'rag-builder/scripts/build.py'),
                str(pages), str(output),
                '--manifest', str(manifest),
                '--max-chars', '300',
                '--overlap', '50',
                '--min-chars', '20',
            ]
            subprocess.run(cmd, check=True)
            chunks = list(map(json.loads, output.read_text(encoding='utf-8').splitlines()))
            self.assertGreater(len(chunks), 2)
            self.assertTrue(all(c['source'] == 'https://example.org/doc' for c in chunks))
            self.assertTrue(all(c['topic'] == '分布式系统' and c['publisher'] == 'Example Org' for c in chunks))
            self.assertTrue(all(c['rights'] == 'CC BY 4.0' and c['published'] == '2026-01-01' for c in chunks))
            self.assertEqual(len({c['id'] for c in chunks}), len(chunks))
            # Verify overlap actually preserves shared boundary text between adjacent chunks
            self.assertTrue(chunks[0]['text'][-30:] in chunks[1]['text'])
