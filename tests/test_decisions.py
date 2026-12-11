"""Validate concrete source-backed decisions and case-specific degradation."""
from service.domain import decisions
from tests.test_cycle import EvidenceCase


class SharedDecisionTests(EvidenceCase):
    def test_validation_rejects_bad_fixture_document(self):
        with self.assertRaises(ValueError):
            decisions.validate(self.sample["initial"]["rows"][-1]["record"])

    def test_foreign_question_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            decisions.query(self.sample["request"]["query"] | {"secret": "not-a-question"})

    def test_issued_quotes_are_exact_indexed_text(self):
        self.seed()
        result = self.find()
        originals = {entry["document"]: entry["record"] for entry in self.sample["initial"]["rows"]}
        self.assertEqual(result["decision"], self.sample["first"])
        self.assertTrue(result["citations"])
        for citation in result["citations"]:
            with self.subTest(document=citation["document"]):
                self.assertEqual(citation["quotation"], originals[citation["document"]]["quotation"])
                self.assertEqual(len(citation["reference"]), 64)
                self.assertEqual(citation["edition"], "morning-edition")

    def test_business_constraints_cannot_be_replaced_with_keywords(self):
        self.seed()
        value = self.find(words="unrelated lexical wording")
        self.assertEqual(value["decision"], self.sample["first"])
        self.action("stage", self.sample["revised"])
        self.publish(self.sample["revised"])
        current = self.find(words="unrelated lexical wording")
        self.assertEqual(current["decision"], self.sample["second"])

    def test_first_query_and_follow_up_differ_after_refinement(self):
        self.seed()
        request = self.sample["request"]
        result = self.call("compare-evidence-questions", request | {"against": request["query"] | self.sample["changes"]})
        self.assertNotEqual(result["first"], result["second"])


class TrackGridTests(EvidenceCase):
    def test_newer_campaign_does_not_fall_back_to_old_complete_plan(self):
        self.seed()
        self.amend("partial-new-campaign", {"campaign": 7}, source_index=1)
        current = self.find()["decision"]
        self.assertEqual(current, {"state": "campaign_reference_missing", "issuable": False, "campaign": 7})

    def test_instrument_without_campaign_approval_cannot_supply_samples(self):
        self.seed()
        document = self.sample["initial"]["rows"][2]
        data = document["record"]["details"] | {"instrument": "unlisted-device"}
        self.patch("foreign-device", [document | {"record": document["record"] | {"details": data}}])
        metrics = self.find()["decision"]["diagnostic"]
        self.assertEqual(metrics["observed"]["unlisted_instrument_documents"], [document["document"]])
        self.assertEqual(metrics["failed"], ["usable_coverage", "campaign_instruments"])

    def test_energy_average_differs_from_arithmetic_db_average(self):
        self.seed()
        row = self.sample["initial"]["rows"][2]
        detail = row["record"]["details"] | {"db_a10": 700}
        self.patch("second-interval-level", [row | {"record": row["record"] | {"details": detail}}])
        metrics = self.find()["decision"]["diagnostic"]
        self.assertGreater(metrics["observed"]["leq_db_a10"], 670)
        self.assertEqual(metrics["observed"]["covered_seconds"], 120)
        self.assertEqual(metrics["failed"], ["energy_ceiling"])

    def test_different_measurement_classification_is_not_substituted(self):
        self.seed()
        value = self.find(classification="meet")
        self.assertEqual(value["decision"]["state"], "evidence_unavailable")
        self.assertEqual(value["citations"], [])
