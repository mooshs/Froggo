"""Profile-local data and safe import helpers (no GUI dependencies)."""
import re, json, os, time, tempfile, wave, shutil
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from html.parser import HTMLParser
from html import escape

DEFAULTS = dict(fast_new_tabs=True,containers=[],reject_cookies=False,tab_previews=False,auto_memory=True,
    tracker_sounds=False,home_date=False,home_stats=False,home_pet=False,frog_pet={},startup_sound=False,history_days=0, clear_history_exit=False, clear_downloads_exit=False,
    clear_sessions_exit=False, clear_cookies_exit=False, clear_cache_exit=False,
    restrict_third_party=False, global_privacy=False, tracking_mode='Standard',
    phishing_domains=False, malware_domains=False, warn_lookalikes=True,
    defender_scan=False, risk_warnings=True, auto_install=False,
    vertical_tabs=False, sleep_minutes=0, autocomplete=True, toolbar_order=[],
    shortcuts={}, site_prompts={}, quick_links=[], wallpaper='Theme',
    history_enabled=True, restore_session=True, new_tab_mode='Froggo home',local_home_migrated=False,home_links=True, new_tab_url='', homepage_migrated=False,
    update_check=True, phishing_enabled=True, phishing_feed=False, scientist_volume=100,
    scientist_frequency=100, scientist_in_page=True, youtube_video_experimental=False, custom_sound_pack=False, toolbar_hidden=[], toolbar_buttons=[],
    downloads=[], history=[], session=[], session_active=0)

GOOGLE_HOME = 'https://www.google.com/'
LOCAL_HOME = 'froggo://home/'
HOME_MODES = ('Google homepage', 'Search provider', 'Custom URL', 'Froggo home')

def resolve_new_tab(config):
    if config.get('fast_new_tabs',True) and config.get('new_tab_mode','Froggo home')=='Google homepage':
        return LOCAL_HOME
    return resolve_home(config)


def resolve_home(config):
    from search_engines import home_url
    mode = config.get('new_tab_mode', 'Froggo home')
    if mode == 'Froggo home': return LOCAL_HOME
    if mode == 'Search provider': return home_url(config['search_engine'], config['custom_search'])
    if mode == 'Custom URL':
        url = config.get('new_tab_url', '')
        if web_url(url) and url.lower().startswith('https://'): return url
    return GOOGLE_HOME if mode=='Google homepage' else LOCAL_HOME

def migrate_home(config):
    # Retain explicit custom/provider choices and Google if fast tabs were disabled.
    if config.get('local_home_migrated'): return
    if config.get('new_tab_mode')=='Google homepage' and config.get('fast_new_tabs',True):
        config['new_tab_mode']='Froggo home'
    config['local_home_migrated']=True
    config['homepage_migrated']=True

def profile_id(name):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,32}',name) or name.lower() in {'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}: raise ValueError('Use 1–32 letters, digits, hyphens or underscores (not a reserved Windows name).')
    return name.lower()

def profile_path(base,name):
    name=profile_id(name)
    return Path(base) if name=='default' else Path(base)/'profiles'/name

def web_url(url):
    if not isinstance(url,str) or len(url)>16384 or any(ord(c)<32 for c in url): return False
    try:
        p=urlsplit(url); return p.scheme.lower() in ('http','https') and bool(p.hostname) and p.username is None and p.password is None and (p.port is None or 0<p.port<=65535)
    except ValueError: return False

def session_url(url): return url=='froggo://home/' or web_url(url)

SESSION_LIMIT = 100
BOOKMARK_LIMIT = 10000

def session_snapshot(entries, active):
    """Keep the first tabs plus the active tab if it falls outside the limit."""
    if not 0 <= active < len(entries):
        active = 0
    if active >= SESSION_LIMIT:
        entries = entries[:SESSION_LIMIT-1] + [entries[active]]
        active = SESSION_LIMIT-1
    return clean_session(entries), active

def merge_bookmarks(existing, incoming):
    result = list(existing)
    seen = {(b['url'], b.get('folder','')) for b in existing}
    skipped = 0
    for b in incoming:
        key = (b['url'], b.get('folder',''))
        if key in seen:
            continue
        seen.add(key)
        if len(result) >= BOOKMARK_LIMIT:
            skipped += 1
        else:
            result.append(b)
    return result, skipped

def valid_container(name):
    return (isinstance(name,str) and 1<=len(name)<=24 and name[0].isalnum()
            and name==name.strip() and name.casefold()!='default'
            and all(c.isalnum() or c in ' -' for c in name))


def tab_record(url, group='', pinned=False, muted=False, container=''):
    record = dict(url=url,group=str(group)[:40])
    if valid_container(container): record['container']=container
    if pinned is True: record['pinned']=True
    if muted is True: record['muted']=True
    return record

