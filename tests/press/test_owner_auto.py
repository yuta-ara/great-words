"""Regression tests for standing owner permission; no real books are published."""
import sys
import subprocess
import json
from contextlib import ExitStack
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
from press.build import write_json, FILES
from press.discover import sha, read
from press.catalog import make_catalog
from pages import catalogue
from press.discover import PressError
from owner_auto_release import new_candidate, prepare, stage, classify

class OwnerAuto(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.out=self.root/'out'
        self.site=self.root/'site'
        self.books=self.root/'books'
        self.books.mkdir()

    def fake_record(self, bid, chars=46000):
        record=dict(id=bid,legacy=False,body_characters=chars,
                    checks=dict(epubcheck=True,pdf_pages=200,phone_pages=270))
        write_json(self.out/'records'/(bid+'.json'),record)
        return record,False

    def test_new_candidate_volume_gate(self):
        with patch('owner_auto_release.build_one',side_effect=lambda p,o,e:self.fake_record(p.stem,30000)):
            self.assertEqual(new_candidate(self.books/'held.json',self.out),('held','VOLUME'))
        self.assertFalse((self.out/'records/held.json').exists())
        with patch('owner_auto_release.build_one',side_effect=lambda p,o,e:self.fake_record(p.stem)):
            self.assertEqual(new_candidate(self.books/'good.json',self.out),('good',None))
        self.assertTrue((self.out/'records/good.json').is_file())

    def test_removal_held(self):
        with patch('owner_auto_release.catalogue',return_value=('prior',{'old':{'id':'old'}})):
            with self.assertRaisesRegex(PressError,'REMOVAL_HELD'):
                prepare(self.out,self.site,self.root)
        self.assertFalse(self.out.exists())


class Editions(unittest.TestCase):
    """Real catalogues, Git history, selection and installation. Stub media generation only."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out, self.site = self.root/'out', self.root/'site'
        self.old = self.root/'books/old.json'
        self.fresh = self.root/'books/new.json'
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict('os.environ', ARAKI_ISOLATED_TEST='1'))
        for name, value in dict(
                validate=lambda b: None,
                document=lambda b: dict(b, legacy=None, toc=[]),
                body_characters=lambda d: 45000,
                key_for=lambda doc,raw:sha(raw),
                verify_object=lambda doc,dest,flag:dict(epubcheck=True,pdf_pages=200),
                build_one=self.build).items():
            stack.enter_context(patch('owner_auto_release.'+name, value))
        self.source(self.old, '1.9.0', 'first')
        rec,_ = self.build(self.old, self.root, True)
        rec['rank'] = [1,999999,'old']
        self.prior = rec['row']
        write_json(self.root/'current.json',make_catalog([rec],self.root))
        self.pointer = (self.root/'current.json').read_bytes()
        self.git('init','-q')
        self.git('add','books')
        self.git('commit','-qm','original')

    def git(self,*args):
        subprocess.run(['git','-c','user.name=Test','-c','user.email=test@example.invalid',
                        *args],cwd=self.root,check=True)

    def source(self,path,version='1.0.0',body='changed',title=None):
        write_json(path,dict(id=path.stem,schema_version=4,title=title or path.stem,
                             version=version,body=body))

    def build(self,path,out,epub):
        b,raw=read(path)
        if b['body']=='fail':
            raise PressError('V4_LAYOUT')
        bid=path.stem
        key=sha(raw)
        folder=Path('objects')/bid/key
        (out/folder).mkdir(parents=True,exist_ok=True)
        for f in FILES:
            (out/folder/f).write_bytes(raw)
        row=dict(id=bid,title=b['title'],version=b['version'],key=key,
                 html=str(folder/'book.html'),pdf=str(folder/'book.pdf'),
                 epub=str(folder/'book.epub'),thumb=str(folder/'thumb.jpg'))
        rec=dict(id=bid,row=row,version=b['version'],key=key,
                 output_hashes={f:key for f in FILES},input_sha256=key,
                 body_characters=45000,checks=dict(epubcheck=True,pdf_pages=200),legacy=False)
        write_json(out/'records'/(bid+'.json'),rec)
        return rec,False

    def test_noop(self):
        self.assertFalse(prepare(self.out,self.site,self.root)['revised'])
        self.assertFalse(self.site.exists())

    def test_rejected_editions(self):
        for version,title,code in [('1.9.0','old','VERSION_CONFLICT'),
                                   ('1.8.9','old','VERSION_DOWNGRADE'),
                                   ('2.0.0','other','TITLE_CHANGED'),
                                   ('1.09.0','old','INVALID_VERSION')]:
            with self.subTest(version=version):
                self.source(self.old,version,title=title)
                with self.assertRaisesRegex(PressError,code):
                    classify(self.prior,self.old)
        self.source(self.old,'1.9.0')
        with self.assertRaisesRegex(PressError,'VERSION_CONFLICT'):
            prepare(self.out,self.site,self.root)
        self.assertEqual((self.root/'current.json').read_bytes(),self.pointer)

    def publish(self):
        plan=prepare(self.out,self.site,self.root)
        self.assertEqual((self.root/'current.json').read_bytes(),self.pointer)
        stage(self.out,self.site,self.root)
        tag,rows=catalogue(self.root)
        audit=json.loads((self.root/'releases'/tag/'owner-release.json').read_bytes())
        self.assertEqual(audit['independent_review'],'not_performed')
        self.assertEqual({a['id'] for a in audit['editions']},set(plan['added']+plan['revised']))
        self.assertTrue((self.root/self.prior['html']).is_file())
        return plan,rows

    def test_single_patch(self):
        self.source(self.old,'1.9.1')
        plan,rows=self.publish()
        self.assertEqual(plan['revised'],['old'])
        self.assertEqual(rows['old']['version'],'1.9.1')

    def test_mixed_numeric_upgrade(self):
        self.source(self.old,'1.10.0')
        self.source(self.fresh)
        plan,rows=self.publish()
        self.assertEqual(plan['added'],['new'])
        self.assertEqual(plan['revised'],['old'])
        self.assertEqual(rows['old']['version'],'1.10.0')
        self.assertEqual(set(rows),{'old','new'})

    def test_rejected_revision_survives_later_new_push(self):
        self.source(self.old,'1.9.0')
        self.git('add','books')
        self.git('commit','-qm','conflict')
        self.source(self.fresh)
        plan,rows=self.publish()
        self.assertEqual(plan['held'],{'old':'VERSION_CONFLICT'})
        self.assertEqual(rows['old'],self.prior)
        self.assertIn('new',rows)
        self.assertEqual(read(self.old)[0]['body'],'changed')

    def test_failed_revision_stays_old(self):
        self.source(self.old,'2.0.0','fail')
        self.source(self.fresh)
        plan,rows=self.publish()
        self.assertEqual(plan['held'],{'old':'V4_LAYOUT'})
        self.assertEqual(rows['old'],self.prior)
        self.assertIn('new',rows)

    def test_invalid_new_does_not_block_revision(self):
        self.source(self.old,'2.0.0')
        self.fresh.write_text('{')
        plan,rows=self.publish()
        self.assertEqual(plan['held'],{'new':'INVALID_JSON'})
        self.assertEqual(rows['old']['version'],'2.0.0')
        self.assertNotIn('new',rows)

    def test_corrupted_stage_keeps_pointer(self):
        self.source(self.old,'2.0.0')
        prepare(self.out,self.site,self.root)
        (self.site/catalogue(self.site)[1]['old']['pdf']).write_bytes(b'broken')
        with self.assertRaisesRegex(PressError,'HASH'):
            stage(self.out,self.site,self.root)
        self.assertEqual((self.root/'current.json').read_bytes(),self.pointer)

    def test_changed_input_keeps_pointer(self):
        self.source(self.old,'2.0.0')
        prepare(self.out,self.site,self.root)
        self.source(self.old,'2.0.0','later')
        with self.assertRaisesRegex(PressError,'STALE'):
            stage(self.out,self.site,self.root)
        self.assertEqual((self.root/'current.json').read_bytes(),self.pointer)
