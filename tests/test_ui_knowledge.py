import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from app.api import ui_files
from app.knowledge import secure_index as idx,answers

class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()
        self.workspace=self.root/"knowledge";self.workspace.mkdir()
        self.nested=self.workspace/"nested";self.nested.mkdir()
        self.a=self.workspace/"budget.md";self.a.write_text("Project budget is $100,000.",encoding="utf-8")
        self.b=self.nested/"revised.txt";self.b.write_text("Project budget is $120,000.",encoding="utf-8")
        self.permissions=self.root/"workspace_permissions.json"
        self.permissions.write_text(json.dumps({str(self.workspace):["read"]}))
        for mod,attr,value in [(idx,"config",SimpleNamespace(settings=SimpleNamespace(data_dir=self.root))), (ui_files,"PERMISSIONS_FILE",self.permissions)]:
            p=patch.object(mod,attr,value);p.start();self.addCleanup(p.stop)
    def scan(self):return idx.start(str(self.workspace),background=False)
    def test_incremental_and_changed_source(self):
        self.assertEqual(self.scan()["status"],"completed")
        self.assertEqual({f["status"] for f in self.scan()["files"]},{"unchanged"})
        old=next(h for h in idx.retrieve("budget") if h["path"]==str(self.a))
        self.a.write_text("Project budget is $150,000.",encoding="utf-8")
        with self.assertRaises(HTTPException):idx.source(old["id"])
        self.assertEqual(len(idx.retrieve("budget")),1)
        self.b.unlink()
        self.assertEqual({f["status"] for f in self.scan()["files"]},{"changed","removed"})
        self.assertIn("150,000",idx.retrieve("budget")[0]["body"])
    def test_revoke_and_hidden(self):
        (self.workspace/".secret.txt").write_text("secret password")
        self.scan();hit=next(h for h in idx.retrieve("budget") if h["path"]==str(self.b))
        self.permissions.write_text(json.dumps({str(self.workspace):["read"],str(self.nested):[]}))
        with self.assertRaises(HTTPException):idx.source(hit["id"])
        self.assertEqual(len(idx.retrieve("budget")),1)
        self.assertEqual(idx.retrieve("secret"),[])
        self.assertEqual(idx.purge(),1)
        self.permissions.write_text("{}")
        self.assertEqual(idx.retrieve("budget"),[])
        self.assertEqual(idx.stats()["documents"],[])
    def test_no_evidence_conflict_and_preference(self):
        self.scan()
        self.assertEqual(answers.answer("unicorn")["status"],"no_evidence")
        a=answers.answer("What is the project budget?")
        self.assertEqual(a["status"],"potential_conflict")
        c=a["conflicts"][0];answers.judge(c["a"],c["b"],c["b"])
        after=answers.answer("project budget")
        self.assertEqual(after["conflicts"][0]["choice"],c["b"])
        self.assertEqual(len(after["claims"]),2)
        for claim in after["claims"]:self.assertIn(claim["quote"],idx.source(claim["id"])["body"])
    def test_quality_and_recovery(self):
        self.scan();answers.add_question("budget",str(self.a))
        answers.add_question("unicorn",str(self.b))
        report=answers.evaluate()
        self.assertEqual(report["hits"],1);self.assertEqual(report["total"],2)
        self.assertGreater(report["mrr"],0);self.assertEqual(len(answers.evaluations()),1)
        with idx.db() as c:c.execute("UPDATE jobs SET status='running'")
        idx.recover();self.assertEqual(idx.stats()["last_job"]["status"],"interrupted")
        self.assertEqual(self.scan()["status"],"completed")
    def test_invalid_folder_and_parse_failure(self):
        with self.assertRaises(HTTPException):idx.start(str(self.root),background=False)
        (self.workspace/"bad.txt").write_bytes(b"\xff")
        job=self.scan()
        self.assertEqual(job["status"],"completed")
        self.assertIn("failed",[f["status"] for f in job["files"]])
    def test_model_fallback(self):
        self.scan()
        with patch.object(answers,"model_select",side_effect=RuntimeError):
            a=answers.answer("budget",True)
        self.assertEqual(a["mode"],"local");self.assertTrue(a["warning"])
    def test_cancel_and_restart(self):
        with patch.object(idx.threading.Thread,"start"):
            j=idx.start(str(self.workspace))
        idx.cancel(j["id"]);idx.run(j["id"],self.workspace)
        self.assertEqual(idx.job(j["id"])["status"],"cancelled")
        self.assertEqual(self.scan()["status"],"completed")