def clean_session(items):
    return [tab_record(x['url'],x.get('group',''),x.get('pinned'),x.get('muted'),x.get('container','')) for x in items[:SESSION_LIMIT] if isinstance(x,dict) and session_url(x.get('url')) and ('container' not in x or valid_container(x['container']))] if isinstance(items,list) else []

def append_history(items,url,title,now=None):
    if not web_url(url): return items
    entry={'url':url,'title':str(title or url)[:500],'time':time.time() if now is None else now}
    if items and isinstance(items[0],dict) and items[0].get('url')==url: return [entry]+items[1:2000]
    return [entry]+items[:1999]

class BookmarkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.items=[]; self.stack=[]; self.pending=None; self.tag=None; self.text=[]; self.href=''
    def handle_starttag(self,tag,attrs):
        if tag in ('h3','a'):
            self.tag=tag; self.text=[]; self.href=dict(attrs).get('href','') or ''
        elif tag=='dl':
            self.stack.append(self.pending or ''); self.pending=None
    def handle_data(self,data):
        if self.tag: self.text.append(data)
    def handle_endtag(self,tag):
        if tag==self.tag:
            title=''.join(self.text).strip()[:500]
            if tag=='h3': self.pending=title.replace('/','-')[:80]
            elif web_url(self.href) and len(self.items)<BOOKMARK_LIMIT:
                self.items.append({'url':self.href,'title':title or self.href,'folder':'/'.join(x for x in self.stack if x)[:300]})
            self.tag=None
        elif tag=='dl' and self.stack: self.stack.pop()

def import_bookmarks(path):
    p=Path(path)
    if p.stat().st_size>10*1024*1024: raise ValueError('Bookmark file exceeds 10 MiB')
    parser=BookmarkParser(); parser.feed(p.read_text(encoding='utf-8-sig',errors='replace')); parser.close(); return parser.items

def valid_bookmarks(items):
    return [dict(url=x['url'],title=str(x.get('title',x['url']))[:500],folder=str(x.get('folder',''))[:300]) for x in items[:BOOKMARK_LIMIT] if isinstance(x,dict) and web_url(x.get('url'))] if isinstance(items,list) else []

WALLPAPERS = {
    'Theme':'none',
    'Lily pond':'radial-gradient(ellipse at 15% 10%,#a3da82,transparent 38%), radial-gradient(ellipse at 90% 85%,#50b391,transparent 55%),linear-gradient(135deg,#134b56,#062e39)',
    'Sunset':'radial-gradient(circle at 75% 25%,#ffe2a0 0 8%,transparent 8.2%),linear-gradient(160deg,#542e71,#ed8273 55%,#ffce91)',
    'Blue glass':'linear-gradient(130deg,transparent 35%,#ffffff55 35%,transparent 60%),linear-gradient(32deg,#092d64,#0099be,#a7eadb)',
    'Midnight':'radial-gradient(ellipse at top,#39426f,transparent 70%),linear-gradient(#101726,#090c14)'
}

_FROG_MARK=Path(__file__).with_name('frog.svg').read_text(encoding='utf8').strip()

