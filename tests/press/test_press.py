import unittest,json,tempfile,sys,copy
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'scripts'))
from press.discover import strict,read,PressError,sha
from press.validate import validate
from press.legacy import convert,REG
from press.baseline import snapshot,historical_bytes
from press.document import document
from press.render import render,expected_values
from press.build import value_list
from press.catalog import make_catalog
from press.quality import duplicate_candidates,score_review
from press.benchmark import summary,dataset_check
from xml.etree import ElementTree as ET
class Structure(unittest.TestCase):
    def fixture(self,name='sample-flow'):return json.loads((ROOT/'tests/fixtures'/f'{name}.json').read_bytes())
    def test_v3(self):
        for p in (ROOT/'tests/fixtures').glob('*.json'):
            b,raw=read(p);validate(b);d=document(b);groups=render(d,lambda _: 'image.jpg');self.assertEqual(value_list(ET.fromstring('<body>'+''.join(groups.values())+'</body>')),expected_values(d))
    def test_strict(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":1e999}',b'{"x":"\\ud800"}',b'\xef\xbb\xbf{}'):
            with self.subTest(raw=raw):
                with self.assertRaises((PressError,ValueError)):strict(raw)
    def test_invalid(self):
        for path,patch in [
            ('unknown',lambda b:b.update(status='public')),
            ('bad_version',lambda b:b.update(version='01.0.0')),
            ('date',lambda b:b.update(as_of='2025-02-29')),
            ('split',lambda b:b['chapters'][0]['items'][0].update(split=1)),
            ('source',lambda b:b['chapters'][0]['items'][0].update(source_ids=['invalid'])),
            ('duplicate',lambda b:b['chapters'].append(copy.deepcopy(b['chapters'][0]))),
            ('blank',lambda b:b.update(title='  ')),
            ('newline',lambda b:b.update(title='a\nb')),
            ('table',lambda b:b['chapters'][0]['items'][0]['blocks'].append(dict(type='table',caption='test',headers=['a','b'],rows=[['a','b','c']]))),
        ]:
            b=self.fixture();patch(b)
            with self.subTest(case=path),self.assertRaises(PressError):validate(b)
    def test_compare(self):
        b=self.fixture('sample-compare');b['chapters'][0]['items'][0]['blocks'][1]['label']=b['chapters'][0]['items'][0]['blocks'][0]['label']
        with self.assertRaises(PressError):validate(b)
    def test_legacy_baseline(self):
        frozen=json.loads((ROOT/'schemas/legacy-baseline.json').read_text())
        self.assertEqual(frozen,snapshot())
        self.assertEqual(26,len(frozen['order']))
        self.assertEqual(31,len(REG['templates']))
        self.assertEqual(57,len(frozen['entries']))
    def test_old_fields(self):
        # Independent reference: old catalogue resolver and old Web-visible field order.
        from template_catalog import resolve_template
        registry=json.loads((ROOT/'templates/web-preview.json').read_bytes())
        fallback=[]
        for p in [*(ROOT/'books'/(id+'.json') for id in REG['baseline_order']),*(ROOT/'templates/samples').glob('*.json')]:
            raw=historical_bytes(p.stem) if p.parent==ROOT/'books' else p.read_bytes();b=strict(raw);converted,ledger=convert(b);old=resolve_template(b,registry)
            self.assertEqual(ledger['effective'],old)
            if ledger['requested']!=old:fallback.append(b['id'])
            for ch,actual in zip(b['chapters'],converted['chapters']):
                self.assertEqual(ch['title'],actual['title'])
                original=[x for x in b['items'] if x['chapter']==ch['id']]
                self.assertEqual([x['theme'] for x in original],[x['title'] for x in actual['items']])
                for x,y in zip(original,actual['items']):
                    expected=[x[k] for side in ('left','right') for k,_ in registry['templates'][old][side] if x.get(k)]
                    self.assertEqual(expected,[v['text'] for v in y['blocks']])
                    for side in ('left','right'):
                        for k,label in registry['templates'][old][side]:
                            if old=='tier' and k=='question':continue
                            label=b.get('template_labels',{}).get(k) or label
                            if x.get(k) and label:self.assertTrue(any(v.get('label')==label and v['text']==x[k] for v in y['blocks']))
            self.assertEqual(raw,historical_bytes(p.stem) if p.parent==ROOT/'books' else p.read_bytes())
        self.assertEqual(set(fallback),{'corporate-rpg-wiki','human-bugs','professional-combat-power','study-after-ai','why-useless-work'})
class Catalogue(unittest.TestCase):
    def test_1000_and_10000(self):
        for n in (1000,10000):
            records=[{'id':f'b{i:05}','key':'a'*64,'rank':[1,i,f'b{i:05}'],'row':{'id':f'b{i:05}','title':f'題{i}','category':'試験'},'output_hashes':dict.fromkeys(('book.html','book.epub','book.pdf','cover.jpg','thumb.jpg'),'b'*64)} for i in range(n)]
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);c=make_catalog(records,root);m=json.loads((root/c['manifest']).read_bytes());self.assertEqual(n,m['total']);self.assertEqual(len(m['shards']),n//100)
                self.assertTrue(all(s['count']<=100 and sha((root/s['path']).read_bytes())==s['sha256'] for s in m['shards']))
                self.assertEqual(len(json.loads((root/m['shards'][0]['path']).read_bytes())),100)
                detail=root/'releases'/c['release']/'detail';search=root/'releases'/c['release']/'search'
                self.assertEqual(sum(len(json.loads(p.read_bytes())) for p in detail.glob('*.json')),n)
                self.assertEqual(sum(len(json.loads(p.read_bytes())) for p in search.glob('*.json')),n)
                self.assertEqual(c,make_catalog(records,root))
    def test_duplicate(self):
        self.assertEqual(duplicate_candidates([('a','これは同じ文です。'),('b','これは同じ文です。')]),[('a','b',1.0)])
class Quality(unittest.TestCase):
    def test_benchmark_data(self):
        a=json.loads((ROOT/'editorial/examples/reference-v1.json').read_bytes());b=json.loads((ROOT/'editorial/benchmark/anchors-v1.json').read_bytes())
        self.assertEqual(dataset_check(a,b),30)
        c=json.loads((ROOT/'editorial/examples/guide-extracted-v1.json').read_bytes());self.assertEqual(dataset_check(a,b,c),142)
        d=json.loads((ROOT/'editorial/examples/supplement-v1.json').read_bytes());self.assertEqual(dataset_check(a,b,c,d),150)
        self.assertEqual(dataset_check(a,c,d),140);self.assertEqual(len(b['pairs']),10)
        self.assertEqual(len({p['id'] for x in (a,b,c,d) for p in x['pairs']}),150)
    def test_wilson(self):
        groups=[dict(group_id=i,category=str(i//10),result='W' if i%10<7 else 'L' if i%10<9 else 'T') for i in range(40)]
        d=summary(groups);self.assertAlmostEqual(d['net'],.5);self.assertTrue(d['primary_threshold'])
    def test_self_approval(self):
        with self.assertRaises(PressError):score_review({'reviewer':'writer'}, {}, ['writer'])
    def test_release_unconfigured(self):
        from press.release import settings
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{},clear=True),self.assertRaises(PressError):settings()
if __name__=='__main__':unittest.main()
