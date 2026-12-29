import unittest
from crawl import normalize_url

class TestNormalization(unittest.TestCase):
    def test_same_page(self):
        cases = [
            ("https://www.boot.dev/blog/path/", "www.boot.dev/blog/path"),
            ("http://www.boot.dev/blog/path", "www.boot.dev/blog/path"),
            ("https://WWW.BOOT.DEV/Blog/Path", "www.boot.dev/Blog/Path"),
            ("https://example.org/", "example.org"),
            ("https://example.org/path?utm_source=x#section", "example.org/path"),
            ("http://localhost:8080/a/", "localhost:8080/a"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(normalize_url(value),expected)

    def test_reject_credentials(self):
        with self.assertRaises(ValueError):
            normalize_url("https://user:secret@example.org/path")

if __name__ == "__main__":
    unittest.main()
