import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from grounding import ROOT, build_facts


class GroundingTest(unittest.TestCase):
    def test_builds_compact_serializable_fact_sheet(self):
        facts = build_facts()
        self.assertLessEqual(len(json.dumps(facts, ensure_ascii=False)), 3000)
        self.assertIn("q>0.05", facts["selection_[23]"])
        self.assertIn("9 at baseline and 3", facts["mental_sensitivity_[27]"])
        self.assertIn("7/7 tested", facts["GEO_[32]"])
        self.assertIn("not binary", facts["NHANES_[33]"])
        self.assertIn("[20]", facts["hospital_[20]"])
        self.assertIn("65/50/65/0", facts["lead_sensitivity_[26]"])
        self.assertIn("experimental>=0.700=18", facts["STRING_[30]"])
        self.assertIn("selected=46", facts["pathways_[31]"])
        self.assertIn("does not establish direction", facts["ChEMBL_[28]"])

    def test_changed_critical_input_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            needed = [
                "experiment/tables/audit5_ranking.csv",
                "experiment/tables/audit5_influence.csv",
                "experiment/tables/audit_mental_unique_links.csv",
                "experiment/tables/h5_geo_set_summary.csv",
                "experiment/tables/h5_geo_set_results.csv",
                "experiment/tables/h5_nhanes_validation.csv",
                "experiment/tables/joint_markers.csv",
                "experiment/tables/audit5_clinical.csv",
                "data/pair_human_review.csv",
            ]
            for relative in needed:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            path = root / "experiment/tables/audit5_ranking.csv"
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
                fields = rows[0].keys()
            for row in rows:
                if row["a"] == "Piperonyl butoxide" and row["b"] == "Pyrethrins":
                    row["q"] = "0.01"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "focal ranking q"):
                build_facts(root)


if __name__ == "__main__":
    unittest.main()
