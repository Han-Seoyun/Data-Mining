"""Read-only Week 14 checks. No provider, report or credentials."""
import unittest
import compose
import week14
import evidence_gate


class CourseReplayTests(unittest.TestCase):
    def test_all_displays_resolve(self):
        charts,tables=compose.charts(),compose.tables()
        rows=week14.inventory(charts,tables)[1:]
        self.assertEqual({r[1] for r in rows if r[0]=='FIG'},set(charts))
        self.assertEqual({r[1] for r in rows if r[0]=='TABLE'},set(tables))
        for row in rows:
            self.assertIn("experiment/",row[4])
            self.assertEqual(len(row[4].split("; ")),len(row[5].split("; ")))

    def test_edge_scope(self):
        edges=compose.records("experiment/tables/week14_edges.csv")
        self.assertEqual(len(edges),10)
        self.assertEqual(sum(e["evidence_class"]=="analyst-inferred" for e in edges),1)
        for e in edges:
            self.assertTrue(all(e[k] for k in ("source_identifier","target_identifier","condition","species","record_id")))
            observed=e["evidence_class"]=="database-recorded"
            self.assertEqual((e["line_style"],e["direction"]),("solid","directed") if observed else ("dashed","undirected"))
            for file in e['source_file'].split('|'):
                self.assertTrue((compose.ROOT/file).is_file(),file)

    def test_denominators_and_leaders(self):
        rows=compose.records("experiment/tables/week14_nodes.csv")
        self.assertEqual(len(rows),96)
        for scenario,denominator,leader,rank in [
            ("all",20,"Piperonyl butoxide","11/20"),
            ("without_EPA_PubChem",12,"Permethrin","4/12")]:
            pool=[r for r in rows if r["scenario"]==scenario and r["evaluable"]=="1"]
            self.assertEqual(len(pool),denominator)
            self.assertEqual([(r["a"],r["b"]) for r in pool if r["rank"].startswith("1/")],[(leader,"Prallethrin")])
            self.assertEqual([r["rank"] for r in pool if (r["a"],r["b"])==("Piperonyl butoxide","Pyrethrins")],[rank])
        self.assertTrue(all(not r['nodes'] and not r['rank'] for r in rows if r['evaluable']=='0'))

    def test_course_items_in_real_input(self):
        packet=compose.packet("complete")
        required={"db_questions","analysis_corrections","priority_network","node_sensitivity"}
        self.assertTrue(required<=set(evidence_gate.missing_anchors({"overview":[]},[[]])))
        for item in required | {"11/20","4/12","65 nodes","dashed","same 12 evaluable pairs"}:
            self.assertTrue(item in packet,item)

