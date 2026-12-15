import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile
from PySide6.QtCore import QUrl
from froggo import Blocker
from privacy import cookie_allowed
from profile_crypto import migrate, read_private, write_private, FILES
from protections import (blocked_reason, strict_tracker, expire_history, suspicious,
                         download_risk, parse_domains, domain_lists)
import updates
import start_portable
import signature_fixture


class Temp(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)


@unittest.skipUnless(os.name=='nt','Windows DPAPI')
class Storage(Temp):
    def test_migration_and_reopen(self):
        for name in FILES:
            (self.root/name).write_text(json.dumps({'url':'https://private.example/'}))
        self.assertEqual(migrate(self.root),migrate(self.root))
        for name in FILES:
            self.assertFalse((self.root/name).exists())
            path=self.root/(name+'.dpapi')
            self.assertNotIn(b'private.example',path.read_bytes())
            self.assertEqual(read_private(path)['url'],'https://private.example/')

    def test_failed_migration_keeps_original(self):
        old=self.root/'settings.json'
        old.write_text('{}')
        with patch('profile_crypto.crypt',side_effect=OSError('failed')), self.assertRaises(OSError):
            migrate(self.root)
        self.assertEqual(old.read_text(),'{}')
        self.assertEqual(list(self.root.iterdir()),[old])

    def test_conflicting_files_not_overwritten(self):
        old=self.root/'settings.json'
        old.write_text('{}')
        new=self.root/'settings.json.dpapi'
        write_private(new,{'test':1})
        with self.assertRaises(ValueError): migrate(self.root)
        self.assertEqual(read_private(new),{'test':1})
        self.assertTrue(old.exists())

    def test_corruption_rejected(self):
        new=self.root/'settings.json.dpapi'
        write_private(new,{'test':1})
        text=new.read_text()
        new.write_text(text[:-16]+'AAAAAAAAAAAAAAAA')
        with self.assertRaises((ValueError,OSError)): migrate(self.root)


class Protections(Temp):
    def test_expiration(self):
        rows=[dict(time=10),dict(time=100000),dict(time='bad')]
        self.assertIs(expire_history(rows,0),rows)
        self.assertEqual(expire_history(rows,1,100002),rows[1:2])

    def test_download_warnings(self):
        for name in ['screen.png.exe','a.BAT ','z.ps1','name\u202e.txt']:
            self.assertTrue(download_risk(name))
        self.assertFalse(download_risk('file.png'))

    def test_domain_warnings(self):
        for url in ('https://g00gle.com/','https://paypal-login.example','https://name@example.org'):
            self.assertTrue(suspicious(url))
        for url in ('https://google.com','https://login.microsoft.com','https://example.org/?q=g00gle.com'):
            self.assertFalse(suspicious(url))

    def test_threat_lists(self):
        entries=parse_domains('\n'.join('bad%d.example'%i for i in range(105))+'\nco.uk')
        self.assertNotIn('co.uk',entries)
        rules=dict(malware_domains=entries)
        self.assertTrue(blocked_reason('https://sub.bad3.example/',set(),rules))
        self.assertFalse(blocked_reason('https://notbad3.example/',set(),rules))

    def test_invalid_feed_preserves_cache(self):
        path=self.root/'malware_domains.txt'
        path.write_text('\n'.join('bad%d.example'%i for i in range(105)))
        with patch('protections.fetch',return_value='<html>oops'):
            data,_=domain_lists(self.root,['malware_domains'],True,True)
        self.assertEqual(len(data['malware_domains']),105)
        self.assertNotIn('html',path.read_text())

    def test_cookie_and_tracker_policy(self):
        self.assertFalse(cookie_allowed(Mock(thirdParty=True),True))
        self.assertTrue(cookie_allowed(Mock(thirdParty=False),True))
        self.assertTrue(cookie_allowed(Mock(thirdParty=True),False))
        self.assertTrue(strict_tracker('https://a.com','https://b.com','ping'))
        self.assertFalse(strict_tracker('https://media.a.com','https://a.com','ping'))
        self.assertFalse(strict_tracker('https://a.com','https://b.com','media'))

    def test_gpc_header(self):
        obj=Blocker()
        info=Mock()
        info.requestUrl.return_value=QUrl('https://example.org')
        info.firstPartyUrl.return_value=QUrl('https://example.org')
        info.resourceType.return_value.name='ResourceTypeMainFrame'
        obj.interceptRequest(info)
        info.setHttpHeader.assert_not_called()
        obj.privacy=(True,False)
        obj.interceptRequest(info)
        info.setHttpHeader.assert_called_once_with(b'Sec-GPC',b'1')


