"""A5 fixed-layout proof renderer. Run in a separate process per title."""
from pathlib import Path
import os, tempfile, json, sys, re, base64, html
import fitz as z
from fontTools import subset
from fontTools.ttLib import TTFont
from convert import convert

modes=dict(qa='reveal',reversal='reveal',rank='reveal',satire='reveal',story='reveal',
           compare='spread',visual='spread',essay='single')
noise=set('問 答 答え 問い 質問 返事 常識 非常識 本音 建前 表の声 裏の声 こちら側 向こう側 その裏 読み解く 前篇 後篇 会議室 胸の内 一頁完結 解説 三流 二流 一流'.split())
def check(ok,reason):
 if not ok: raise ValueError(reason)
def validate(b):
 check(b['schema_version']==4 and b['template'] in modes,'VERSION')
 check(b['chapters'] and b['front']['preface']['blocks'] and b['back']['afterword']['blocks'],'EMPTY')
 check(not any(k in b for k in ['sources','as_of','editorial','description']) and not b['cover'].get('art'),'UNSUPPORTED_METADATA')
 ids=set()
 for ch in b['chapters']:
  check(ch['items'] and not ch.get('lead') and ch['id'] not in ids,'CHAPTER')
  ids.add(ch['id'])
  for it in ch['items']:
   name=it['id'];t=it.get('template',b['template'])
   check(name not in ids and t in modes and not it.get('source_ids') and 'split' not in it,name)
   ids.add(name)
   layout=it['layout'];m=layout['mode'];cut=layout.get('cut');a=it['blocks']
   check(a and (m==modes[t] or (t=='essay' and m=='flow')),name+' MODE')
   if t!='essay':
    check(type(cut)==int and 0<cut<len(a),name+' CUT')
    titles=layout.get('part_titles')
    if t=='compare' or titles is not None:
     check(isinstance(titles,list) and len(titles)==2 and titles[0]!=titles[1] and all(isinstance(v,str) and v.strip() and v.strip() not in noise for v in titles),name+' TITLES')
    if t=='rank':
     ranks=lambda parts:[q['speaker'] for q in parts if q['type']=='speech']
     check(ranks(a[:cut])==['三流','二流'] and a[cut].get('speaker')=='一流',name+' RANK')
    if t=='visual':check(any(x['type']=='table' for x in a[:cut]),name+' TABLE')
   else:check('cut' not in layout and 'part_titles' not in layout,name+' SINGLE')
   check(it['title'].strip() not in noise,name+' TITLE')

W,H=148*72/25.4,210*72/25.4
def rgb(h):return tuple(int(h[n:n+2],16)/255 for n in (0,2,4))
K=rgb('232222'); R=rgb('AE3225'); G=rgb('625D55'); L=rgb('CBC6BB'); C=rgb('F7F2E7'); WHITE=(1,1,1)

F={}
def fonts(tmp,book):
 text=Path(__file__).read_text()+json.dumps(book,ensure_ascii=False)+'　0123456789'
 root=Path(os.getenv('NOTO_DIR','/usr/share/fonts/opentype/noto'))
 for key,face in [('M','SerifCJK-Regular'),('B','SerifCJK-Bold'),('S','SansCJK-Regular'),('D','SansCJK-Bold')]:
  font=TTFont(root/('Noto'+face+'.ttc'),fontNumber=0)
  check('JP' in font['name'].getDebugName(1),'Expected Japanese font at TTC index zero')
  sub=subset.Subsetter();sub.populate(text=text);sub.subset(font)
  target=str(Path(tmp)/(key+'.ttf'));convert(font,target)
  F[key]=z.Font(fontfile=target)
def rect(x,y,w,h,col):p.draw_rect((x,y,x+w,y+h),color=None,fill=col)
def line(x,y,x2,y2,col=L,w=.5):p.draw_line((x,y),(x2,y2),color=col,width=w)
def txt(x,y,s,size=10,f='M',col=K,a='l'):
 s=str(s);w=F[f].text_length(s,fontsize=size);x-=w*(1 if a=='r' else .5 if a=='c' else 0)
 check(0<=x and x+w<=W+.01 and 0<y<H-8,f'OVERFLOW page {n} {s}')
 check(all(F[f].has_glyph(ord(c)) for c in s),f'GLYPH page {n} {s}')
 p.insert_text((x,y),s,fontname=f,fontfile=str(Path(tmp)/(f+'.ttf')),fontsize=size,color=col)
def mid(y,s,*args):txt(W/2,y,s,*args,a='c')
def page(head='',mark='',entry=None):
 global p,n,x,u
 p=doc.new_page(width=W,height=H);n=len(doc);x=54 if n%2 else 43;u=W-97
 if entry:toc.append([1,entry,n])
 if head:
  check(F['S'].text_length(head,fontsize=8)+F['D'].text_length(mark,fontsize=8)<u-10,f'HEADER {n}')
  txt(x,41,head,8,'S',G);txt(x+u,41,mark,8,'D',R,'r');line(x,51,x+u,51)
  txt(x+u if n%2 else x,556,str(n),9,'D',G,'r' if n%2 else 'l')
