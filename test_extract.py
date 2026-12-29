import unittest
from crawl import get_heading_from_html, get_first_paragraph_from_html

class TestContent(unittest.TestCase):
    def test_primary_heading(self):
        self.assertEqual(get_heading_from_html("<h2>Backup</h2><h1>Main</h1>"),"Main")
    def test_fallback_heading(self):
        self.assertEqual(get_heading_from_html("<h2> Backup </h2>"),"Backup")
    def test_missing_heading(self):
        self.assertEqual(get_heading_from_html("<p>Body</p>"),"")
    def test_nested_heading(self):
        self.assertEqual(get_heading_from_html("<h1><span>Nested</span></h1>"),"Nested")
    def test_main_paragraph(self):
        self.assertEqual(get_first_paragraph_from_html("<p>Outside</p><main><p>Inside</p><p>Next</p></main>"),"Inside")
    def test_fallback_paragraph(self):
        self.assertEqual(get_first_paragraph_from_html("<p>First</p><p>Second</p>"),"First")
    def test_empty_main_fallback(self):
        self.assertEqual(get_first_paragraph_from_html("<main></main><p>Outside</p>"),"Outside")
    def test_missing_paragraph(self):
        self.assertEqual(get_first_paragraph_from_html("<h1>Title</h1>"),"")

from crawl import get_urls_from_html,get_images_from_html

class TestResources(unittest.TestCase):
    def test_absolute_links(self):
        self.assertEqual(get_urls_from_html('<a href="https://example.org/a">A</a>','https://crawler-test.com'),['https://example.org/a'])
    def test_relative_links(self):
        self.assertEqual(get_urls_from_html('<a href="/a">A</a><a href="b">B</a>','https://crawler-test.com/sub/'),['https://crawler-test.com/a','https://crawler-test.com/sub/b'])
    def test_missing_and_unsafe_links(self):
        self.assertEqual(get_urls_from_html('<a>A</a><a href="javascript:void(0)">B</a><a href="/safe">C</a>','https://crawler-test.com'),['https://crawler-test.com/safe'])
    def test_protocol_relative_link(self):
        self.assertEqual(get_urls_from_html('<a href="//example.org/x">A</a>','https://crawler-test.com'),['https://example.org/x'])
    def test_absolute_images(self):
        self.assertEqual(get_images_from_html('<img src="https://example.org/a.png">','https://crawler-test.com'),['https://example.org/a.png'])
    def test_relative_images(self):
        self.assertEqual(get_images_from_html('<img src="/logo.png"><img src="a.jpg">','https://crawler-test.com/sub/'),['https://crawler-test.com/logo.png','https://crawler-test.com/sub/a.jpg'])
    def test_missing_images(self):
        self.assertEqual(get_images_from_html('<img alt="logo"><img src="">','https://crawler-test.com'),[])
    def test_data_images_excluded(self):
        self.assertEqual(get_images_from_html('<img src="data:image/png;base64,abc"><img src="/x">','https://crawler-test.com'),['https://crawler-test.com/x'])

from crawl import extract_page_data

class TestPageData(unittest.TestCase):
    def test_full_page(self):
        html='<h1>Page</h1><main><p>Opening</p></main><a href="/next">Next</a><img src="/logo.png">'
        self.assertEqual(extract_page_data(html,'https://crawler-test.com'),{
            'url':'https://crawler-test.com','heading':'Page','first_paragraph':'Opening',
            'outgoing_links':['https://crawler-test.com/next'],'image_urls':['https://crawler-test.com/logo.png']})
    def test_empty_page(self):
        self.assertEqual(extract_page_data('','https://crawler-test.com'),{
            'url':'https://crawler-test.com','heading':'','first_paragraph':'','outgoing_links':[],'image_urls':[]})
    def test_relative_page(self):
        self.assertEqual(extract_page_data('<a href="next">N</a>','https://crawler-test.com/docs/')['outgoing_links'],['https://crawler-test.com/docs/next'])
    def test_main_preferred(self):
        self.assertEqual(extract_page_data('<h2>H</h2><p>P</p><main><p>M</p></main>','https://crawler-test.com')['first_paragraph'],'M')
