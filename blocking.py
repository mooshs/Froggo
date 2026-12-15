"""Domain-only filtering: no arbitrary regex or script injection."""
import re
from urllib.parse import urlsplit

DOMAIN = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$', re.I)

def normalize(value):
    value = value.strip().lower().rstrip('.')
    try: value = value.encode('idna').decode('ascii')
    except UnicodeError: return ''
    return value if DOMAIN.fullmatch(value) else ''

def host(url):
    try: return normalize(urlsplit(url).hostname or '')
    except ValueError: return ''

def matches(name, domains):
    while name:
        if name in domains: return True
        name = name.partition('.')[2]
    return False

def parse_rules(text):
    """Accept bare domains, hosts entries and unconditional ||domain^ rules only."""
    block, allow, skipped = set(), set(), 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(('!', '#', '[')): continue
        line = line.split(' #',1)[0].strip()
        target = block
        if line.startswith('@@||') and line.endswith('^'):
            line, target = line[4:-1], allow
        elif line.startswith('||') and line.endswith('^'):
            line = line[2:-1]
        elif line.startswith(('0.0.0.0 ', '127.0.0.1 ', '0.0.0.0\t', '127.0.0.1\t')):
            line = line.split()[1]
        domain = normalize(line)
        if domain: target.add(domain)
        else: skipped += 1
    return frozenset(block), frozenset(allow), skipped

def should_block(url, first_party, blocks, exceptions, sites, enabled=True, main_frame=False):
    if not enabled or main_frame: return False
    name = host(url)
    return bool(name and not matches(host(first_party), sites) and not matches(name, exceptions) and matches(name, blocks))
