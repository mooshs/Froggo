"""Search provider configuration and URL construction (no Qt dependency)."""
from urllib.parse import quote, quote_plus, urlsplit

DEFAULT_ENGINE = 'DuckDuckGo'
ENGINES = {
    'DuckDuckGo': ('https://duckduckgo.com/?q={query}', 'https://duckduckgo.com/'),
    'Google': ('https://www.google.com/search?q={query}', 'https://www.google.com/'),
    'Bing': ('https://www.bing.com/search?q={query}', 'https://www.bing.com/'),
    'Brave Search': ('https://search.brave.com/search?q={query}', 'https://search.brave.com/'),
    'Startpage': ('https://www.startpage.com/sp/search?query={query}', 'https://www.startpage.com/'),
    'Yahoo': ('https://search.yahoo.com/search?p={query}', 'https://search.yahoo.com/'),
}
CUSTOM = 'Custom'


def validate_template(template):
    if not isinstance(template, str) or template.count('{query}') != 1:
        raise ValueError('Use exactly one {query} placeholder.')
    if any(c.isspace() or ord(c) < 32 for c in template) or '\\' in template:
        raise ValueError('Search URLs cannot contain whitespace or backslashes.')
    try:
        parts = urlsplit(template)
        _ = parts.port
    except ValueError as exc:
        raise ValueError('Invalid search URL.') from exc
    if parts.scheme != 'https' or not parts.hostname or parts.username is not None or parts.password is not None:
        raise ValueError('Use an HTTPS URL without embedded credentials.')
    if '{query}' not in parts.path and '{query}' not in parts.query:
        raise ValueError('Put {query} in the URL path or query string.')
    if any(c in template.replace('{query}', '') for c in '{}'):
        raise ValueError('Unknown URL placeholder.')
    return template


def normalize_settings(engine, custom):
    if engine in ENGINES:
        return engine, custom
    if engine == CUSTOM:
        try:
            return CUSTOM, validate_template(custom)
        except ValueError:
            pass
    return DEFAULT_ENGINE, ''


def search_url(engine, custom, text):
    engine, custom = normalize_settings(engine, custom)
    template = custom if engine == CUSTOM else ENGINES[engine][0]
    encoded = quote(text, safe='') if '{query}' in urlsplit(template).path else quote_plus(text)
    return template.replace('{query}', encoded)


def home_url(engine, custom):
    engine, custom = normalize_settings(engine, custom)
    if engine == CUSTOM:
        parts = urlsplit(custom)
        return 'https://' + parts.netloc + '/'
    return ENGINES[engine][1]
