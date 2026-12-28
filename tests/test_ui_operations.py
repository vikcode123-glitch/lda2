import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from fastapi import HTTPException
from app.api import ui_operations as u, ui_files
from app.reminders import storage,service
from app.reminders.schemas import ReminderCreate

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.folder=self.root/"workspace";self.folder.mkdir()
        perm=self.root/"workspace_permissions.json";perm.write_text(json.dumps({str(self.folder):["read","write"]}))
        cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=self.root))
        for module,attr,value in [(u,"config",cfg),(storage,"config",cfg),(ui_files,"PERMISSIONS_FILE",perm)]:
            p=patch.object(module,attr,value);p.start();self.addCleanup(p.stop)
    def create(self,raw=b"sample upload"):
        return u.create_upload(u.UploadCreate(name="test.txt",folder=str(self.folder),size=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    def denied(self,code,fn,*args):
        with self.assertRaises(HTTPException) as e:fn(*args)
        self.assertEqual(e.exception.status_code,code)
    def test_upload_pause_resume_integrity(self):
        raw=b"hello world";r=self.create(raw);uid=r["id"]
        u.append_chunk(uid,0,raw[:5]);self.assertEqual(u.append_chunk(uid,0,raw[:5])["received"],5)
        u.upload_action(uid,"pause")
        self.denied(409,u.append_chunk,uid,5,raw[5:])
        u.upload_action(uid,"resume");u.append_chunk(uid,5,raw[5:])
        r=u.upload_action(uid,"finish");self.assertEqual(Path(r["path"]).read_bytes(),raw)
        self.assertEqual(u.upload_action(uid,"finish"),r)
    def test_cancel_and_permission(self):
        r=self.create();uid=r["id"];u.append_chunk(uid,0,b"sample")
        self.assertEqual(u.upload_action(uid,"cancel")["received"],0)
        self.denied(409,u.append_chunk,uid,0,b"sample")
        r=self.create();ui_files.remove_folder(str(self.folder))
        self.denied(403,u.append_chunk,r["id"],0,b"sample")
    def test_file_type_and_checksum(self):
        self.denied(415,u.create_upload,u.UploadCreate(name="bad.exe",folder=str(self.folder),size=3,sha256="a"*64))
        r=self.create(b"abc");u.append_chunk(r["id"],0,b"bad")
        self.denied(409,u.upload_action,r["id"],"finish")
        self.assertEqual(list(self.folder.iterdir()),[])
    def test_edit_is_revision_safe_and_preserves_history(self):
        due=datetime.now(timezone.utc)+timedelta(hours=1)
        r=service.create_reminder(ReminderCreate(title="First",due_at=due,timezone="UTC"))
        data=u.ReminderEdit(title="Updated",due_at=due+timedelta(hours=1),timezone="UTC",revision=r["revision"])
        new=u.edit_reminder(r["id"],data)
        self.assertEqual(new["title"],"Updated");self.assertEqual(service.get_reminder(r["id"])["status"],"cancelled")
        self.assertEqual(service.list_history(r["id"])[0]["event"],"rescheduled")
        self.denied(409,u.edit_reminder,r["id"],data)
if __name__=="__main__":unittest.main()