def wrap(t,w,size,f):
 end='、。！？）」』】〉》〕］ぁぃぅぇぉっゃゅょー…％：'
 while t:
  i=0;d=0
  while i<len(t) and d+F[f].text_length(t[i],fontsize=size)<=w+.01:
   d+=F[f].text_length(t[i],fontsize=size);i+=1
  while i<len(t) and i>1 and (t[i] in end or t[i-1] in '「『（【〈《〔［' or (t[i].isascii() and t[i-1].isascii() and t[i].isalnum() and t[i-1].isalnum())):i-=1
  check(i>0,"WIDTH")
  yield t[:i];t=t[i:]
def pattern(xx,yy,d,inv=False):
 for i in range(6):
  for j in range(3):
   if (i,j)==(4,1):continue
   rect(xx+i*d,yy+j*d,d*.65,d*.65,fg if inv else K)
 p.draw_circle((xx+4.65*d,yy+1.4*d),.37*d,fill=K if inv and bg==R else R,color=None)

def title(s,y=119,sz=16,face='D',accent=True):
 if accent:rect(x,y-39,21,1.6,R)
 for row in wrap(s,u,sz,face):
  txt(x,y,row,sz,face);y+=sz*1.48
 return y+23

def table(b,y):
 cols=len(b['headers']);w=u/cols
 check(2<=cols<=6 and b['rows'],'TABLE')
 txt(x,y,b['caption'],11,'B');y+=16
 line(x,y,x+u,y,R,1)
 for i,arr in enumerate([b['headers']]+b['rows']):
  check(len(arr)==cols,'CELL_COUNT')
  font='D' if i==0 else 'M'
  cells=[list(wrap(q,w-10,9.5,font)) for q in arr]
  for j,cell in enumerate(cells):
   for a,label in enumerate(cell):txt(x+5+j*w,y+18+a*14,label,9.5,font,R if i==0 else K)
  y+=14+14*max(map(len,cells));line(x,y,x+u,y)
 check(y<=526,f'TABLE_OVERFLOW {n}')
 return y+34

