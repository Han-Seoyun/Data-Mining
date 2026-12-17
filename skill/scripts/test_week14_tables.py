"""Week-14 table facts are derived from the frozen extracts. No model calls."""
import unittest

from pathlib import Path

from week14_tables import ROOT, tables, trace_map


class Week14TablesTest(unittest.TestCase):
    def test_database_questions_and_counts(self):
        result = tables()
        self.assertEqual(set(result), {"db_questions", "analysis_corrections"})
        rows = result["db_questions"]
        self.assertEqual(rows[0], ["Database / source", "Question answered", "Saved extract", "Trace"])
        text = " ".join(cell for row in rows for cell in row)
        for expected in ("111 products; 36 ingredients", "2,582 chemical-gene",
                         "48 mappings; 30 source keys", "4 functional edges",
                         "34/206; 73/607", "10 contrasts", "N=1640", "474 unique IDs"):
            self.assertIn(expected, text)
        for row in rows:
            self.assertEqual(len(row), 4)
            self.assertTrue(all(isinstance(cell, str) and cell for cell in row))

    def test_corrections_preserve_denominators(self):
        rows = tables()["analysis_corrections"]
        self.assertEqual(len(rows), 9)
        text = " ".join(cell for row in rows for cell in row)
        for expected in ("44 human proteins, 120 functional edges", "57 to 48 AIDs", "20 of 48 eligible", "30 keys; 6 rows excluded; 7 genes remain", "9 to 3 without NR3C1",
                         "7/7 tested; 0 contrast-wide hits", "15 strata, 30 PSUs",
                         "6 visits; N=35 at each visit"):
            self.assertIn(expected, text)
        self.assertNotIn("0/210", " ".join(row[2] for row in rows[1:]))

    def test_cells_fit_a_compact_report_table(self):
        for rows in tables().values():
            for row in rows:
                self.assertLessEqual(max(map(len, row)), 72)

    def test_compact_trace_codes_resolve_to_saved_files(self):
        traces = trace_map()
        used = {row[-1] for rows in tables().values() for row in rows[1:]}
        self.assertEqual(used, set(traces))
        for code, paths in traces.items():
            self.assertRegex(code, r"^[DE]\d+$")
            for relative in paths.split("; "):
                self.assertTrue((ROOT / Path(relative)).is_file(), relative)


if __name__ == "__main__":
    unittest.main()
