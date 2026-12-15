"""Indexed, intentionally limited ABP-style filtering; no executable filter content."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
import re
import ipaddress
from blocking import host, normalize, matches

ROOT = Path(__file__).resolve().parent
TYPES = frozenset('script image stylesheet object xmlhttprequest subdocument font media ping websocket other'.split())
SEP = r'(?:[^a-zA-Z0-9_\-.%]|$)'
MAX_URL = 8192

class PublicSuffix:
    def __init__(self, text):
        self.exact, self.wild, self.exceptions = set(), set(), set()
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('//'): continue
            target = self.exceptions if line.startswith('!') else self.wild if line.startswith('*.') else self.exact
            line = line.removeprefix('!').removeprefix('*.')
            try: target.add(line.encode('idna').decode('ascii').lower())
            except UnicodeError: continue
    @lru_cache(maxsize=8192)
    def site(self, name):
        if not name: return ''
        try: return str(ipaddress.ip_address(name))
        except ValueError: pass
        labels = name.split('.')
        best = 1
        for i in range(len(labels)):
            suffix = '.'.join(labels[i:]); n = len(labels)-i
            if suffix in self.exceptions:
                best = n-1; break
            if suffix in self.exact: best = max(best,n)
            if i and suffix in self.wild: best = max(best,n+1)
        return '.'.join(labels[-min(len(labels),best+1):])

PSL = PublicSuffix((ROOT/'public_suffix_list.dat').read_text(encoding='utf-8'))

def domain_options(value):
    inc, exc = set(), set()
    for item in value.split('|'):
        negative = item.startswith('~'); name = normalize(item.lstrip('~'))
        if not name: raise ValueError('unsupported domain')
        (exc if negative else inc).add(name)
    return frozenset(inc), frozenset(exc)

@dataclass(frozen=True)
class Rule:
    raw: str
    allow: bool
    important: bool
    domain: str
    regex: object
    token: str
    include: frozenset
    exclude: frozenset
    types: frozenset
    not_types: frozenset
    party: object
    case: bool
    def applies(self, url, name, source, resource, third):
        if self.domain and not (name==self.domain or name.endswith('.'+self.domain)): return False
        if self.include and not matches(source, self.include): return False
        if self.exclude and matches(source, self.exclude): return False
        if self.types and resource not in self.types or resource in self.not_types: return False
        if self.party is not None and self.party != third: return False
        if self.regex is None: return True
        if self.domain:
            # A domain anchor starts at the specified DNS suffix, never in credentials/path.
            try:
                u = urlsplit(url)
                tail = self.domain + ((':'+str(u.port)) if u.port else '') + (u.path or '/')
                if u.query: tail += '?' + u.query
            except ValueError: return False
            url = tail
        pos = 0
        for part in self.regex:
            found = part.search(url,pos)
            if found is None: return False
            pos = found.end()
        return True


def compile_rule(line):
    raw = line; allow = line.startswith('@@'); line = line[2:] if allow else line
    # Hosts-file and legacy bare-domain rules.
    if line.startswith(('0.0.0.0 ', '127.0.0.1 ', '0.0.0.0\t','127.0.0.1\t')):
        line = line.split()[1]; line = line.split('#',1)[0]
    if normalize(line): line = '||'+line+'^'
    pattern, sep, options = line.partition('$')
    if not pattern or len(pattern)>512 or pattern.startswith('/') and pattern.endswith('/'): raise ValueError('unsupported pattern')
    include=exclude=types=not_types=frozenset(); party=None; important=False; case=False
    pos=set(); neg=set()
    if sep:
        for option in options.split(','):
            if option.startswith('domain='): include,exclude=domain_options(option[7:])
            elif option in TYPES: pos.add(option)
            elif option.startswith('~') and option[1:] in TYPES: neg.add(option[1:])
            elif option in ('third-party','3p','~first-party','~1p'): party=True
            elif option in ('~third-party','~3p','first-party','1p'): party=False
            elif option=='match-case': case=True
            elif option=='important' and not allow: important=True
            else: raise ValueError('unsupported option')
    types,not_types=frozenset(pos),frozenset(neg)
    domain=''; start=False; end=pattern.endswith('|')
    if end: pattern=pattern[:-1]
    if pattern.startswith('||'):
        pattern=pattern[2:]; start=True
        m=re.match(r'([^/^:*?]+)(?=[/^:*?]|$)',pattern)
        domain=normalize(m.group(1)) if m else ''
        if not domain: raise ValueError('unsupported domain anchor')
    elif pattern.startswith('|'): pattern=pattern[1:]; start=True
    if not pattern or pattern.count('*')>2: raise ValueError('unsupported wildcard count')
    # Fast path for pure domain anchors; exact same semantics for HTTP(S) hosts.
    if domain and pattern==domain+'^' and not end: regex=None
    else:
        parts=pattern.split('*'); regex=[]
        for i, part in enumerate(parts):
            expr=SEP.join(re.escape(c) for c in part.split('^'))
            regex.append(re.compile(('^' if start and i==0 else '')+expr+('\\Z' if end and i==len(parts)-1 else ''),0 if case else re.I|re.ASCII))
        regex=tuple(regex)
    literals=re.split(r'[*^]',pattern.lower()); literal=max(literals,key=len)
    token=literal[len(literal)//2-2:len(literal)//2+3] if len(literal)>=5 else ''
    return Rule(raw,allow,important,domain,regex,token,include,exclude,types,not_types,party,case)

# Only plain selectors. Extended selectors, scriptlets, CSS declarations and URL-bearing syntax are rejected.
def safe_selector(s):
    return bool(s and len(s)<=512 and not any(c in s for c in '{};@\\\n\r<>') and not re.search(r':(?:has-text|matches-css|xpath|upward|remove|style|contains|has)\s*\(|url\s*\(|\+js\s*\(',s,re.I))

class Engine:
    def __init__(self, text):
        self.domains=defaultdict(list); self.index=defaultdict(list); self.fallback=[]
        self.cosmetics=defaultdict(list); self.cosmetic_exceptions=defaultdict(list)
        self.network_count=0; self.cosmetic_count=0; self.skipped=0; self._selector_cache={}
        seen=set()
        for raw in text.splitlines():
            line=raw.strip()
            if not line or line.startswith(('!','[','# ')) or line in seen: continue
            seen.add(line)
            if '#@#' in line or '##' in line:
                sep='#@#' if '#@#' in line else '##'; scope,selector=line.split(sep,1)
                if not safe_selector(selector): self.skipped+=1; continue
                domains=scope.split(',') if scope else ['']
                if any(d and not normalize(d.lstrip('~')) for d in domains): self.skipped+=1; continue
                positives=[normalize(d) for d in domains if d and not d.startswith('~')]
                negatives=frozenset(normalize(d[1:]) for d in domains if d.startswith('~'))
                dest=self.cosmetic_exceptions if sep=='#@#' else self.cosmetics
                for d in positives or ['']: dest[d].append((selector,negatives))
                self.cosmetic_count+=1; continue
            if line.startswith('#') or line.startswith('!'): continue
            if any(x in line for x in ('#?#','#$#','#%#','#@?#','!#')): self.skipped+=1; continue
            if '##' not in line: line=line.split(' #',1)[0].strip()
            try: rule=compile_rule(line)
            except (ValueError,IndexError,re.error): self.skipped+=1; continue
            if rule.domain: self.domains[rule.domain].append(rule)
            elif rule.token: self.index[rule.token].append(rule)
            elif len(self.fallback)<1000: self.fallback.append(rule)
            else: self.skipped+=1; continue
            self.network_count+=1
    @staticmethod
    def suffixes(name):
        while name:
            yield name; name=name.partition('.')[2]
    def decision(self,url,first_party,resource='other',sites=(),enabled=True):
        if not enabled or resource=='document' or len(url)>MAX_URL: return None
        if not url.startswith(('http://','https://','ws://','wss://')): return None
        name,source=host(url),host(first_party)
        if not name or matches(source,sites): return None
        # Missing initiator is treated as unknown; don't apply party-qualified filters.
        third=PSL.site(name)!=PSL.site(source) if source else None
        lower=url.lower(); candidates=list(self.fallback)
        for suffix in self.suffixes(name): candidates.extend(self.domains.get(suffix,()))
        for token in {lower[i:i+5] for i in range(max(0,len(lower)-4))}: candidates.extend(self.index.get(token,()))
        block=allow=important=None
        for rule in candidates:
            if not rule.applies(url,name,source,resource,third): continue
            if rule.allow: allow=rule
            elif rule.important: important=rule
            else: block=rule
        return (important or (None if allow else block)).raw if important or (block and not allow) else None
    def selectors(self,name):
        if not name: return ()
        if name in self._selector_cache: return self._selector_cache[name]
        def collect(index):
            return {s for d in ('',*self.suffixes(name)) for s,excluded in index.get(d,()) if not matches(name,excluded)}
        result=tuple(sorted(collect(self.cosmetics)-collect(self.cosmetic_exceptions)))
        if len(self._selector_cache)>=128: self._selector_cache.pop(next(iter(self._selector_cache)))
        self._selector_cache[name]=result
        return result
