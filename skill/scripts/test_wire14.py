"""Synthetic Solar responses. No model calls and no archived report required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from docx import Document

import complete_run as flow
import compose
import evidence_gate
import generation_record
import recovery
import release_review
from test_complete_run import mock_provider, inspected
from test_structure13 import full


def records(doc):
    yield ["TITLE", doc["title"]]
    yield ["SHORT", doc["short"]]
    for text in doc["overview"]:
        yield ["OVERVIEW", text]
    for section in doc["sections"]:
        yield ["H", section["heading"]]
        yield from section["blocks"]


def lines(doc):
    return "\n".join(map(json.dumps, records(doc)))


class WireTests(unittest.TestCase):
    def test_legacy_terminal_extras_only(self):
        doc = full()
        raw = json.dumps(doc)
        self.assertTrue(raw.endswith("]]}]}"))
        for suffix in ("]]]}]}", "]}]}]}", "] ] ] } ] }", "]]}]}}"):
            damaged = raw[:-5] + suffix
            with self.assertRaises(json.JSONDecodeError):
                flow.json_value(damaged)
            notes = []
            self.assertEqual(flow.json_value(damaged, recover=True, repairs=notes), doc)
            self.assertEqual(notes[0]["action"], "remove extra terminal closer")
        for bad in (raw+" prose", raw+"}}", raw[:-5]+"]]]]}]}",
                    raw.replace('"overview": [', '"overview": ]['),
                    raw.replace('"short":', '"short":"duplicate","short":')+"]"):
            with self.assertRaises(ValueError):
                flow.decode(bad, recover=True)

    def test_lines_round_trip_and_escaped_delimiters(self):
        doc = full()
        doc["sections"].append({"heading":"Decision", "blocks":[["P",'Text "quoted" with ]} [23].']]})
        wire = lines(doc)
        for body in (wire, wire.replace("\n","\r\n"), "```jsonl\n"+wire+"\n```",
                     json.dumps(list(records(doc)))):
            self.assertEqual(flow.json_value(body),doc)
            self.assertEqual(flow.decode(body),flow.decode(json.dumps(doc)))
        for body in (wire+"]",wire+"}",wire[:-1],wire.replace("\n",",\n")):
            notes=[]
            self.assertEqual(flow.json_value(body,recover=True,repairs=notes),doc)
            self.assertTrue(notes)
        for bad in (wire[:-3], wire+' extra',wire+'\n["P","cut',wire+'\n["H","empty"]',
                    wire+"\n"+wire,wire.replace('["P",','["TYPO",',1)):
            with self.assertRaises(ValueError):
                flow.decode(bad,recover=True)
        self.assertEqual(recovery.manuscript_prefix(wire+'\n["P","cut'),doc)
        self.assertTrue(recovery.recovery_score(list(recovery.read_blocks(full())))[0])

    def test_interior_diagnostic_and_addressed_repair_eligibility(self):
        broken = lines(full()).replace('["H", ', '["H" ', 1)
        error_line = next(i for i,t in enumerate(broken.splitlines(),1) if t.startswith('["H"'))
        with self.assertRaises(json.JSONDecodeError) as caught:
            flow.decode(broken, recover=True)
        self.assertEqual(caught.exception.lineno,error_line)
        err = dict(stage="structure",attempt=1,reason=str(caught.exception))
        self.assertTrue(flow.malformed_json_problem(err))
        self.assertFalse(flow.malformed_json_problem(dict(err, stage="evidence")))
        self.assertTrue(flow.malformed_json_problem(dict(err, reason="Expecting ',' delimiter: line 1 column 20210 (char 20209)")))
        self.assertFalse(flow.malformed_json_problem(dict(err, reason="Missing complete sections")))
        self.assertFalse(recovery.manuscript_prefix(broken)["sections"])
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            mock_provider(broken)(job/"complete-1","complete",compose.packet("complete"))
            retry, prior = flow.repair_for(job/"complete-2")
            self.assertIsNone(prior)
            self.assertIn(f"at line {error_line}, column",retry)
            self.assertIn("No enclosing document",retry)

    def test_new_protocol_one_call_and_paragraph_position(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            doc=full()
            (job/"charts").mkdir()
            for item in records(doc):
                if item[0]=="FIG":
                    name=item[1]+".png"
                    (job/"charts"/name).write_bytes((compose.ROOT/"experiment/figures"/name).read_bytes())
            provider=mock_provider(lines(doc))
            flow.run_complete(job,"write",2,invoke=provider,inspect_fn=inspected)
            self.assertEqual(provider.call_count,1)
            self.assertIn("OUTPUT FORMAT — JSON Lines",provider.call_args.args[-1])
            out=Document(job/"report.docx")
            generation_record.validate_document(out)
            note=next(p for p in out.paragraphs if p.style.name==generation_record.STYLE)
            self.assertNotIn("\n",note.text)
            self.assertTrue(all(r.font.size.pt==11 for r in note.runs))
            self.assertFalse(note.paragraph_format.keep_with_next)
            note._p.addnext(out.add_paragraph("Misplaced text")._p)
            with self.assertRaises(ValueError):
                generation_record.validate_document(out)

    def test_two_sample_labels_and_caption_cluster(self):
        for good in ("20 have mappings on both sides and 28 lack mapping on at least one side [26].",
                     "Full sample N=1,640 with Taylor and BRR intervals, both-detected N=1,448 with Taylor only [33]."):
            self.assertFalse(release_review.contradictions(good))
        for wrong in ("All 28 pairs lacked mappings on both sides [26].",
                      "The 1,640 participants had both biomarkers detected [33]."):
            self.assertTrue(release_review.contradictions(wrong))
        caption = "Bed-net adverse events and a South India ingestion cohort [2] [11] [16] [17] [20]."
        self.assertFalse(evidence_gate.issues(caption))
        self.assertTrue(evidence_gate.issues(caption.replace(" [20]","")))
        self.assertTrue(evidence_gate.issues("CYP3A4 maps to R-HSA-211945 [29]."))
