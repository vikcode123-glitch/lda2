import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api import ui_settings
from app.operations import access


class FakeConfig:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.settings = SimpleNamespace(app_name="Lumi", data_dir=self.folder, log_level="INFO", request_timeout=30)
    def reload(self):
        disk = json.loads(ui_settings.CONFIG_PATH.read_text()) if ui_settings.CONFIG_PATH.exists() else {}
        self.settings.log_level = disk.get("log_level", "INFO")
        self.settings.request_timeout = disk.get("request_timeout", 30)


class UiSettingsTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        cfg = FakeConfig(d.name)
        for obj, key, value in [(ui_settings,"config",cfg),(ui_settings,"CONFIG_PATH",Path(d.name)/"config.json"),(access,"config",cfg)]:
            p = patch.object(obj,key,value);p.start();self.addCleanup(p.stop)
        p=patch.dict(os.environ,{"ASSISTANT_API_TOKEN":"x"*32},clear=True);p.start();self.addCleanup(p.stop)
        p=patch.object(ui_settings,"dotenv_values",return_value={});p.start();self.addCleanup(p.stop)
        app=FastAPI();app.add_middleware(access.LocalAccessMiddleware);app.include_router(ui_settings.router)
        self.client=TestClient(app)
        self.h={"X-Assistant-Token":"x"*32}

    def test_auth_and_missing_key(self):
        self.assertEqual(self.client.get("/api/ui/settings").status_code,401)
        data=self.client.get("/api/ui/settings",headers=self.h).json()
        self.assertEqual(data["llm"]["key_status"],"missing")
        self.assertNotIn("x"*32,json.dumps(data))

    def test_safe_update(self):
        r=self.client.patch("/api/ui/settings",headers=self.h,json={"log_level":"WARNING","request_timeout":45})
        self.assertEqual(r.status_code,200)
        self.assertEqual(ui_settings.config.settings.request_timeout,45)
        self.assertEqual(self.client.patch("/api/ui/settings",headers=self.h,json={"data_dir":"other"}).status_code,422)

    def test_env_override(self):
        with patch.dict(os.environ,{"LOG_LEVEL":"INFO","GEMINI_API_KEY":"fake-secret-value","LLM_PROVIDER":"gemini"}):
            r=self.client.get("/api/ui/settings",headers=self.h).json()
            self.assertEqual(r["llm"]["key_status"],"configured")
            self.assertNotIn("fake-secret-value",json.dumps(r))
            self.assertEqual(self.client.patch("/api/ui/settings",headers=self.h,json={"log_level":"ERROR"}).status_code,409)

    def test_invalid_and_rollback(self):
        self.assertEqual(self.client.patch("/api/ui/settings",headers=self.h,json={"request_timeout":999}).status_code,422)
        with patch.object(ui_settings.config,"reload",side_effect=[ValueError("invalid"),None]):
            r=self.client.patch("/api/ui/settings",headers=self.h,json={"request_timeout":45})
            self.assertEqual(r.status_code,400)
            self.assertFalse(ui_settings.CONFIG_PATH.exists())


if __name__=="__main__":
    unittest.main()
