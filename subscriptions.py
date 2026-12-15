"""Local cache and TLS-verified filter subscription downloads. No browser data sent."""
from pathlib import Path
import time, urllib.request, urllib.parse, ssl, tempfile, os

SOURCES = {
    'EasyList': ('easylist.txt','https://easylist.to/easylist/easylist.txt'),
    'EasyPrivacy': ('easyprivacy.txt','https://easylist.to/easylist/easyprivacy.txt'),
    'AdGuard DNS': ('adguard_dns.txt','https://adguardteam.github.io/AdGuardSDNSFilter/Filters/filter.txt'),
}
MAX_BYTES=16*1024*1024
MAX_AGE=24*60*60

class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme!='https': raise ValueError('Insecure redirect refused')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url):
    if urllib.parse.urlsplit(url).scheme!='https': raise ValueError('HTTPS required')
    opener=urllib.request.build_opener(HTTPSRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    req=urllib.request.Request(url,headers={'User-Agent':'Froggo Filter Updater/0.1.8','Accept':'text/plain, */*;q=0.1','Accept-Encoding':'identity'})
    with opener.open(req, timeout=12) as response:
        content=response.read(MAX_BYTES+1)
    if len(content)>MAX_BYTES: raise ValueError('Filter list exceeds 16 MiB')
    text=content.decode('utf-8-sig')
    if len(text.splitlines())<100 or text.lstrip().lower().startswith(('<html','<!doctype','<?xml')): raise ValueError('Unexpected filter response')
    return text

def read_cached(cache, names):
    parts=[]
    for name in names:
        if name not in SOURCES: continue
        path=cache/SOURCES[name][0]
        try:
            if path.stat().st_size<=MAX_BYTES: parts.append(path.read_text(encoding='utf-8'))
        except (OSError,UnicodeError): pass
    return '\n'.join(parts)

def update(cache,names,force=False,fetch=download):
    cache.mkdir(parents=True,exist_ok=True)
    messages=[]
    for name in names:
        if name not in SOURCES: continue
        filename,url=SOURCES[name]; path=cache/filename; temp=None
        try:
            if not force and path.exists() and time.time()-path.stat().st_mtime<MAX_AGE:
                messages.append(f'{name}: cached'); continue
            text=fetch(url)
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=cache,delete=False) as f:
                temp=Path(f.name); f.write(text)
            os.replace(temp,path); temp=None
            messages.append(f'{name}: updated')
        except (OSError,ValueError,UnicodeError) as exc:
            messages.append(f'{name}: failed ({exc}); '+('using cache' if path.exists() else 'no cached list'))
        finally:
            if temp is not None:
                try: temp.unlink()
                except OSError: pass
    return messages
