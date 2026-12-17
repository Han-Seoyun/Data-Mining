"""In-memory checks of the exact author payload, independent of the caller's cwd."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import compose
import grounding
import solar


class AuthorPath(unittest.TestCase):
    def test_skill_to_request(self):
        page = compose.read(compose.here.parent / "SKILL.md")
        for mode in ("complete", "plan", "section-1"):
            prompt = compose.packet(mode, {"sections": [{"heading":"Results","focus":"Survey"}]})
            self.assertIn(compose.author_instructions(), page)
            self.assertEqual(prompt.count(compose.author_instructions()), 1)
            self.assertNotIn("07-draft", prompt)
            self.assertNotIn("Pro draft", prompt)
            self.assertNotIn("Mini draft", prompt)
            self.assertNotIn("1.50 per doubling", prompt)
            self.assertNotIn("molecular_[25,26]", prompt)
            self.assertNotIn(str(compose.ROOT), prompt)
            for k, refs in compose.REQUIRED_CAPTIONS.items():
                self.assertIn(k+" "+" ".join(f"[{i}]" for i in refs), prompt)
            for path in ("priority_human_geo","priority_matched_assays","h5_nhanes_validation",
                         "h5_nhanes_modifiers","db_questions","analysis_corrections"):
                self.assertIn("experiment/tables/"+path+".csv",prompt)
        self.assertEqual(len(compose.REQUIRED_CAPTIONS),5)

    def test_exact_prompt_transport_and_unicode(self):
        prompt=compose.packet("complete")
        answer=' {\r\n"title":"β, 3-PBA"\r\n}'
        post=Mock()
        post.return_value.status_code=200
        post.return_value.json.return_value=dict(id="abc",model=solar.MODEL,choices=[
            dict(finish_reason="stop",message=dict(content=answer))])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,UPSTAGE_API_KEY="fixture"):
            folder=Path(tmp)/"한글 테스트"
            solar.request(folder,prompt,post=post)
            payload=post.call_args.kwargs["json"]
            self.assertEqual(payload["messages"][0]["content"],prompt)
            self.assertEqual(compose.verified_raw(folder,"complete"),answer)
            (folder/"answer.txt").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed input or output"):
                compose.verified_raw(folder,"complete")

    def test_portable_and_deterministic(self):
        expected=hashlib.sha256(compose.packet("complete").encode()).hexdigest()
        program=("import sys,hashlib; sys.path.insert(0,sys.argv[1]); import compose; "
                 "print(hashlib.sha256(compose.packet('complete').encode()).hexdigest())")
        with tempfile.TemporaryDirectory() as tmp:
            actual=subprocess.check_output([sys.executable,"-B","-X","utf8","-c",program,str(compose.here)],
                    cwd=tmp,env=dict(os.environ,PYTHONHASHSEED="57"),text=True)
        self.assertEqual(actual.strip(),expected)

    def test_key_fact_tampering(self):
        for table,column,match,change in [
            ("priority_matched_assays","symbol",{"a":"Piperonyl butoxide","b":"Prallethrin","aid":"2283374"},"CYP3A4"),
            ("priority_human_geo","gene_symbol",{"gene_symbol":"CD69","study_id":"GSE251778"},"SLC6A3"),
            ("h5_nhanes_modifiers","taylor_fdr_bh_3_tests",{"modifier":"sex"},"0.02"),
            ("h5_nhanes_validation","ci_low_t15",{"method":"16-replicate BRR","term":"3-PBA x TCPy"},"-0.01")]:
            real=grounding._rows
            def altered(root,relative):
                rows=real(root,relative)
                if relative.endswith("/"+table+".csv"):
                    for row in rows:
                        if match.items() <= row.items(): row[column]=change
                return rows
            with self.subTest(table=table), patch.object(grounding,"_rows",altered), self.assertRaises(ValueError):
                grounding.build_facts()

    def test_patch_uses_only_correction_format(self):
        import complete_run
        from test_complete_run import sample
        from test_retry_feedback import response
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)
            response(job/"complete-1",compose.packet("complete"),sample("Missing [23]."),"first")
            prompt=complete_run.prompt_for(job/"complete-2")
            self.assertIn("PATCH ONLY",prompt)
            self.assertIn(compose.author_instructions(),prompt)
            self.assertNotIn("Write the complete English report now",prompt)
            self.assertNotIn("Return only the complete JSON object",prompt)
            self.assertIn("priority_matched_assays.csv",prompt)

    def test_ranking_picture_alone_cannot_substitute_for_counterexample(self):
        import complete_run, partial
        from test_complete_run import sample
        plan,sections=complete_run.decode(sample())
        sections[-1]=[b for b in sections[-1] if "After omitting" not in b[-1]]
        self.assertIn("fact.reduced leader",partial.targets(plan,sections))
        with self.assertRaisesRegex(ValueError,"reduced leader"):
            complete_run.validate(None,plan,sections)
        sections[-1].insert(-1,["P","When both databases were removed, the top-ranked pair was permethrin and prallethrin [26]."])
        complete_run.validate(None,plan,sections)

    def test_ambiguous_or_malformed_api_data_is_rejected(self):
        for result in ({"id":" ","model":solar.MODEL,"choices":[{"message":{"content":"ok"},"finish_reason":"stop"}]},
                       {"id":"session","model":solar.MODEL,"choices":[{"message":None}]}):
            with self.subTest(result=result), tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,UPSTAGE_API_KEY="fixture"):
                post=Mock()
                post.return_value.status_code=200
                post.return_value.json.return_value=result
                with self.assertRaises(ValueError):
                    solar.request(Path(tmp)/"attempt","test",post=post)

    def test_legacy_rows_do_not_become_citations(self):
        q=compose.packet("complete")
        self.assertNotRegex(q,r"\bL[0-9]+\b")
        self.assertNotIn("selected_case",q)
        self.assertIn('"source": "[9]", "measure": "forearm"',q)
        self.assertIn('"source": "[10]", "measure": "history"',q)
        self.assertIn("cross-sectional",q)
        self.assertIn("3/503",q)

    def test_natural_decision_phrasing(self):
        import evidence_gate as gate
        gate.validate_decision([["P","PBO and prallethrin led the full molecular screen [26]. "
          "PBO and pyrethrins remain the priority for symptom surveillance [23] [2]. "
          "Synergy in humans has yet to be established."]])

    def test_preflight_checks_both_paths_without_a_provider(self):
        import pipeline
        with patch.object(compose,"_invoke",side_effect=AssertionError("offline only")):
            sizes=pipeline.check_author_inputs()
            self.assertEqual(set(sizes),{"complete","patch"})
            with patch.object(pipeline,"packet",return_value=compose.packet("complete")):
                with self.assertRaisesRegex(ValueError,"patch"):
                    pipeline.check_author_inputs()

    def test_skill_links_and_caption_sources_match_on_case_sensitive_checkouts(self):
        import re
        page=compose.read(compose.here.parent/"SKILL.md")
        for link in re.findall(r"\]\(([^)]+)\)",page):
            if link.startswith(("http","#")):
                continue
            path=(compose.here.parent/link).resolve()
            relative=path.relative_to(compose.ROOT)
            self.assertIn(relative.parts[0],{"skill","experiment","data"})
            current=compose.ROOT
            for name in relative.parts:
                self.assertIn(name,{p.name for p in current.iterdir()},link)
                current=current/name
        for key,expected in compose.REQUIRED_CAPTIONS.items():
            line,=[s for s in page.splitlines() if s.startswith("| ") and f"[{key}](" in s]
            self.assertEqual(compose.cited_numbers(line),set(expected))
