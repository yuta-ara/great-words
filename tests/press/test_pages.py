import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
from press.build import FILES, write_json
from press.discover import sha, PressError
from press.catalog import make_catalog
from pages import inspect, install


class Pages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.site = self.root/'site'
        self.out = self.root/'out'
        write_json(self.root/'current.json', make_catalog([],self.root))
        self.old = (self.root/'current.json').read_bytes()
        book = dict(id='demo', version='1.0.0', schema_version=4, title='校正')
        source = self.root/'books/demo.json'
        write_json(source, book)
        prefix='objects/demo/'+('f'*64)+'/'
        folder=self.site/prefix
        folder.mkdir(parents=True)
        self.pdf=folder/'book.pdf'
        for name in FILES:
            (folder/name).write_bytes(name.encode())
        row=dict(book,html=prefix+'book.html',pdf=prefix+'book.pdf',
                 epub=prefix+'book.epub',thumb=prefix+'thumb.jpg')
        rec=dict(book,key='f'*64,rank=[1,0,'demo'],row=row,legacy=False,
                 checks=dict(epubcheck=True),input_sha256=sha(source.read_bytes()),
                 output_hashes={name:sha(name.encode()) for name in FILES})
        write_json(self.out/'records/demo.json',rec)
        write_json(self.site/'current.json',make_catalog([rec],self.site))

    def test_empty_shelf_validation_does_not_authorize_removal(self):
        (self.root/'books/demo.json').unlink()
        (self.out/'records/demo.json').unlink()
        empty = self.root/'empty'
        write_json(empty/'current.json', make_catalog([], empty))
        tag, records = inspect(self.out, empty, self.root)
        self.assertEqual(records, [])
        with self.assertRaisesRegex(PressError, 'INCOMPLETE'):
            install(empty, tag, records, root=self.root, owner=True)
        self.assertEqual(self.old, (self.root/'current.json').read_bytes())
        write_json(self.out/'records/stale.json', {})
        with self.assertRaisesRegex(PressError, 'INCOMPLETE'):
            inspect(self.out, empty, self.root)

    def test_volume_lower_bounds_only(self):
        from owner_auto_release import volume_ok
        record=dict(body_characters=46000,checks=dict(pdf_pages=222))
        self.assertTrue(volume_ok(record))
        record['checks']['phone_pages']=306
        self.assertTrue(volume_ok(record))
        record['checks']['pdf_pages']=223
        self.assertTrue(volume_ok(record))
        record=dict(body_characters=100000,checks=dict(pdf_pages=300))
        self.assertTrue(volume_ok(record))
        record=dict(body_characters=39999,checks=dict(pdf_pages=200))
        self.assertFalse(volume_ok(record))
        record=dict(body_characters=46000,checks=dict(pdf_pages=179))
        self.assertFalse(volume_ok(record))

    def test_media_missing_or_hash_changed(self):
        inspect(self.out,self.site,self.root)
        self.pdf.write_bytes(b'bad')
        with self.assertRaisesRegex(PressError,'HASH'):
            inspect(self.out,self.site,self.root)
        self.pdf.unlink()
        with self.assertRaisesRegex(PressError,'MISSING'):
            inspect(self.out,self.site,self.root)

    def test_unsigned_keeps_pointer(self):
        tag,records=inspect(self.out,self.site,self.root)
        with self.assertRaisesRegex(PressError,'APPROVAL_MISSING'):
            install(self.site,tag,records,self.root/'private','',self.root)
        self.assertEqual(self.old,(self.root/'current.json').read_bytes())
        self.assertFalse((self.root/'objects').exists())

    def test_copy_before_switch(self):
        tag,records=inspect(self.out,self.site,self.root)
        # Exercise file transfer in a temporary tree only.
        with patch('pages.approval'):
            install(self.site,tag,records,self.root/'private','',self.root)
        self.assertEqual(inspect(self.out,self.root,self.root)[0],tag)

    def test_explicit_subset_keeps_unapproved_input_out_of_shelf(self):
        # A malformed/unapproved sibling may be held while a valid new book
        # proceeds. Default signed inspection must remain all-or-nothing.
        write_json(self.root/'books/held.json',dict(id='held',version='1.0.0',schema_version=4,title='保留'))
        with self.assertRaisesRegex(PressError,'MISSING'):
            inspect(self.out,self.site,self.root)
        tag,records=inspect(self.out,self.site,self.root,expected_ids={'demo'})
        self.assertEqual([r['id'] for r in records],['demo'])
        with self.assertRaisesRegex(PressError,'SELECTION'):
            inspect(self.out,self.site,self.root,expected_ids={'demo','held'})
        install(self.site,tag,records,root=self.root,owner=True)
        self.assertEqual(inspect(self.out,self.root,self.root,expected_ids={'demo'})[0],tag)
