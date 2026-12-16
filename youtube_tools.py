"""Opt-in, site-scoped experimental player filtering and local diagnostics."""
import json
import time
from urllib.parse import urlsplit, parse_qs, urlunsplit
from blocking import host, matches

def is_youtube(url):
    return matches(host(url), {'youtube.com'})

def video_script(exemptions):
    # No external scripts, host bridge, credentials, network calls or spoofing.
    # Only known ad-specific player fields are touched; all other data is retained.
    return r'''(()=>{
    const host=location.hostname.toLowerCase();
    if(location.protocol!=='https:' || !(host==='youtube.com'||host.endsWith('.youtube.com')))return;
    const exempt=EXEMPTIONS;
    if(exempt.some(d=>host===d||host.endsWith('.'+d)))return;
    const keys=['adPlacements','playerAds','adSlots','adBreakParams'];
    function prune(o){
      if(!o||typeof o!=='object'||Array.isArray(o))return o;
      // Only operate on player responses, not arbitrary page objects.
      for(const p of [o,o.playerResponse]){
        if(!p||typeof p!=='object'||Array.isArray(p))continue;
        if(p.playabilityStatus||p.videoDetails||p.streamingData){
          for(const k of keys){try{delete p[k];}catch{}}
        }
      }
      return o;
    }
    const parse=JSON.parse;
    JSON.parse=function(...args){return prune(Reflect.apply(parse,this,args));};
    // When the initial player object is assigned, filter its ad-specific fields.
    try{
      const prop='ytInitialPlayerResponse'; const d=Object.getOwnPropertyDescriptor(window,prop);
      if(!d){let value;Object.defineProperty(window,prop,{configurable:true,enumerable:true,get(){return value;},set(v){value=prune(v);}});}
      else if(d.configurable && 'value' in d){prune(d.value);}
    }catch{}
    // Use the player's existing skip button only when it is actually available.
    // No forced seeks, playback-rate changes or hiding the video element.
    let last=0;
    const timer=setInterval(()=>{
      if(Date.now()-last<1000)return;
      const b=document.querySelector('.ytp-ad-skip-button-modern,.ytp-ad-skip-button,.ytp-skip-ad-button');
      if(b&&!b.disabled&&b.getClientRects().length){last=Date.now();b.click();}
    },750);
    window.addEventListener('pagehide',()=>clearInterval(timer),{once:true});
    })()'''.replace('EXEMPTIONS',json.dumps(sorted(set(exemptions)),ensure_ascii=True))