class Updates(Temp):
    @unittest.skipUnless(os.name=='nt','Windows CNG')
    def test_real_signature_and_tamper(self):
        text=b'Froggo offline signature verification fixture'
        sig=base64.b64decode(signature_fixture.TEST_SIGNATURE)
        with patch.object(updates,'PUBLIC_MODULUS',signature_fixture.TEST_KEY):
            updates.verify(text,sig)
            with self.assertRaises(ValueError): updates.verify(text+b'!',sig)
        with self.assertRaises(ValueError): updates.verify(text,sig)

    def test_no_downgrade_or_prerelease(self):
        for version in ('0.2.10','0.3.0','../tmp','0.3.1-beta'):
            with self.assertRaises(ValueError): updates.validate({},version,'0.3.0')

    def test_bad_zip(self):
        path=self.root/'test.zip'
        with ZipFile(path,'w') as z: z.writestr('Froggo-0.3.1/../evil','invalid')
        meta=dict(size=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        with self.assertRaises(ValueError): updates.unpack(path,'0.3.1',meta,self.root)
        meta['sha256']='0'*64
        with self.assertRaises(ValueError): updates.unpack(path,'0.3.1',meta,self.root)

    def test_failed_setup_retains_active_version_and_rollback(self):
        v='0.5.2'
        path=self.root/(v+'.zip')
        with ZipFile(path,'w') as z: z.writestr('Froggo-'+v+'/bootstrap.py','')
        meta=dict(size=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        state=start_portable.read_state(self.root)
        (self.root/'pending.json').write_text(json.dumps(dict(version=v,document={})))
        with patch('start_portable.validate',return_value=meta),patch('start_portable.subprocess.run',side_effect=OSError),self.assertRaises(OSError):
            start_portable.activate(self.root,state)
        self.assertEqual(start_portable.read_state(self.root),state)
        with ZipFile(path,'a') as z:
            for name in ('runtime/python.exe','runtime/pythonw.exe','froggo.py'):
                z.writestr('Froggo-'+v+'/'+name,'fixture')
        meta.update(size=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        with patch('start_portable.validate',return_value=meta),patch('start_portable.subprocess.run'):
            new=start_portable.activate(self.root,state)
        self.assertEqual(new['active'],v)
        with patch.object(start_portable,'ROOT',self.root/v):
            self.assertEqual(start_portable.activate(self.root,new,True)['active'],updates.VERSION)
    def test_invalid_version_state(self):
        path=self.root/'versions.json'
        for raw in ('{', '[]', '{}','{"active":null,"previous":null}',
                    '{"active":"0.3.1","previous":false}', '{"active":"../bad","previous":null}'):
            path.write_text(raw)
            with self.assertRaises(ValueError):
                start_portable.read_state(self.root)

    def test_missing_rollback_keeps_pointer(self):
        state=dict(active=updates.VERSION,previous='0.3.2')
        path=self.root/'versions.json'
        path.write_text(json.dumps(state))
        with self.assertRaises(ValueError):
            start_portable.activate(self.root,state,True)
        self.assertEqual(start_portable.read_state(self.root),state)

    def test_rolled_back_update_is_not_downloaded_again(self):
        runtime=self.root/'runtime'
        runtime.mkdir()
        (runtime/'python.exe').touch()
        (self.root/'.froggo-updates'/'0.5.2').mkdir(parents=True)
        response=json.dumps(dict(tag_name='v0.5.2',draft=False,prerelease=False))
        with patch.object(updates,'ROOT',self.root), patch.object(updates,'base_folder',return_value=self.root), patch.object(updates,'fetch',return_value=response) as fetch:
            report,available=updates.check_app(True)
        self.assertTrue(available)
        self.assertIn('Already installed',report)
        fetch.assert_called_once()
        self.assertFalse((self.root/'.froggo-updates'/'pending.json').exists())


class SiteData(unittest.TestCase):
    def test_exact_browser_origin(self):
        from privacy import site_origin
        cases=[
            ('https://user:pass@shop.example:443/cart?item=1#fragment','https://shop.example'),
            ('http://example.org:80/test','http://example.org'),
            ('https://example.org:8443/p','https://example.org:8443'),
            ('http://[::1]:8080/x','http://[::1]:8080'),
            ('https://ex\u00e4mple.org/','https://xn--exmple-cua.org')]
        for source,expected in cases:
            self.assertEqual(bytes(site_origin(QUrl(source)).toEncoded()).decode(),expected)
