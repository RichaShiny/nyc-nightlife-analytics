"""Check the published Tableau package against the analytical snapshot."""
import csv
import json
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


class StoryTests(unittest.TestCase):
    def test_packaged_sheets(self):
        with zipfile.ZipFile(ROOT / 'docs/Midnight.twbx') as package:
            self.assertIsNone(package.testzip())
            book = ElementTree.fromstring(package.read('Midnight.twb'))
            self.assertEqual(len(book.findall('./worksheets/worksheet')), 4)
            tables = []
            for connection in book.findall('./datasources/datasource/connection'):
                path = connection.get('directory') + '/' + connection.get('filename')
                reader = csv.reader(package.read(path).decode().splitlines())
                next(reader)
                tables.append([float(value) for label, value in reader])
        hours, windows, years, groups = tables
        findings = json.loads((ROOT / 'data/processed/findings.json').read_text())
        self.assertEqual(len(hours), 12)
        self.assertEqual(windows, [sum(hours[i:i+4]) for i in (0, 4, 8)])
        self.assertEqual(windows, [findings[0][key] for key in ('early', 'midnight', 'closing')])
        self.assertEqual(round(100 * (hours[4] / hours[3] - 1), 1), 15.0)
        self.assertEqual(years, [31.8, 34.8, 33.0, 33.1, 36.3])
        self.assertEqual(groups, [round(-row['change'], 1) for row in findings[1:]])