def is_watch_page(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and is_youtube(url) and (p.path=='/watch' or p.path.startswith(('/shorts/','/live/')))
    except ValueError:
        return False

def video_key(url):
    """Ignore playlist position, timestamps and tracking fields when limiting retries."""
    if not is_watch_page(url):
        return None
    parts=urlsplit(url)
    if parts.path=='/watch':
        value=parse_qs(parts.query).get('v',[''])[0]
    else:
        value=parts.path.split('/')[2]
    # In-memory identity only. No video ID is saved in settings or diagnostics.
    return hash(value) if value else None


def resume_url(url, seconds):
    parts=urlsplit(url)
    if not is_watch_page(url) or parts.path!='/watch' or not parse_qs(parts.query).get('v'):
        return None
    if type(seconds) is not int or not 5 <= seconds <= 604800:
        return None
    fields=[f for f in parts.query.split('&') if f.partition('=')[0] not in ('start','t','time_continue')]
    fields.append(f't={seconds-2}s')
    return urlunsplit(parts._replace(query='&'.join(fields)))

class PlaybackRecovery:
    """Require two consecutive failures and allow one retry per video in a tab."""
    def __init__(self):
        self.compatibility=False
        self.failures=0
        self.last_failure=None
        self.last_position=None
        self.failure_position=None
        self.retried=False
        self.retry_reason=''
        self.generation=0
        self.pending=False
        self.playing=False
        self.resume_until=0
        self.video=None
        self.repeated=False
    def navigation(self):
        self.generation+=1
        self.last_position=None
        self.failures=0
        self.pending=False
    def select_video(self,url):
        key=video_key(url)
        if key is None or self.video==key:
            return
        self.video=key
        self.playing=False
        self.resume_until=0
        self.failures=0
        self.last_position=None
        self.last_failure=None
        self.failure_position=None
        self.retry_reason=''
        self.retried=False
        self.repeated=False

    def observe(self, failed):
        if self.compatibility:
            if failed is not True: self.failures=0
            return False
        self.failures=self.failures+1 if failed is True else 0
        if self.failures<2: return False
        self.compatibility=True
        return True
    def watch_sample(self, result, experimental, url):
        self.select_video(url)
        paused=isinstance(result,str) and result.startswith('paused:') and result[7:].isascii() and result[7:].isdigit() and len(result)<=13
        if paused:
            result=int(result[7:])
        if type(result) in (int,float):
            self.playing=not paused
            if 0 <= result <= 604800:
                self.last_position=int(result)
            self.failures=0
            return None
        if self.retried:
            if not self.repeated and self.observe_probe(result,False):
                self.repeated=True
                self.failure_position=self.last_position
                self.resume_until=0
                self.retry_reason+='; error returned after retry'
            return None
        if not self.observe_probe(result,experimental):
            return None
        self.failure_position=self.last_position
        target=resume_url(url,self.last_position)
        if not experimental and not target:
            self.retry_reason='Observed only (no safe resume position)'
            return None
        self.retried=True
        self.resume_until=time.monotonic()+15 if target and self.playing else 0
        self.failures=0
        self.retry_reason='Experimental filtering bypassed' if experimental else 'Playback retry with filtering unchanged'
        return target or url

    def manual_target(self,url):
        if self.repeated and video_key(url)==self.video:
            return resume_url(url,self.failure_position)
        return None

    def should_resume(self,result):
        if not self.resume_until:
            return False
        if time.monotonic()>self.resume_until or self.repeated or type(result) in (int,float):
            self.resume_until=0
        elif isinstance(result,str) and result.startswith('paused:') and self.last_position is not None:
            self.resume_until=0
            return self.failure_position is not None and abs(self.last_position-self.failure_position)<=5
        return False

    def observe_probe(self, result, experimental=True):
        # Only retain numeric media states and an error flag, never page text or URLs.
        try:
            values = json.loads(result) if isinstance(result, str) else None
        except ValueError:
            values = None
        if not isinstance(values, list) or len(values) != 4:
            return self.observe(False)
        visible, code, ready, network = values
        if (type(visible) is not bool or
                any(x is not None and (type(x) is not int or not 0 <= x <= limit)
                    for x, limit in ((code, 4), (ready, 4), (network, 3)))):
            return self.observe(False)
        if experimental:
            if not self.observe(visible or code is not None):
                return False
        else:
            # Do not retry ordinary aborts, buffering or an unsupported source.
            self.failures=self.failures+1 if visible or code in (2,3) else 0
            if self.failures<2:
                return False
        self.last_failure = (visible, code, ready, network)
        return True

    def failure_summary(self):
        if self.last_failure is None:
            return ''
        visible, code, ready, network = self.last_failure
        reasons = {None: 'none', 0: 'unknown', 1: 'aborted', 2: 'network',
                   3: 'decode', 4: 'source unsupported'}
        position='unknown' if self.failure_position is None else f'{self.failure_position}s'
        return (f'Last player failure in this tab at {position} - {self.retry_reason}\n'
                f'Player error visible: {visible} | Media error: {reasons[code]}\n'
                f'readyState: {ready} | networkState: {network}\n')

    def set_compatibility(self, enabled):
        self.retried=False
        self.repeated=False
        self.resume_until=0
        self.compatibility=bool(enabled)
        self.navigation()

# Detect visible player errors, not ordinary buffering, paused videos or codec probes.
PLAYER_PROBE=r'''(()=>{
 const player=document.querySelector('#movie_player');
 if(!player)return false;
 const visible=e=>{if(!e||!e.getClientRects().length)return false;
 const s=getComputedStyle(e);return s.visibility!=='hidden'&&s.display!=='none';};
 const selector='.ytp-error-content-wrap,.ytp-error-content,.ytp-error,yt-playability-error-supported-renderers,#error-screen';
 const errors=player.querySelectorAll?Array.from(player.querySelectorAll(selector)):[player.querySelector(selector)];
 const v=player.querySelector('video');
 const shown=errors.some(e=>visible(e)&&!!e.textContent.trim());
 if(!shown && !(v&&v.error)){
   if(v && v.readyState>=2 && !v.ended && Number.isFinite(v.duration) && v.duration>0 &&
      Number.isFinite(v.currentTime) && !player.classList?.contains('ad-showing') &&
      !player.querySelector('.ytp-live-badge:not([disabled])')?.offsetWidth)
      return v.paused?'paused:'+Math.floor(v.currentTime):Math.floor(v.currentTime);
   return false;
 }
 return JSON.stringify([shown,v&&v.error?v.error.code||0:null,v&&v.readyState,v&&v.networkState]);
})()'''

# A single play request on the restored content, subject to Chromium autoplay policy.
RESUME_PLAYBACK=r'''(()=>{
 const p=document.querySelector('#movie_player');
 const v=p&&p.querySelector('video');
 if(!v||!v.paused||v.ended||v.error||v.readyState<2||p.classList.contains('ad-showing')||
    document.hidden||!Number.isFinite(v.duration)||Math.abs(v.currentTime-POSITION)>5)return;
 v.play().catch(()=>{});
})()'''

VIDEO_DIAGNOSTICS=r'''(()=>{
 const v=document.querySelector('#movie_player video')||document.querySelector('video')||document.createElement('video');
 const checks=['video/webm; codecs="vp9"','video/webm; codecs="av01.0.05M.08"','audio/webm; codecs="opus"','video/mp4; codecs="avc1.42E01E"','audio/mp4; codecs="mp4a.40.2"'];
 const responses={};
 if(typeof performance!=='undefined' && typeof performance.getEntriesByType==='function'){
   for(const e of performance.getEntriesByType('resource')){
     try{
       const u=new URL(e.name);
       if(!/(^|\.)googlevideo\.com$/.test(u.hostname)||u.pathname!=='/videoplayback')continue;
       const code=e.responseStatus||'unavailable';
       responses[code]=(responses[code]||0)+1;
     }catch{}
   }
 }
 const q=typeof v.getVideoPlaybackQuality==='function'?v.getVideoPlaybackQuality():null;
 return JSON.stringify({mediaResponseCounts:responses,positionSeconds:Math.floor(v.currentTime||0),webGPUApiExposed:typeof navigator!=='undefined'&&!!navigator.gpu,
 frames:q?{total:q.totalVideoFrames,dropped:q.droppedVideoFrames}:null,videoElement:!!v.isConnected,paused:v.paused,readyState:v.readyState,networkState:v.networkState,error:v.error?{code:v.error.code,message:String(v.error.message||'').slice(0,250)}:null,codecs:checks.map(c=>[c,v.canPlayType(c)||'unsupported']),mediaSource:checks.map(c=>[c,typeof MediaSource!=='undefined'&&MediaSource.isTypeSupported(c)])},null,2);
})()'''
