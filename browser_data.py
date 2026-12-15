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
    history_enabled=True, restore_session=True, new_tab_mode='Google homepage', new_tab_url='', homepage_migrated=False,
    update_check=True, phishing_enabled=True, phishing_feed=False, scientist_volume=100,
    scientist_frequency=100, scientist_in_page=True, youtube_video_experimental=False, custom_sound_pack=False, toolbar_hidden=[], toolbar_buttons=[],
    downloads=[], history=[], session=[], session_active=0)

GOOGLE_HOME = 'https://www.google.com/'
LOCAL_HOME = 'froggo://home/'
HOME_MODES = ('Google homepage', 'Search provider', 'Custom URL', 'Froggo home')

def resolve_new_tab(config):
    if config.get('fast_new_tabs',True) and config.get('new_tab_mode','Google homepage')=='Google homepage':
        return LOCAL_HOME
    return resolve_home(config)


def resolve_home(config):
    from search_engines import home_url
    mode = config.get('new_tab_mode', 'Google homepage')
    if mode == 'Froggo home': return LOCAL_HOME
    if mode == 'Search provider': return home_url(config['search_engine'], config['custom_search'])
    if mode == 'Custom URL':
        url = config.get('new_tab_url', '')
        if web_url(url) and url.lower().startswith('https://'): return url
    return GOOGLE_HOME

def migrate_home(config):
    """One-time migration from the old local-home default; preserve other choices."""
    if config.get('homepage_migrated'): return
    if config.get('new_tab_mode') == 'Froggo home':
        config['new_tab_mode'] = 'Google homepage'
    if config.get('new_tab_mode') == 'Google homepage':
        config['session'] = [dict(x, url=GOOGLE_HOME) if x['url'] == LOCAL_HOME else x
                             for x in clean_session(config.get('session', []))]
    config['homepage_migrated'] = True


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

def home_html(theme,bookmarks,wallpaper='Theme',quick_links=None,widgets=''):
    from themes import PALETTES, normalize_theme
    bg,panel,fg,accent,_,_,_,field,_=PALETTES[normalize_theme(theme)]
    background = WALLPAPERS.get(wallpaper,'none')
    bookmarks = valid_bookmarks(quick_links) or bookmarks
    links=''.join(f'<li><a href="{escape(b["url"],quote=True)}">{escape(b["title"])}</a></li>' for b in valid_bookmarks(bookmarks)[:12])
    return f'''<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Froggo — New tab</title><style>html{{min-height:100%;background:{bg};background-image:{background};background-attachment:fixed}}body{{background:{panel};border-radius:18px;padding:28px;box-shadow:0 16px 48px #0003;color:{fg};font:16px Tahoma,Arial,sans-serif;margin:8vh auto;max-width:650px;padding:25px}}h1{{color:{fg};font-size:44px;margin-bottom:4px}}ul{{padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;list-style:none}}li a{{display:block;padding:16px;border-radius:9px;background:{field};overflow-wrap:anywhere}}li a:hover{{outline:2px solid {accent}}}section{{background:{panel};padding:22px;border:1px solid {accent}}}a{{color:{fg};text-decoration:underline}}li{{margin:12px 0}}small{{color:{fg}}}@media(prefers-reduced-motion:no-preference){{.frog{{display:inline-block;animation:hop 5s ease-in-out infinite}}@keyframes hop{{0%,80%,100%{{transform:translateY(0)}}90%{{transform:translateY(-12px) rotate(-6deg)}}}}}}</style></head><body><h1><span class="frog" aria-hidden="true">&#128056;</span> Froggo</h1><p>Classic browsing. Modern protection.</p>{widgets}<section><h2>{'Shortcuts' if quick_links else 'Favorites'}</h2><ul>{links or '<li>No favorites yet. Add some from the Favorites menu.</li>'}</ul><small>Use the address bar or search box to explore the web. Open Tools &gt; Customize Froggo home to edit shortcuts and wallpaper.</small></section></body></html>'''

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
