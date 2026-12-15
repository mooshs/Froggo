"""Offline checks and optional threat feeds. Never send visited URLs to a provider."""
from pathlib import Path
import ctypes
import math
import os
import re
import subprocess
import time
from urllib.parse import urlsplit

from advanced_blocking import PSL
from blocking import host, normalize, matches
from browser_data import atomic_write
from security_tools import fetch, is_phishing

SOURCES = {
    'phishing_domains': ('Phishing.Database', 'https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/phishing-domains-ACTIVE.txt'),
    'malware_domains': ('HaGeZi TIF Mini', 'https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/wildcard/tif.mini-onlydomains.txt'),
}
LIMIT = 32*1024*1024
RISKY = set('exe msi msp msix bat cmd com pif ps1 psd1 psm1 vbs vbe scr js jse wsf wsh hta reg lnk url iso img dll cpl jar chm scf appx application xll xlsm docm pptm svg html htm'.split())
BRANDS = {'google','microsoft','amazon','apple','github','paypal','facebook','netflix','instagram','dropbox'}
LOOKALIKES = str.maketrans('аеорсхуіјкмт04513', 'aeopcxyijkmtOASIE'.lower())


def expire_history(items, days, now=None):
    if days <= 0:
        return items
    cutoff = (time.time() if now is None else now) - min(days,3650)*86400
    return [e for e in items if type(e.get('time')) in (int,float)
            and cutoff <= e['time'] < math.inf]


def download_risk(name):
    clean = name.rstrip(' .').casefold()
    if any(c in name for c in '\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069'):
        return 'The file name contains text direction controls that can disguise its extension.'
    if clean.rsplit('.',1)[-1] in RISKY:
        return 'This file type can run code, change settings or open active content.'
    return ''


def defender_scan(path):
    # No untrusted text in the command. Launch the Windows-supplied host by absolute path.
    system = ctypes.create_unicode_buffer(32768)
    length = ctypes.WinDLL('kernel32',winmode=0x800).GetSystemDirectoryW(system,len(system))
    if not 0 < length < len(system):
        raise OSError('Windows system directory unavailable')
    ps = Path(system.value)/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    if not path.is_file() or not path.is_absolute() or str(path).startswith('\\\\'):
        raise OSError('Requires a local file')
    script = ("$ErrorActionPreference='Stop'; "
              "if (-not (Get-MpComputerStatus).AntivirusEnabled) {exit 2}; "
              "Start-MpScan -ScanType CustomScan -ScanPath $env:FROGGO_SCAN_PATH")
    run = subprocess.run([str(ps),'-NoProfile','-NonInteractive','-Command',script],
                         env=dict(os.environ,FROGGO_SCAN_PATH=str(path)),cwd=system.value,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW, timeout=300)
    if run.returncode:
        raise OSError('Defender unavailable or scan request failed')


def suspicious(url):
    try:
        parts=urlsplit(url)
        if parts.scheme not in ('https','http'):
            return ''
        if parts.username is not None:
            return 'The URL includes credentials before the actual host.'
        site=PSL.site(host(url))
        label=site.split('.')[0]
        if label.startswith('xn--'):
            label=label.encode('ascii').decode('idna').casefold()
        skeleton=label.translate(LOOKALIKES).replace('rn','m')
        if skeleton!=label and skeleton in BRANDS:
            return 'The domain resembles '+skeleton+' but uses different characters.'
        if re.fullmatch(r'(?:'+ '|'.join(BRANDS) +r')-(?:login|support|secure|verify|billing|account)',label):
            return 'This domain combines a familiar brand with a sign-in or support term.'
    except (ValueError,UnicodeError):
        return ''
    return ''


def parse_domains(text):
    if text.lstrip().startswith('<'):
        raise ValueError('Unexpected HTML')
    entries=set()
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith(('#','!')) or len(line)>255:
            continue
        name=normalize(line.removeprefix('*.'))
        if name and name not in PSL.exact and name not in PSL.wild:
            entries.add(name)
    if len(entries)<100:
        raise ValueError('Unexpectedly small domain list')
    return frozenset(entries)


def domain_lists(directory, keys, refresh=False, force=False):
    # Parse only on a worker thread. Keep last known lists on download errors.
    result={}
    messages=[]
    for key in keys:
        label,url=SOURCES[key]
        path=directory/(key+'.txt')
        try:
            if refresh and (force or not path.exists() or time.time()-path.stat().st_mtime>=43200):
                text=fetch(url,LIMIT)
                entries=parse_domains(text)
                atomic_write(path,text)
                result[key]=entries
        except Exception as exc:
            messages.append(f'{label} update failed ({exc}).')
        if key not in result:
            try:
                if path.stat().st_size<=LIMIT:
                    result[key]=parse_domains(path.read_text(encoding='utf8'))
            except (ValueError,OSError):
                pass
        messages.append(f'{label}: {len(result.get(key,())):,} domains')
    return result,messages


def blocked_reason(url, entries, lists):
    if is_phishing(url,entries):
        return 'This address matches a phishing URL.'
    name=host(url)
    for key,domains in lists.items():
        if matches(name,domains):
            return 'This domain appears in '+SOURCES[key][0]+'.'
    return ''


def strict_tracker(url, first, resource):
    if resource!='ping':
        return False
    a,b=host(url),host(first)
    return bool(a and b and PSL.site(a)!=PSL.site(b))
