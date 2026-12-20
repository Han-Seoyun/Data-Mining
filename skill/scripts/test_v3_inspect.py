"""Focused regressions for Word page-flow measurements; no provider calls."""
import ast
from pathlib import Path
import unittest


def load_helpers():
    path=Path(__file__).with_name('inspect_pages.py')
    tree=ast.parse(path.read_text(encoding='utf8'))
    names={'word_paragraph_range','closing_page_span'}
    body=[node for node in tree.body
          if isinstance(node,ast.FunctionDef) and node.name in names]
    namespace={}
    exec(compile(ast.Module(body=body,type_ignores=[]),str(path),'exec'),namespace)
    return namespace


HELPERS=load_helpers()


class FakeRange:
    def __init__(self,text,start,end):
        self.Text=text
        self.Start=start
        self.End=end

    @property
    def Duplicate(self):
        return FakeRange(self.Text,self.Start,self.End)


class FakeParagraph:
    def __init__(self,text,start,end):
        self.Range=FakeRange(text+'\r',start,end)


class FakeParagraphs:
    def __init__(self,paragraphs):
        self._items=paragraphs
        self.Count=len(paragraphs)

    def Item(self,number):
        return self._items[number-1]


class FakeDocument:
    def __init__(self,*paragraphs):
        self.Paragraphs=FakeParagraphs([FakeParagraph(*item) for item in paragraphs])


class V3InspectionTest(unittest.TestCase):
    def test_decision_span_uses_exact_heading_paragraphs(self):
        document=FakeDocument(
            ('The conclusion is previewed here.',0,40),
            ('Conclusion',1400,1411),
            ('Decision paragraph one.',1411,1480),
            ('Decision paragraph two.',1480,1510),
            ('Experimental Challenges and Improvements',1510,1560),
            ('References',1700,1710))
        span=HELPERS['closing_page_span'](
            document,['Conclusion','Experimental Challenges and Improvements'],0,
            'Generation record',lambda position: position//100)
        self.assertEqual(span,[14,15])

    def test_exact_boundary_falls_back_to_references(self):
        document=FakeDocument(
            ('Conclusion',400,411),('Decision.',411,490),('References',500,510))
        span=HELPERS['closing_page_span'](
            document,['Conclusion'],0,'Missing generation record',lambda position: position//100)
        self.assertEqual(span,[4,4])


if __name__=='__main__':
    unittest.main()
