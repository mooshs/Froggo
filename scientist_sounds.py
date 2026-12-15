"""Local scientist clips and event pools; no network access."""
CLIPS = ('absolutely', 'absolutelynot', 'afellowsci', 'ahfreeman', 'allnominal', 'alright', 'analysis', 'areyouthink', 'asexpected', 'beenaburden', 'beverage', 'cantbeserious', 'correcttheory', 'dontconcur', 'dontgothere', 'dontknow', 'dontwantdie', 'donuteater', 'doyousmell', 'fascinating', 'goodtoseeyou', 'greetings', 'hello', 'howinteresting', 'improbable', 'ipredictedthis', 'leavingme', 'letsgo', 'nodoubt', 'noidea', 'nooo', 'noplease', 'notcertain', 'notsure', 'ofcourse', 'reconsider', 'ridiculous', 'runtest', 'scream01', 'scream02', 'scream03', 'scream04', 'scream05', 'scream06', 'scream07', 'scream08', 'scream09', 'scream10', 'scream11', 'scream12', 'scream13', 'scream14', 'scream15', 'scream16', 'scream17', 'scream18', 'scream19', 'scream20', 'scream21', 'scream22', 'scream23', 'scream24', 'scream25', 'shutup', 'sorryimleaving', 'stopasking', 'thatsodd', 'uselessphd', 'waithere', 'weartie', 'whatissound', 'whatnext', 'whatyoudoing', 'whyaskme', 'whyleavehere', 'yes', 'yes2', 'yes3', 'yesihope', 'yesletsgo', 'yesok', 'youinsane')
POOLS = {
    'greeting': ('hello', 'ahfreeman', 'greetings', 'goodtoseeyou'),
    'navigate': ('fascinating', 'howinteresting', 'analysis', 'ofcourse', 'yesletsgo', 'letsgo', 'correcttheory'),
    'close_tab': ('scream01', 'scream06', 'scream14'),
    'tracker': ('thatsodd','dontgothere','improbable'),
    'blocked_on': ('absolutely', 'allnominal', 'ipredictedthis'),
    'blocked_off': ('cantbeserious', 'ridiculous', 'reconsider', 'youinsane'),
    'invalid_address': ('thatsodd', 'improbable', 'whyaskme', 'nooo'),
}
# Frequent local interaction events, independent of website and theme.
POOLS.update({
    'interaction': ('donuteater','doyousmell','shutup','uselessphd','weartie','stopasking','whyaskme','ofcourse','scream01','scream06','scream14'),
    'new_tab': ('letsgo','yesletsgo','goodtoseeyou'),
    'load_ok': ('allnominal','correcttheory','absolutely'),
    'load_failed': ('thatsodd','improbable','nooo','ridiculous'),
    'crash': ('thatsodd','nooo','cantbeserious','improbable'),
    'download_failed': ('dontconcur','ridiculous','nooo','thatsodd'),
    'download': ('fascinating','analysis','allnominal'),
    'switch_tab': ('hello','howinteresting','ofcourse'),
})
# Distinct page events can be disabled without changing browser chrome sounds.
PAGE_EVENTS = frozenset(('tracker','page_interaction','page_navigate','load_ok','load_failed'))
POOLS['page_interaction'] = POOLS['interaction']
POOLS['page_navigate'] = POOLS['navigate']
for event, candidates in {
    'greeting': ('afellowsci','alright','yesok'),
    'navigate': ('runtest','whatnext','asexpected','nodoubt'),
    'page_navigate': ('runtest','whatnext','asexpected','nodoubt'),
    'interaction': ('beverage','whatyoudoing','areyouthink','whatissound','beenaburden'),
    'page_interaction': ('beverage','whatyoudoing','areyouthink','whatissound','beenaburden'),
    'blocked_off': ('absolutelynot','dontconcur','dontgothere'),
    'load_failed': ('noidea','notcertain','notsure','dontknow','noplease'),
    'close_tab': tuple(n for n in CLIPS if n.startswith('scream')),
    'new_tab': ('whatnext','alright','yesok'),
    'switch_tab': ('yes','yes2','yes3'),
    'download': ('runtest','asexpected','nodoubt'),
}.items():
    POOLS[event] = tuple(dict.fromkeys((*POOLS[event], *(n for n in candidates if n in CLIPS))))
NORMAL_EVENTS = frozenset(('tracker','crash','download_failed','load_failed','greeting','navigate','close_tab','blocked_on','blocked_off','invalid_address','page_navigate'))

def automatic_enabled(theme, enabled):
    # Kept compatible with older callers; theme is now cosmetic only.
    return bool(enabled)

def allows_event(event, enabled, extreme, in_page=True):
    return (in_page or event not in PAGE_EVENTS) and event in POOLS and (extreme or (enabled and event in NORMAL_EVENTS))