def body(blocks,y,pad=0,leading=17,gap=6,continuation=None):
 for i,b in enumerate(blocks):
  kind=b['type']
  if kind in ("p","speech"):check(b["text"].strip() and b["text"].strip() not in noise,"BODY_LABEL")
  check('label' not in b,'Remove editorial labels from manuscript')
  if kind=='table':
   y=table(b,y);continue
  if kind=='speech':
   text=b['text']
   if b['speaker'] not in noise:text=b['speaker']+'　'+text
   font='B';sz=13
  elif kind=='p':
   text=b['text'];sz=10;font='M'
   if not text.startswith(('「','『')):text='　'+text
  else:raise ValueError('UNSUPPORTED_BLOCK '+kind)
  rows=list(wrap(text,u-2*pad,sz,font))
  step=max(leading,sz*1.6)
  for j,l in enumerate(rows):
   capacity=int((529-y)//step)+1
   if continuation and (capacity<=0 or (capacity==1 and len(rows)-j>1) or (len(rows)-j==capacity+1 and capacity==2)):
    page(*continuation);y=97
   check(y<=529,f'OVERFLOW page {n} block {i}')
   txt(x+pad,y,l,sz,font);y+=step
  if kind=='speech':line(x+pad,y-5,x+pad+32,y-5,R,1);y+=17
  y+=gap

def item(it,chapter):
 t=it.get('template',book['template']);lay=it['layout'];m=lay['mode']
 a=it['blocks'];cut=lay.get('cut')
 if m in ('spread','reveal'):
  check((n+1)%2==int(m=='reveal'),'SIDE_CONFLICT '+it['id']+' page '+str(n+1))
 titles=lay.get('part_titles',[it['title'],''])
 mark=it['title']
 toc.append([2,mark,n+1])
 for side,bs in enumerate([a] if cut is None else [a[:cut],a[cut:]]):
  page(chapter,mark if mark!=titles[side] else book['title'])
  h=titles[side]
  if t=='essay':
   body(bs,title(h,103,15),leading=16,gap=4,continuation=(chapter,mark) if m=='flow' else None)
  elif t=='qa':
   body(bs,title(h,119 if side else 155,16,'B',False)+17,pad=7)
  elif t=='rank':
   body(bs,title(h,103,15) if h else 129,leading=16,gap=5)
  elif t=='satire':
   y=title(h,132,17,'B',False);line(x,y-16,x+u,y-16);body(bs,y+13,pad=9)
  elif t=='story':
   body(bs,title(h,125,18,'B',False)+9,leading=18,pad=10)
  elif t=='reversal':
   body(bs,title(h,116,16,'B' if side else 'D'),pad=6)
  elif t=='compare':
   y=title(h,113,16,'D',False);line(x,y-19,x+u,y-19,R);body(bs,y+10)
  elif t=='visual':
   body(bs,title(h,100,15),leading=16,gap=4)

def essay(section,tag):
 page(book['title'],tag,tag)
 blocks=section['blocks'];cut=section.get('cut',len(blocks))
 check(0<cut<=len(blocks),'FRONT_CUT')
 body(blocks[:cut],title(section['title'],115,17,'B'),continuation=(book['title'],tag))
 if cut<len(blocks):
  page(book['title'],tag);body(blocks[cut:],113,continuation=(book['title'],tag))

def cover():
 page(entry='表紙');rect(0,0,W,H,bg)
 txt(38,57,book['author'],11,'D',fg);line(38,75,W-38,75,fg)
 s=book['title'];breaks=book['cover'].get('breaks',[])
 check(breaks==sorted(set(breaks)) and all(0<i<len(s) for i in breaks),'BREAKS')
 rows=[s[a:b] for a,b in zip([0]+breaks,breaks+[len(s)])] if breaks else list(wrap(s,W-76,34,'B'))
 check(len(rows)<=4,'COVER_OVERFLOW')
 sz=min(70,272/len(rows),min((W-76)/F['B'].text_length(r,fontsize=1) for r in rows))
 check(sz>=28,'COVER_SIZE')
 for i,r in enumerate(rows):txt(36,115+sz*(1+1.2*i),r,sz,'B',fg)
 pattern(40,450,18,True)
 if book.get('subtitle'):txt(38,546,book['subtitle'],11,'S',fg)
 page();rect(0,0,W,H,C);pattern(43,480,12)
 page(entry='扉')
 for j,r in enumerate(wrap(s,u,20,'B')):mid(220+j*32,r,20,'B')
 if book.get('subtitle'):mid(364,book['subtitle'],10,'S',R)
 mid(518,book['author'],11,'D')

def compose():
 cover();essay(book['front']['preface'],'はじめに')
 first=n+1
 count=sum(1+len(ch['items']) for ch in book['chapters'])+2
 for i in range(math.ceil(count/13)):page(entry='目次' if not i else None)
 for ci,ch in enumerate(book['chapters'],1):
  page(entry=ch['title']);rect(0,0,W,H,C)
  txt(x,85,'第 '+str(ci)+' 章',13,'D',R);line(x,103,x+u,103,K)
  txt(x,242,str(ci).zfill(2),90,'B',R);title(ch['title'],314,20,'B',False)
  pattern(x,489,14)
  for it in ch['items']:item(it,ch['title'])
 essay(book['back']['afterword'],'おわりに')
 page(entry='奥付')
 y=title(book['title'],246,17,'B')
 for row in book['back']['colophon']:
  txt(x,y,row['label'],9,'D');check(F['D'].text_length(row['label'],fontsize=9)<78,'COLOPHON')
  for part in wrap(row['text'],u-84,9,'M'):txt(x+84,y,part,9);y+=16
  y+=11
 check(y<550,'COLOPHON')
 page(entry='裏表紙');rect(0,0,W,H,bg);pattern(40,70,18,True)
 for j,r in enumerate(wrap(book['back'].get('blurb',book['title']),W-80,22,'B')):
  check(j<8,'BLURB');txt(40,214+j*34,r,22,'B',fg)
 line(40,504,W-40,504,fg);txt(40,544,book['author'],11,'D',fg)
 fill_contents(first,count)

def fill_contents(first,count):
 global p,x
 entries=toc[2:-2]
 entries=entries[:1]+entries[2:]
 check(len(entries)==count,'TOC')
 for j,(level,s,dest) in enumerate(entries):
  pg=first+j//13;p=doc[pg-1];x=54 if pg%2 else 43
  if j%13==0:txt(x,69,'目　次',15,'B',R);line(x,87,x+u,87)
  y=122+(j%13)*32;f='D' if level==1 else 'M'
  check(F[f].text_length(s,fontsize=10)<u-42,'TOC_TITLE '+s)
  txt(x+(13 if level==2 else 0),y,s,10,f,R if level==1 else K)
  txt(x+u,y,str(dest),9,'S',G,'r')
  p.insert_link({'kind':z.LINK_GOTO,'from':z.Rect(x,y-14,x+u,y+6),'page':dest-1})

if __name__=='__main__':
 import math
 book=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
 validate(book)
 out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
 bg,fg={'red':(R,C),'paper':(C,K),'ink':(rgb('192D38'),C)}[book['cover']['palette']]
 with tempfile.TemporaryDirectory() as tmp:
  fonts(tmp,book)
  doc=z.open();toc=[]
  compose()
  doc.set_toc(toc);doc.set_pagelayout("TwoPageRight")
  doc.set_metadata({'title':book['title'],'author':book['author']})
  doc.save(out/'selection.pdf',garbage=4,deflate=True)
  print(len(doc),'pages')
  from reader import export
  export(doc,out)

