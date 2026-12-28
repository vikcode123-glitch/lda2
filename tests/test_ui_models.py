import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from app.operations import model_runtime as m,store

class ModelTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=Path(t.name)))
        for mod in (m,store):
            p=patch.object(mod,"config",cfg);p.start();self.addCleanup(p.stop)
        p=patch.object(m.policy,"rules",return_value={"max_daily_model_calls":100,"max_run_model_calls":5,"daily_cost_alert_usd":100})
        p.start();self.addCleanup(p.stop)
        p=patch.object(m.chat_control,"cancelled",return_value=False);p.start();self.addCleanup(p.stop)
    def model(self,name):
        return m.add(m.ModelSpec(provider="gemini",model=name,input_rate="0.123456",output_rate="0.654321",price_source="test fixture only"))
    def mark(self,mid):
        with store.db() as conn:
            conn.execute("UPDATE ui_models SET test_status='completed' WHERE id=?",(mid,))
    def test_decimal(self):
        self.assertEqual(m.exact_cost(1,1,"0.123456","0.654321"),"0.000000777777")
        self.assertIsNone(m.exact_cost(None,1,"0","1"))
        self.assertEqual(m.exact_cost(0,0,"0","0"),"0")
    def test_selection_rejects_without_test(self):
        mid=self.model("model-a")
        with patch.object(m,"availability",return_value=None):
            with self.assertRaises(ValueError):m.select(mid,[])
            self.assertEqual(m.selection()["primary"],"legacy")
            self.mark(mid);m.select(mid,[])
            self.assertEqual(m.selection()["primary"],mid)
    def test_failed_timeout_fallback_and_exact_total(self):
        a,b=self.model("model-a"),self.model("model-b")
        self.mark(a);self.mark(b)
        with patch.object(m,"availability",return_value=None):m.select(a,[b])
        class Fails:
            def invoke(self,messages):raise TimeoutError("private API key must not leak")
        class Works:
            def invoke(self,messages):return SimpleNamespace(usage_metadata={"input_tokens":1,"output_tokens":1})
        rid=store.new_run("chat","test")
        with patch.object(m,"build",side_effect=[Fails(),Works()]):
            m.chat_call(rid,"general",[],[],lambda:None)
        r=m.report(rid);self.assertEqual(r["known_cost_usd"],"0.000000777777");self.assertEqual(r["unknown_cost_calls"],1)
        self.assertEqual([x["status"] for x in r["attempts"]],["failed","completed"])
        self.assertNotIn("private API key",str(r));self.assertIn("TimeoutError",r["attempts"][1]["reason"])
        self.assertEqual(store.report_usage()["calls"],2)
    def test_all_fail_and_limits(self):
        mid=self.model("model-a");self.mark(mid)
        with patch.object(m,"availability",return_value=None):m.select(mid,[])
        rid=store.new_run("chat","test")
        with patch.object(m,"build",side_effect=TimeoutError()):
            with self.assertRaisesRegex(ValueError,"All configured"):m.chat_call(rid,"general",[],[],lambda:None)
        self.assertIsNone(m.report(rid)["known_cost_usd"])
        with patch.object(m.policy,"rules",return_value={"max_daily_model_calls":1,"max_run_model_calls":5}):
            with self.assertRaisesRegex(RuntimeError,"Daily model call limit"):m.chat_call(rid,"general",[],[],lambda:None)
        self.assertEqual(m.report(rid)["calls"],1)
    def test_action_result_and_run_plan(self):
        rid=store.new_run("chat","test")
        self.assertEqual(m.run_plan(rid)["primary"],"legacy")
        mid=self.model("new");self.mark(mid)
        with patch.object(m,"availability",return_value=None):m.select(mid,[])
        self.assertEqual(m.run_plan(rid)["primary"],"legacy")
        action={"tool":"create_task","call_id":"x","args":{"title":"Study"}}
        m.action_result(rid,action,{"status":"completed","result":{"id":"task-1","title":"Study","secret":"do not show"}})
        action2={"tool":"create_task","call_id":"y","args":{"title":"Dry"}}
        m.action_result(rid,action2,{"status":"would_require_approval"})
        cards=m.report(rid)["actions"];self.assertEqual(cards[0]["record_id"],"task-1");self.assertNotIn("secret",cards[0]["result"]);self.assertIsNone(cards[1]["record_id"])
if __name__=="__main__":unittest.main()
