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
