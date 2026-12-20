from pathlib import Path
import win32com.client as win, tempfile, json, hashlib, re
import pythoncom
import pywintypes
import pymupdf
from PIL import Image
from docx import Document
import sys
from docx.oxml.ns import qn
from manuscript import display_key, display_source_path
import generation_record
from closing_sections import decision_index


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


def word_paragraph_range(document, exact_text, minimum_start=0):
 """Return the first exact Word paragraph at or after ``minimum_start``.

 Word ``Find`` can leave a duplicated whole-document range unchanged even
 when it reports a match. That made a closing-section span start on page 1.
 Paragraph ranges give us an unambiguous, style-independent boundary.
 """
 wanted=(exact_text or '').strip(' \t\r\n\x07')
 if not wanted:
  return None
 for number in range(1,document.Paragraphs.Count+1):
  current=document.Paragraphs.Item(number).Range
  if current.Start<minimum_start:
   continue
  if current.Text.strip(' \t\r\n\x07')==wanted:
   return current.Duplicate
 return None


def closing_page_span(document, heading_titles, decision, metadata_text, page_at):
 """Measure the decision section up to the next heading or metadata block."""
 if decision is None or decision>=len(heading_titles):
  return []
 start=word_paragraph_range(document,heading_titles[decision])
 if start is None:
  return []
 boundary_text=(heading_titles[decision+1] if decision+1<len(heading_titles)
                else metadata_text or 'References')
 boundary=word_paragraph_range(document,boundary_text,start.End)
 if boundary is None and boundary_text!='References':
  boundary=word_paragraph_range(document,'References',start.End)
 if boundary is None:
  return []
 return [page_at(start.Start),page_at(max(start.Start,boundary.Start-2))]

if len(sys.argv)!=2:
 raise SystemExit('Usage: inspect_pages.py <DOCX>')
doc=Path(sys.argv[1]).resolve()
if not doc.is_file() or doc.suffix.lower()!='.docx':
 raise FileNotFoundError('DOCX for page inspection was not found: '+str(doc))
output_dir=doc.parent
status_path=output_dir/'page-inspection.json'
source=Document(doc)
metadata=[p for p in source.paragraphs if p.style.name==generation_record.STYLE]
if metadata:
 generation_record.validate_document(source)
 for p in metadata:
  assert_explicit_size(p,11,'Generation record must be explicitly formatted at 11 pt')
