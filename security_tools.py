"""Limited local phishing list and HTTPS-only release checks. Never sends visited URLs."""
from urllib.parse import urlsplit, urlunsplit
from urllib.request import build_opener, Request, HTTPSHandler
import json, re, ssl, time
from subscriptions import HTTPSRedirect
from browser_data import web_url, atomic_write
FEED_URL='https://openphish.com/feed.txt'
PYPI_URL='https://pypi.org/pypi/PySide6/json'
TERMS_URL='https://openphish.com/terms.html'

def canonical(url):
    if not web_url(url): return ''
    p=urlsplit(url)
    try: h=p.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    except UnicodeError: return ''
    if ':' in h: h='['+h+']'
    # Match both HTTP and HTTPS for a listed path; preserve query, ignore fragments.
    if p.port and p.port not in (80,443): h+=f':{p.port}'
    return urlunsplit(('https',h,p.path or '/',p.query,''))

def phishing_urls(text):
    return frozenset(u for line in text.splitlines() if (u:=canonical(line.strip())))

def is_phishing(url,entries): return canonical(url) in entries

def fetch(url,limit):
    opener=build_opener(HTTPSRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    req=Request(url,headers={'User-Agent':'Froggo/0.2.10','Accept-Encoding':'identity'})
    with opener.open(req,timeout=12) as r: data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Response too large')
    return data.decode('utf-8-sig')

def read_list(path):
    try:
        if path.stat().st_size<=4*1024*1024: return phishing_urls(path.read_text(encoding='utf-8'))
    except (OSError,UnicodeError): pass
    return frozenset()

def update_feed(path,force=False):
    if not force and path.exists() and time.time()-path.stat().st_mtime<12*3600: return 'Phishing list: cached'
    text=fetch(FEED_URL,4*1024*1024)
    if len(phishing_urls(text))<10: raise ValueError('Unexpected or empty phishing feed; retaining old cache')
    atomic_write(path,text); return 'Phishing list: refreshed'

def version_tuple(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d+(?:\.\d+){1,3}',value): raise ValueError('Unknown stable version format')
    return tuple(int(x) for x in value.split('.'))+(0,)*(4-len(value.split('.')))

def check_release(installed):
    latest=json.loads(fetch(PYPI_URL,8*1024*1024))['info']['version']
    return latest,version_tuple(latest)>version_tuple(installed)
