"""Desktop checks for the local start page. No real search requests."""
from tempfile import TemporaryDirectory
from unittest.mock import patch
from time import perf_counter
from statistics import median
import sys
from froggo import Browser, QApplication, QStandardPaths, HOME, register_home_scheme
from smoke_privacy import js, until, wait


def check():
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(QStandardPaths,'writableLocation',return_value=tmp), patch.object(Browser,'refresh_filters'), patch.object(Browser,'check_security'):
        w=Browser()
        w.resize(1200,800)
        w.show()
        v=w.view()
        until(lambda:v.url().toString()==HOME and not v.page().isLoading())
        wait(350)
        assert w.home()==HOME
        assert js(v,"document.querySelector('input').placeholder").startswith('Search with DuckDuckGo')
        assert js(v,"performance.getEntriesByType('resource').length")==0
        if '--capture' in sys.argv:
            v.grab().save('../review-0.5.1/home.png')
        with patch.object(w,'navigate') as navigate:
            for query in ('tea + coffee & cake','https://example.org/a?q=a+b'):
                import json
                js(v,"document.querySelector('input').value="+json.dumps(query)+";document.forms[0].requestSubmit()")
                wait(250)
                assert navigate.called,(v.url(),query)
                navigate.assert_called_once_with(query)
                navigate.reset_mock()
        with patch.object(w,'home_options') as customize:
            js(v,"document.querySelector('.custom').click()")
            wait(250)
            customize.assert_called_once()
        w.config['bookmarks']=[dict(url='https://example.org/',title=str(i)) for i in range(10000)]
        times=[]
        for i in range(6):
            start=perf_counter()
            tab=w.open_new_tab()
            done=[]
            tab.loadFinished.connect(lambda ok:done.append((perf_counter(),ok)))
            until(lambda:done)
            assert done[0][1] and tab.url().toString()==HOME
            times.append(round((done[0][0]-start)*1000))
            assert js(tab,"document.querySelectorAll('nav a').length")==12
            w.close_tab(w.tabs.currentIndex())
            wait(100)
        print('New tab loadFinished times in ms',times,'median',median(times))
        w.resize(530,500)
        wait(150)
        assert js(v,'document.documentElement.scrollWidth<=innerWidth')
        w.close()
        wait(350)


if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['home-check'])
    app.setQuitOnLastWindowClosed(False)
    check()
