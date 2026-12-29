import tempfile
import unittest
import json
from pathlib import Path
from json_report import write_json_report

class TestReport(unittest.TestCase):
    def test_sort_and_unicode(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json"
            data={"b":{"url":"https://example.invalid/b","heading":"Café"},
                  "a":{"url":"https://example.invalid/a","heading":"Alpha"}}
            write_json_report(data,p)
            result=json.loads(p.read_text())
            self.assertEqual(result,[data["a"],data["b"]])
            self.assertIn("Café",p.read_text())
    def test_empty_and_replace(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json";p.write_text("broken old report")
            write_json_report({},p)
            self.assertEqual(json.loads(p.read_text()),[])
            self.assertEqual(list(Path(d).iterdir()),[p])
