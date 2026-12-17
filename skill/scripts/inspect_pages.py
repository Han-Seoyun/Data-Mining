from pathlib import Path
import win32com.client as win, tempfile, json, hashlib, re
import pythoncom
import pywintypes
import pymupdf
from PIL import Image
from docx import Document
import sys
from docx.oxml.ns import qn


def paragraph_text(paragraph):
 return ''.join(node.text or '' for node in paragraph._p.xpath('.//w:t'))


def assert_explicit_size(paragraph, points, message):
 expected=str(int(points*2))
 for run in paragraph._p.xpath('.//w:r[.//w:t[string-length(.) > 0]]'):
  properties=run.find(qn('w:rPr'))
  size=None if properties is None else properties.find(qn('w:sz'))
  complex_size=None if properties is None else properties.find(qn('w:szCs'))
  if size is None or size.get(qn('w:val')) != expected:
   raise ValueError(message)
  if complex_size is None or complex_size.get(qn('w:val')) != expected:
   raise ValueError(message)

if len(sys.argv)!=2:
 raise SystemExit('Usage: inspect_pages.py <DOCX>')
doc=Path(sys.argv[1]).resolve()
if not doc.is_file() or doc.suffix.lower()!='.docx':
 raise FileNotFoundError('DOCX for page inspection was not found: '+str(doc))
output_dir=doc.parent
status_path=output_dir/'page-inspection.json'
source=Document(doc)
if re.search(r'[\uac00-\ud7a3]', '\n'.join(paragraph_text(p) for p in source.paragraphs)
             + '\n'.join(cell.text for table in source.tables for row in table.rows for cell in row.cells)):
 raise ValueError('Untranslated Korean text is not allowed in the English report')
if round(source.styles['Normal'].font.size.pt,3)!=11:
 raise ValueError('Normal body style must be 11 pt')
for paragraph in source.paragraphs:
 if paragraph.style.name=='Normal':
  assert_explicit_size(paragraph,11,'Body text, including hyperlinks, must be explicitly formatted at 11 pt')
reference_started=False
for paragraph in source.paragraphs:
 text=paragraph_text(paragraph).strip()
 if re.match(r'^references(?:\s*$|\s*[:\[])',text,re.I):
  if text.lower()!='references':
   raise ValueError('References heading must not contain bibliography entries')
  reference_started=True
 if reference_started and text:
  if paragraph.style.name!='Normal':
   raise ValueError('References heading and entries must use the 11 pt body style')
  assert_explicit_size(paragraph,11,'References heading and entries, including hyperlinks, must be explicitly formatted at 11 pt')
if not reference_started:
 raise ValueError('References heading is missing')
for table in source.tables:
 for row in table.rows[1:]:
  for cell in row.cells:
   for paragraph in cell.paragraphs:
    for run in paragraph.runs:
     if run.text and (run.font.size is None or round(run.font.size.pt,3)!=11):
      raise ValueError('Table body text must be explicitly formatted at 11 pt')

# Captions are part of the evidence trail.  Their position and Word pagination
# controls are deterministic and can be checked without guessing page density.
body=list(source._element.body)
for index,element in enumerate(body):
 if element.tag==qn('w:tbl'):
  following=body[index+1] if index+1<len(body) else None
  if following is None or following.tag!=qn('w:p'):
   raise ValueError('Each table must be followed by its caption')
  text=''.join(following.itertext(qn('w:t'))).strip()
  if not re.match(r'^Table \d+\.\s+\S',text):
   raise ValueError('Each table caption must be below the table')
 for drawing in element.xpath('.//w:drawing'):
  following=body[index+1] if index+1<len(body) else None
  if following is None or following.tag!=qn('w:p'):
   raise ValueError('Each figure must be followed by its caption')
  text=''.join(following.itertext(qn('w:t'))).strip()
  if not re.match(r'^Figure \d+\.\s+\S',text):
   raise ValueError('Each figure caption must be below the figure')
for paragraph in source.paragraphs:
 if paragraph.style.name!='Caption':
  continue
 assert_explicit_size(paragraph,10,'Figure and table captions must be explicitly formatted at 10 pt')
 if paragraph.alignment is None or int(paragraph.alignment)!=1:
  raise ValueError('Figure and table captions must be centered')
 if paragraph._p.pPr is None or paragraph._p.pPr.find(qn('w:keepNext')) is None:
  raise ValueError('A caption must stay with the following interpretation paragraph')

digest=hashlib.sha256(doc.read_bytes()).hexdigest()
status_path.write_text(json.dumps(dict(
 sha256=digest,structural_checks='passed',word_layout='pending',
 retry=['python','-B','-X','utf8','skill/scripts/inspect_pages.py',str(doc)]
),indent=2),encoding='utf8')

