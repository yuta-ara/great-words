"""Regression tests for standing owner permission; no real books are published."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
from press.build import write_json
from press.discover import PressError
from owner_auto_release import new_candidate, prepare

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

    def test_eligible_subset_and_preservation(self):
        for bid in ('old','good','held'):
            (self.books/(bid+'.json')).write_text('{}')
        with patch('owner_auto_release.catalogue',return_value=('prior',{'old':{'id':'old'}})), \
             patch('owner_auto_release.existing_source'), \
             patch('owner_auto_release.seed'), \
             patch('owner_auto_release.new_candidate',side_effect=lambda p,o:(p.stem,None if p.stem=='good' else 'VOLUME')), \
             patch('owner_auto_release.preview'), patch('owner_auto_release.inspect') as check:
            plan=prepare(self.out,self.site,self.root)
        self.assertEqual(plan['selected'],['good','old'])
        self.assertEqual(plan['added'],['good'])
        self.assertEqual(plan['held'],{'held':'VOLUME'})
        check.assert_called_once_with(self.out,self.site,self.root,expected_ids=['good','old'])

    def test_removal_held(self):
        with patch('owner_auto_release.catalogue',return_value=('prior',{'old':{'id':'old'}})):
            with self.assertRaisesRegex(PressError,'REMOVAL_HELD'):
                prepare(self.out,self.site,self.root)
        self.assertFalse(self.out.exists())

    def test_no_new_does_not_stage(self):
        (self.books/'old.json').write_text('{}')
        with patch('owner_auto_release.catalogue',return_value=('prior',{'old':{'id':'old'}})), \
             patch('owner_auto_release.existing_source'), \
             patch('owner_auto_release.preview') as preview:
            plan=prepare(self.out,self.site,self.root)
        self.assertEqual(plan['added'],[])
        preview.assert_not_called()
