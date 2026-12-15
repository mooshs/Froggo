"""Run isolated JS fixtures with Node or the Qt runtime shipped with Froggo."""
import shutil
import subprocess
import unittest

def evaluate_js(source):
    if shutil.which('node'):
        return subprocess.check_output(['node', '-e', source], text=True)
    try:
        from PySide6.QtCore import QCoreApplication
        from PySide6.QtQml import QJSEngine
    except ImportError:
        raise unittest.SkipTest('Requires Node or PySide6.QtQml')
    app = QCoreApplication.instance() or QCoreApplication(['js-tests'])
    engine = QJSEngine()
    # Qt JS requires a binding in empty catch clauses (Chromium accepts both forms).
    source = source.replace("catch{}", "catch(ignored){}")
    result = engine.evaluate('var global=this; var console={log:function(value){return value;}};\n' + source)
    if result.isError():
        raise AssertionError(result.toString())
    return result.toString()

