import unittest
from urllib.parse import urlsplit, parse_qs, unquote
from search_engines import ENGINES, DEFAULT_ENGINE, CUSTOM, validate_template, normalize_settings, search_url, home_url

class SearchTests(unittest.TestCase):
    def test_all_providers(self):
        query = 'frog & café #1 + /?'
        for name in ENGINES:
            with self.subTest(name=name):
                url = urlsplit(search_url(name, '', query))
                self.assertEqual(url.scheme, 'https')
                self.assertIn([query], parse_qs(url.query).values())
                self.assertEqual(url.netloc, urlsplit(home_url(name, '')).netloc)
    def test_custom_query(self):
        self.assertEqual(search_url(CUSTOM, 'https://example.com/?q={query}', 'a & b'), 'https://example.com/?q=a+%26+b')
    def test_custom_path(self):
        url = search_url(CUSTOM, 'https://example.com/s/{query}', 'a / b')
        self.assertEqual(url, 'https://example.com/s/a%20%2F%20b')
    def test_custom_home(self):
        self.assertEqual(home_url(CUSTOM, 'https://example.com:443/search?q={query}'), 'https://example.com:443/')
    def test_reject_bad_templates(self):
        for url in ['http://example.com/?q={query}', 'file:///a/{query}', 'https://example.com/', 'https://{query}.example.com/', 'https://user@example.com/?q={query}', 'https://example.com/# {query}', 'https://example.com/?q={query}&x={query}', 'https://example.com/?q={query}&x={other}', 'https://example.com:abc/?q={query}', 'https://example.com\\bad/?q={query}']:
            with self.subTest(url=url), self.assertRaises(ValueError): validate_template(url)
    def test_invalid_settings_fall_back(self):
        self.assertEqual(normalize_settings('missing', ''), (DEFAULT_ENGINE, ''))
        self.assertEqual(normalize_settings(CUSTOM, 'bad'), (DEFAULT_ENGINE, ''))
    def test_preferences_preserved(self):
        self.assertEqual(normalize_settings('Google', ''), ('Google', ''))
        self.assertEqual(normalize_settings(CUSTOM, 'https://example.com/?q={query}'), (CUSTOM, 'https://example.com/?q={query}'))

if __name__ == '__main__': unittest.main()