if re.search(r'[\uac00-\ud7a3]', '\n'.join(paragraph_text(p) for p in source.paragraphs if p.style.name!=generation_record.STYLE)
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
 text=paragraph_text(paragraph).strip()
 key=display_key(text)
 path=display_source_path(key) if key else None
 if not key or not path or not text.endswith(f'(Source: {path})'):
  raise ValueError('Every figure and table caption must end with its registered experiment/ source file')
 if not (Path(__file__).resolve().parents[2]/path).is_file():
  raise ValueError('Caption experiment/ source file is missing: '+path)
 source_runs=[]
 main_runs=[]
 for run in paragraph._p.xpath('.//w:r[.//w:t[string-length(.) > 0]]'):
  value=''.join(run.itertext(qn('w:t')))
  (source_runs if 'Source: experiment/' in value else main_runs).append(run)
 for run,points,message in [
     *[(run,10,'Figure and table caption text must be explicitly formatted at 10 pt') for run in main_runs],
     *[(run,8,'Caption source locators must be explicitly formatted at 8 pt') for run in source_runs]]:
  properties=run.find(qn('w:rPr'))
  expected=str(points*2)
  size=None if properties is None else properties.find(qn('w:sz'))
  complex_size=None if properties is None else properties.find(qn('w:szCs'))
  if (size is None or size.get(qn('w:val'))!=expected or complex_size is None
          or complex_size.get(qn('w:val'))!=expected):
   raise ValueError(message)
 if not main_runs or len(source_runs)!=1:
  raise ValueError('Caption text and one compact experiment/ source locator are required')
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
  except (pywintypes.com_error,OSError) as active_error:
   status_path.write_text(json.dumps(dict(
    sha256=digest,structural_checks='passed',word_layout='unavailable',
    reason='Word automation logon session unavailable',
    dispatch_hresult=hex(exc.args[0] & 0xffffffff),
    active_hresult=getattr(active_error,'hresult',None),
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
  # A private copy also protects an open file when COM reuses an application.
  # Late-bound Word can ignore keyword arguments. Pass ReadOnly, AddToRecentFiles
  # and Visible by position and leave all unrelated options missing.
  target=Path(td)/'inspection.docx'
  target.write_bytes(doc.read_bytes())
  if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:
   raise ValueError('DOCX changed before Word inspection')
  w=app.Documents.Open(str(target),False,True,False,*([pythoncom.Missing]*7),False)
  if not w.ReadOnly:
   raise RuntimeError('Word did not open the private inspection copy read-only')
  w.Repaginate()
  line_counts=[]
  if not (output_dir.parent/'layout-choice.json').is_file():
   try:
    from page_fit import measure_blocks
    line_counts=measure_blocks(source,w)
   except (AttributeError,ValueError,TypeError,IndexError,pywintypes.com_error):
    pass  # An optional measurement never blocks delivery.
  # Word resolves actual layout. Compare the object end and both caption ends.
  visual_flow=[]
  def page_at(pos):
   return int(w.Range(pos,pos).Information(3))
  # Stop at the next heading so a separate reflection never inflates the decision span.
  decision_pages=[]
  paragraphs=source.paragraphs
  refs=next((i for i,p in enumerate(paragraphs) if p.text.strip().lower()=="references"),None)
  if refs is not None:
   headings=[p for p in paragraphs[:refs] if p.style.name.startswith("Heading")]
   decision=decision_index([p.text for p in headings])
   try:
    decision_pages=closing_page_span(
     w,[p.text for p in headings],decision,
     metadata[0].text if metadata else 'References',page_at)
   except pywintypes.com_error:
    decision_pages=[]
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
    # Keep the interpretation after the caption on the same page when Word can
    # resolve one. This is review advice, never a delivery blocker.
    after=w.Range(cap.End,cap.End).Paragraphs.First.Range
    key=display_key(cap.Text)
    display_page=page_at(cap.Start)
    interpretation_page=page_at(after.Start)
    interpretation_end=page_at(max(after.Start,after.End-2))
    has_prose=(bool(after.Text.strip(' \r\n\t\x01\x07')) and
               not after.Information(12) and after.Paragraphs.First.OutlineLevel==10 and
               not re.match(r"^(?:Figure|Table) \d+\.|^References$",after.Text.strip()))
    visual_flow.append(dict(
     display=f"{label} {number}",key=key or "",page=display_page,position=int(obj.Start),
     start_page=page_at(obj.Start),interpretation_page=interpretation_page,
     interpretation_end_page=interpretation_end,has_following_text=has_prose,
     interpretation_starts_here=has_prose and display_page==interpretation_page,
     interpretation_same_page=has_prose and display_page==interpretation_page==interpretation_end))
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
       pages=list(range(1,len(f)+1)),overflow=True,body_lines=line_counts)),encoding='utf8')
   raise ValueError(f'Report exceeds the 20-page maximum: {len(f)} pages')
  im=Image.new('RGB',(4*244,346*((len(f)+3)//4)),'#d2d7db')
  review=[]
  page_metrics=[]
  layout_advice=[]
  for i,page in enumerate(f):
   pix=page.get_pixmap(matrix=pymupdf.Matrix(.4,.4))
   im.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(i%4*244,i//4*346))
   page.get_pixmap(dpi=150).save(str(Path(td)/'p.png'))
   pic=Image.open(Path(td)/'p.png')
   pic.thumbnail((760,1100))
   pic.save(output_dir/('page'+str(i+1)+'.png'))
   # A single PDF text block may also include the header or page number.
   # Keep body lines independently and use the actual page margins.
   usable_bottom=page.rect.height-source.sections[0].bottom_margin.pt
   usable_top=source.sections[0].top_margin.pt
   blocks=[line['bbox'] for part in page.get_text('dict',flags=pymupdf.TEXTFLAGS_TEXT)['blocks']
           for line in part.get('lines',[])
           if usable_top-3 <= (line['bbox'][1]+line['bbox'][3])/2 <= usable_bottom+3]
   blocks.extend(j['bbox'] for j in page.get_image_info() if j['bbox'][1] >= usable_top-3)
   texts=page.get_text().splitlines()
   content_bottom=max([b[3] for b in blocks] or [usable_top])
   whitespace_mm=max(0,(usable_bottom-content_bottom)*25.4/72)
   usable_height=max(1,usable_bottom-usable_top)
   density=max(0,min(1,(content_bottom-usable_top)/usable_height))
   review.append([i+1,len(page.get_image_info()),len(page.get_text()),texts[1:3],round(content_bottom)])
   page_metrics.append(dict(page=i+1,content_bottom=round(content_bottom,1),
                            bottom_whitespace_mm=round(whitespace_mm,1),
                            vertical_density=round(density,3),
                            images=len(page.get_image_info())))
  # Add interior-gap advice only after all following-page metrics are known.
  # The extra context lets a layout pass distinguish an isolated short page
  # from a split figure/table flow without changing the advisory threshold.
  for index,metric in enumerate(page_metrics[:-1]):
   if metric['bottom_whitespace_mm']>15:
    following=page_metrics[index+1]
    layout_advice.append(dict(
     page=index+1,kind='bottom_whitespace',
     millimetres=metric['bottom_whitespace_mm'],next_page=index+2,
     next_page_images=following['images'],
     next_page_density=following['vertical_density']))
  # An in-text citation at a line break is not a bibliography heading.
  reference_start=next((i+1 for i,page in enumerate(f)
                        if re.search(r'^References\s*$',page.get_text(),re.I|re.M)),None)
  if (reference_start is not None and reference_start<len(f)
          and page_metrics[-1]['bottom_whitespace_mm']>75):
   layout_advice.append(dict(page=len(f),kind='sparse_reference_tail',
                             millimetres=page_metrics[-1]['bottom_whitespace_mm'],
                             reference_start_page=reference_start))
  visual_flow.sort(key=lambda item:item['position'])
  displays={item['key']:item for item in visual_flow if item['key']}
  pair_flow=[]
  for fig,table in (('priority_coverage','db_questions'),('priority_ranks','candidate_decisions'),
                    ('priority_assays','assay_comparison'),
                    ('priority_sensitivity','analysis_corrections'),('priority_survey','clinical_context')):
   if fig not in displays or table not in displays:
    continue
   left,right=displays[fig],displays[table]
   if list(displays).index(table) != list(displays).index(fig) + 1:
    continue  # Historical drafts sometimes put the database index first.
   displays_same_page=left['page']==right['start_page']==right['page']
   connected=(displays_same_page and left['interpretation_same_page'] and
              right['interpretation_starts_here'])
   full_flow=connected and right['interpretation_same_page']
   pair_flow.append(dict(figure=fig,table=table,pages=[left['page'],right['page']],
                         same_page=displays_same_page,
                         figure_interpretation_same_page=left['interpretation_same_page'],
                         table_interpretation_same_page=right['interpretation_same_page'],
                         comparison_and_takeaway_start_together=connected,
                         full_flow_same_page=full_flow))
   if not full_flow:
    layout_advice.append(dict(
     page=left['page'],kind='linked_displays_split',figure=fig,table=table,
     pages=[left['page'],right['page']],page_gap=right['start_page']-left['page'],
     figure_interpretation_end_page=left['interpretation_end_page'],
     table_interpretation_end_page=right['interpretation_end_page']))
  if decision_pages and decision_pages[0]!=decision_pages[1]:
   layout_advice.append(dict(page=decision_pages[0],kind='closing_decision_split',end_page=decision_pages[1]))
  for item in visual_flow:
   if item['start_page']!=item['page']:
    layout_advice.append(dict(page=item['start_page'],kind='table_continues',display=item['display']))
   if not item['interpretation_same_page']:
    kind=('no_following_prose' if not item['has_following_text'] else
          'interpretation_continues' if item['interpretation_starts_here'] else
          'interpretation_on_next_page')
    layout_advice.append(dict(page=item['page'],kind=kind,display=item['display']))
  print(review)
  im.save(output_dir/'pages.png')
  from layout_choice import gap_summary
  (output_dir/'pagination.json').write_text(json.dumps(dict(sha256=digest,
      word_version=word_version,word_build=word_build,pages=review,body_lines=line_counts,
      interior_gaps=gap_summary(page_metrics),
      page_metrics=page_metrics,visual_flow=visual_flow,linked_displays=pair_flow,
      decision_pages=decision_pages,layout_advice=layout_advice),indent=2),encoding='utf8')
  status_path.write_text(json.dumps(dict(
   sha256=digest,structural_checks='passed',word_layout='passed',
   word_version=word_version,word_build=word_build,page_count=len(review),
   layout_advice=layout_advice
  ),indent=2),encoding='utf8')
