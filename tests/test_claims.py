from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from smriti import MemoryStore, ConflictError

class ClaimTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=MemoryStore(Path(tmp.name)/"memory")
        self.jan="2025-01-01T00:00:00Z"
        self.jun="2025-06-01T00:00:00Z"

    def put(self,value,start,end=None,**options):
        return self.s.create("lab","Cedar leadership bulletin",source="archive",claim={
            "subject":"Cedar","relation":"chief executive","value":value,"valid_from":start,"valid_until":end},
            **options)

    def at(self,instant):
        return self.s.facts("lab","Cedar","chief executive",as_of=instant)

    def test_late_arrivals_and_half_open_intervals(self):
        self.put("Mira",self.jun)
        self.put("Arun",self.jan,self.jun)
        self.assertEqual(self.at(self.jan)["claims"][0]["value"],"Arun")
        self.assertEqual(self.at(self.jun)["claims"][0]["value"],"Mira")

    def test_preserves_overlapping_conflicts_with_evidence(self):
        self.put("Mira",self.jan)
        competing=self.put("Anya",self.jun)
        result=self.at(self.jun)
        self.assertEqual(result["status"],"unresolved")
        self.assertEqual({c["value"] for c in result["claims"]},{"Mira","Anya"})
        self.assertTrue(all(c["source"]=="archive" for c in result["claims"]))
        self.assertEqual(self.s.facts("other","Cedar","chief executive")["claims"],[])
        self.s.delete("lab",competing.memory_id)
        self.assertEqual(self.at(self.jun)["status"],"reported")

    def test_retries_validate_claim_and_interval(self):
        self.put("Mira",self.jan,idempotency_key="event")
        with self.assertRaises(ConflictError):
            self.put("Other",self.jan,idempotency_key="event")
        with self.assertRaises(ValueError):
            self.put("Invalid",self.jun,self.jan)

    def test_ingest_classifies_procedure_and_extracts_graph_edge(self):
        record=self.s.ingest("lab","First validate the input then save a backup.")
        self.assertEqual(record.category,"procedural")
        self.s.ingest("lab","Cedar :: Headquarters = Surat",valid_from=self.jan)
        edge=self.s.neighbors("lab","Cedar",as_of=self.jan)[0]
        self.assertEqual((edge["relation"],edge["value"]),("headquarters","Surat"))
        self.assertEqual(self.s.neighbors("other","Cedar"),[])
        with self.assertRaises(ValueError):
            self.s.ingest("lab","Unstructured prose.",valid_from=self.jan)
