"""A5 PDF wrapper; no cover and no independent text construction."""
from weasyprint import HTML
from pypdf import PdfReader
from .html import full
from .discover import PressError
def make_pdf(doc,dest,root):
    html=full(doc,dest,root,printing=True)
    def fetch(url,**kwargs):
        if not url.startswith('data:'):raise ValueError('Network and filesystem fetch prohibited')
        from weasyprint import default_url_fetcher
        return default_url_fetcher(url,**kwargs)
    rendered=HTML(string=html,url_fetcher=fetch).render()
    rendered.write_pdf(dest/'book.pdf')
    reader=PdfReader(dest/'book.pdf')
    if not reader.pages:raise PressError('PDF_EMPTY',exit_code=4)
    for p in reader.pages:
        w,h=float(p.mediabox.width)/72*25.4,float(p.mediabox.height)/72*25.4
        if abs(w-148)>.5 or abs(h-210)>.5:raise PressError('PDF_SIZE',exit_code=4)
    return len(reader.pages)