def home_html(theme,bookmarks,wallpaper='Theme',quick_links=None,widgets='',engine='DuckDuckGo',show_links=True):
    from themes import normalize_theme
    from search_engines import DEFAULT_ENGINE, ENGINES, CUSTOM
    background=WALLPAPERS.get(wallpaper,'none')
    light=normalize_theme(theme)=='Modern Light' and background=='none'
    engine=engine if engine in ENGINES or engine==CUSTOM else DEFAULT_ENGINE
    hint=escape('Search with '+engine+' or enter address')
    # Bound work even for a profile with thousands of imported favorites.
    links=[]
    if show_links:
        for source in (quick_links,bookmarks):
            if isinstance(source,list):
                for b in valid_bookmarks(source[:12]):
                    title=b['title'].strip() or urlsplit(b['url']).hostname or 'Site'
                    links.append(f'<a href="{escape(b["url"],quote=True)}" title="{escape(title,quote=True)}">'
                                 f'<b>{escape(title[0].upper())}</b><span>{escape(title)}</span></a>')
            if links:
                break
    shortcuts='<nav aria-label="Shortcuts">'+''.join(links)+'</nav>' if links else ''
    return f"""<!doctype html>
<html lang="en" class="{'light' if light else 'dark'}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'">
<meta name="referrer" content="no-referrer"><meta http-equiv="x-dns-prefetch-control" content="off">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Froggo | New tab</title>
<style>
:root{{color-scheme:dark;--bg:#2b2a33;--fg:#fbfbfe;--field:#42414d;--hint:#c6c5cf;--accent:#9be899;--ink:#113422;--tile:#393842}}
.light{{color-scheme:light;--bg:#f9f9fb;--fg:#20212b;--field:#fff;--hint:#61616d;--accent:#176842;--ink:white;--tile:#eeeef3}}
*{{box-sizing:border-box}}
body{{font:16px "Segoe UI",Arial,sans-serif;background:var(--bg) {background} fixed;color:var(--fg);margin:0;text-align:center}}
main{{width:min(1024px,86%);margin:auto;padding:clamp(42px,22vh,230px) 0 85px}}
h1{{display:flex;align-items:center;justify-content:center;gap:14px;font-size:clamp(32px,4vw,42px);font-weight:650;letter-spacing:-1.5px;margin:0 0 clamp(40px,10vh,94px);text-shadow:0 1px 5px #0002}}
h1 svg{{width:clamp(62px,8vw,82px);height:auto}}
@media(prefers-reduced-motion:no-preference){{h1 svg{{animation:hop 8s ease infinite}}@keyframes hop{{0%,94%,100%{{transform:none}}97%{{transform:translateY(-6px)}}}}}}
form{{display:flex;align-items:center;background:var(--field);border-radius:40px;box-shadow:0 3px 14px #0002;padding:0 16px;min-height:clamp(52px,7vh,64px)}}
form:focus-within,a:focus-visible{{outline:3px solid var(--accent);outline-offset:3px}}
input,button{{font:inherit;color:inherit;border:0;background:none}}
input{{flex:1;min-width:0;font-size:clamp(15px,1.5vw,18px);padding:14px 7px;outline:none}}
input::placeholder{{color:var(--hint)}}
button{{display:grid;place-items:center;cursor:pointer;padding:6px;color:var(--accent)}}
a{{color:var(--accent)}}
.custom{{display:flex;align-items:center;gap:9px;position:fixed;bottom:18px;right:20px;border-radius:25px;background:var(--accent);color:var(--ink);text-decoration:none;padding:10px 19px;font-weight:600;box-shadow:0 2px 8px #0002}}
.custom:hover,button:hover{{filter:brightness(1.1)}}
nav{{display:flex;flex-wrap:wrap;justify-content:center;gap:12px;margin:44px auto 0}}
nav a{{display:grid;justify-items:center;width:104px;gap:10px;padding:10px 4px;border-radius:12px;text-decoration:none;color:inherit;font-size:14px}}
nav b{{display:grid;place-items:center;width:58px;height:58px;background:var(--field);color:var(--accent);box-shadow:0 2px 7px #0002;border-radius:15px;font-size:24px}}
nav span{{max-width:96px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
nav a:hover,section{{background:var(--tile)}}
section{{margin:24px auto;padding:20px;border-radius:18px;max-width:390px}}
@media(max-height:500px){{main{{padding-top:32px}}h1{{margin-bottom:28px}}}}
</style></head><body><main>
<h1>{_FROG_MARK}Froggo</h1>
<form action="froggo://home/" method="get" role="search" autocomplete="off">
<button type="submit" aria-label="Search"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg></button>
<input name="q" type="search" maxlength="8192" required aria-label="{hint}" placeholder="{hint}" spellcheck="false"></form>
{shortcuts}{widgets}</main>
<a class="custom" href="froggo://customize/">Customize<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M3 21l1-5L17 3q2-2 4 0t0 4L8 20zM14 6l4 4"/></svg></a>
</body></html>"""


def atomic_write(path,text):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f: tmp=Path(f.name); f.write(text)
        os.replace(tmp,path); tmp=None
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)

def install_sound_pack(source,dest):
    """Import named, bounded PCM WAV files only; never execute pack content."""
    from ui_sounds import EVENTS
    from scientist_sounds import CLIPS
    source,dest=Path(source),Path(dest); files=[]
    for rel in [Path(x+'.wav') for x in EVENTS]+[Path('scientist')/(x+'.wav') for x in CLIPS]:
        p=source/rel
        if not p.is_file(): continue
        if p.stat().st_size>4*1024*1024: raise ValueError(f'{rel}: WAV exceeds 4 MiB')
        with wave.open(str(p),'rb') as w:
            if w.getcomptype()!='NONE' or w.getsampwidth() not in (1,2) or w.getnchannels() not in (1,2) or not 8000<=w.getframerate()<=48000 or not 0<w.getnframes()/w.getframerate()<=10: raise ValueError(f'{rel}: use 8/16-bit mono/stereo PCM WAV, up to 10 seconds')
            if len(w.readframes(w.getnframes()))!=w.getnframes()*w.getsampwidth()*w.getnchannels(): raise ValueError(f'{rel}: incomplete WAV')
        files.append((p,rel))
    if not files: raise ValueError('No recognized WAV names found. See README for the pack layout.')
    for p,rel in files:
        target=dest/rel; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(p,target)
    return len(files)