def connect_word():
 try:
  return win.DispatchEx('Word.Application'),True
 except pywintypes.com_error as exc:
  # ERROR_NO_SUCH_LOGON_SESSION occurs in a detached CLI even when the same
  # interactive Windows session already has a healthy Word instance.
  if not exc.args or exc.args[0]!=-2147023584:
   raise
  try:
   return win.Dispatch(pythoncom.GetActiveObject('Word.Application')),False
  except (pywintypes.com_error,OSError):
   status_path.write_text(json.dumps(dict(
    sha256=digest,structural_checks='passed',word_layout='unavailable',
    reason='Word automation logon session unavailable',
    retry=['python','-B','-X','utf8','skill/scripts/pipeline.py','replay',str(output_dir.parent)]
   ),indent=2),encoding='utf8')
   raise RuntimeError(
    'Word automation logon session unavailable. Preserve this DOCX and rerun '
    'the saved work directory from an interactive Windows session.') from None

app,owns_word=connect_word()
if owns_word:
 app.Visible=False
 app.DisplayAlerts=0
word_version=str(app.Version)
word_build=str(app.Build)
with tempfile.TemporaryDirectory() as td:
 pdf=Path(td)/'check.pdf'
 w=None
 try:
  # Reuse the application only. Work on a byte-identical temporary copy in
  # that case so we cannot close a document already open in a user's window.
  target=doc
  if not owns_word:
   target=Path(td)/'inspection.docx'
   target.write_bytes(doc.read_bytes())
   if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:
    raise ValueError('DOCX changed before Word inspection')
  w=app.Documents.Open(str(target),ReadOnly=True,AddToRecentFiles=False,Visible=False)
  w.Repaginate()
  # Word resolves actual layout. Compare the object end and both caption ends.
  def page_at(pos):
   return int(w.Range(pos,pos).Information(3))
  for label,objects in (("Table",w.Tables),("Figure",w.InlineShapes)):
   for number in range(1,objects.Count+1):
    obj=objects.Item(number).Range
    boundary=obj.End if label=="Table" else obj.Paragraphs.First.Range.End
    cap=w.Range(boundary,boundary).Paragraphs.First.Range
    if not cap.Text.strip().startswith(f"{label} {number}."):
     raise ValueError(f"Missing adjacent caption for {label} {number}")
    endpoint=obj.End-2 if label=="Table" else obj.Start
    if len({page_at(endpoint),page_at(cap.Start),page_at(max(cap.Start,cap.End-2))})!=1:
     raise ValueError(f"Caption split from {label} {number}")
  w.ExportAsFixedFormat(str(pdf),17)
 finally:
  try:
   if w is not None:
    w.Close(False)
  finally:
   if owns_word:
    app.Quit(0)
 if hashlib.sha256(doc.read_bytes()).hexdigest()!=digest:
  raise ValueError('DOCX changed during Word inspection')
 with pymupdf.open(pdf) as f:
  if len(f)>20:
   (output_dir/'pagination.json').write_text(json.dumps(dict(sha256=digest,
       pages=list(range(1,len(f)+1)),overflow=True)),encoding='utf8')
   raise ValueError(f'Report exceeds the 20-page maximum: {len(f)} pages')
  im=Image.new('RGB',(4*244,346*((len(f)+3)//4)),'#d2d7db')
  review=[]
  for i,page in enumerate(f):
   pix=page.get_pixmap(matrix=pymupdf.Matrix(.4,.4))
   im.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(i%4*244,i//4*346))
   page.get_pixmap(dpi=150).save(str(Path(td)/'p.png'))
   pic=Image.open(Path(td)/'p.png')
   pic.thumbnail((760,1100))
   pic.save(output_dir/('page'+str(i+1)+'.png'))
   blocks=[b for b in page.get_text('blocks') if b[1]>45 and b[3]<800]+[j['bbox'] for j in page.get_image_info()]
   texts=page.get_text().splitlines()
   review.append([i+1,len(page.get_image_info()),len(page.get_text()),texts[1:3],round(max([b[3] for b in blocks] or [0]))])
  print(review)
  im.save(output_dir/'pages.png')
  (output_dir/'pagination.json').write_text(json.dumps(dict(sha256=digest,
      word_version=word_version,word_build=word_build,pages=review),indent=2),encoding='utf8')
  status_path.write_text(json.dumps(dict(
   sha256=digest,structural_checks='passed',word_layout='passed',
   word_version=word_version,word_build=word_build,page_count=len(review)
  ),indent=2),encoding='utf8')
