"""Shared typography-only cover, optionally with hash-addressed artwork."""
import subprocess
from PIL import Image,ImageDraw,ImageFont
from .validate import graphemes
from .discover import ROOT,PressError
PALETTES={'paper':('#F6EEDB','#241F1B','#A23120'),'ink':('#192D38','#FFF8E6','#F5B850'),'red':('#962D23','#FFF6E0','#FFE19B')}
def font_file(pattern='Noto Sans CJK JP:style=Bold'):
    p=subprocess.check_output(['fc-match','-f','%{file}\n%{index}',pattern],text=True).splitlines()
    if len(p)!=2 or 'Noto' not in p[0]: raise PressError('MISSING_FONT',exit_code=3)
    return p[0],int(p[1])
def font(size):
    p,i=font_file()
    return ImageFont.truetype(p,size,index=i)
def wrap(draw,text,size,width,max_lines,manual=None):
    f=font(size); gs=graphemes(text)
    if manual:
        points=[0]+manual+[len(gs)]; lines=[''.join(gs[a:b]) for a,b in zip(points,points[1:])]
    else:
        # Dynamic programming: minimum line count and then minimum squared raggedness.
        forbidden_start='、。，．！？）」』】〕〉》］｝ー…'
        forbidden_end='（「『【〔〈《［｛'
        def legal(i):
            if not 0<i<len(gs):return True
            a,b=gs[i-1],gs[i]
            return not (b[0] in forbidden_start or a[-1] in forbidden_end or (a[-1].isascii() and a[-1].isalnum() and b[0].isascii() and b[0].isalnum()))
        states={0:(0,0,[])}
        for i in range(len(gs)):
            if i not in states:continue
            prev=states[i]
            if prev[0]>=max_lines:continue
            for j in range(i+1,len(gs)+1):
                part=''.join(gs[i:j]); w=draw.textlength(part,font=f)
                if w>width:break
                if not legal(j):continue
                candidate=(prev[0]+1,prev[1]+(width-w)**2+(width**2 if j==len(gs) and j-i==1 and i else 0),prev[2]+[part])
                if j not in states or candidate[:2]<states[j][:2]:states[j]=candidate
        if len(gs) not in states:return None
        lines=states[len(gs)][2]
    if len(lines)>max_lines or any(draw.textlength(l,font=f)>width for l in lines):return None
    return f,lines
def make_cover(meta,destination,root=ROOT):
    w,h=1600,2560
    cover=meta['cover'];bg,fg,accent=PALETTES[cover['palette']]
    # Legacy colors remain in their original color family; use contrasting title.
    if 'legacy_color' in cover:
        bg=cover['legacy_color'];rgb=[int(bg[i:i+2],16)/255 for i in (1,3,5)]
        lum=sum(a*(b/12.92 if b<=.04045 else ((b+.055)/1.055)**2.4) for a,b in zip((.2126,.7152,.0722),rgb))
        fg='#FFFFFF' if lum<.179 else '#000000';accent=fg
    im=Image.new('RGB',(w,h),bg);d=ImageDraw.Draw(im)
    x=int(w*.08);width=int(w*.84)
    d.rectangle((x,int(h*.07),x+int(w*.09),int(h*.07)+10),fill=accent)
    for size in range(int(w*.11),int(w*.06)-1,-4):
        r=wrap(d,meta['title'],size,width,4,cover.get('breaks'))
        if r and len(r[1])*size*1.18<h*.38:break
    else: raise PressError('COVER_OVERFLOW','/title',exit_code=3)
    f,lines=r
    for i,line in enumerate(lines):d.text((x,int(h*.14+i*size*1.18)),line,font=f,fill=fg,anchor='lt')
    if meta.get('subtitle'):
        size=int(w*.04);r=wrap(d,meta['subtitle'],size,width,3)
        if not r:raise PressError('COVER_OVERFLOW','/subtitle',exit_code=3)
        f,lines=r
        for i,line in enumerate(lines):d.text((x,int(h*.55+i*size*1.3)),line,font=f,fill=fg,anchor='lt')
    if 'art' in cover:
        with Image.open(root/'assets'/(cover['art']['sha256']+'.jpg')) as art:
            art.thumbnail((width,int(h*.16)),Image.Resampling.LANCZOS);im.paste(art,(x+(width-art.width)//2,int(h*.67)))
    f=font(int(w*.035));names=[a for a in (meta.get('author'),'荒木書店') if a]
    for i,name in enumerate(dict.fromkeys(names)):
        if d.textlength(name,font=f)>width:raise PressError('COVER_OVERFLOW','/author',exit_code=3)
        d.text((x,int(h*(.85+.045*i))),name,font=f,fill=fg,anchor='lt')
    im.save(destination/'cover.jpg',quality=92,subsampling=0,optimize=True)
    im.thumbnail((240,384),Image.Resampling.LANCZOS);im.save(destination/'thumb.jpg',quality=85,subsampling=0)
