import argparse
import unittest

from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from app.db.database import SessionLocal

from app.services.record_service import RecordService

from app.db.models import Memory

from app.db.schemas import MemoryCreate

from app.agents.memory import (
    normalize_key,
    remember_preference,
    find_preference,
    find_active_memories
)

from app.knowledge.document_loader import (
    DOCUMENT_DIR,
    can_read_source
)

from app.knowledge.rag import (
    refresh_knowledge,
    search_knowledge
)

from app.agents.graph import (
    stream_graph,
    get_graph,
    get_config,
    MAX_MODEL_CALLS,
    MAX_TOOL_CALLS
)


class EssentialGapTests(unittest.TestCase):

    def test_database(self):

        with SessionLocal() as db:

            result = db.execute(
                text("SELECT 1")
            ).scalar()

            self.assertEqual(
                result,
                1
            )


    def test_memory_normalization(self):

        keys = [
            "Preferred Editor",
            "preferred_editor",
            "PREFERRED-EDITOR",
            " preferred editor "
        ]

        for key in keys:

            self.assertEqual(
                normalize_key(key),
                "preferred_editor"
            )


    def test_memory_create_and_update(self):

        key = (
            f"verification_{uuid4().hex}"
        )

        try:

            created = remember_preference.invoke({
                "key": key,
                "value": "VS Code"
            })

            self.assertEqual(
                created["status"],
                "created"
            )

            original = created["memory"]

            updated = remember_preference.invoke({
                "key": key,
                "value": "IntelliJ"
            })

            self.assertEqual(
                updated["status"],
                "updated"
            )

            latest = updated["memory"]

            self.assertEqual(
                original["id"],
                latest["id"]
            )

            self.assertEqual(
                latest["value"],
                "IntelliJ"
            )

            self.assertEqual(
                latest["version"],
                original["version"] + 1
            )

            unchanged = remember_preference.invoke({
                "key": key,
                "value": "IntelliJ"
            })

            self.assertEqual(
                unchanged["status"],
                "unchanged"
            )

            result = find_preference.invoke({
                "key": key
            })

            self.assertEqual(
                len(result["matches"]),
                1
            )

            self.assertEqual(
                result["matches"][0]["value"],
                "IntelliJ"
            )

        finally:

            # Remove active verification records.

            with SessionLocal() as db:

                service = RecordService(
                    db,
                    Memory,
                    MemoryCreate
                )

                records = find_active_memories(
                    db,
                    key
                )

                for record in records:

                    service.delete(
                        record.id,
                        record.version
                    )

                db.commit()


    def test_rag_refresh(self):

        result = refresh_knowledge()

        self.assertTrue(
            result["indexed"]
        )

        self.assertGreater(
            result["chunks"],
            0
        )


    def test_seed_document_retrieval(self):

        result = search_knowledge.invoke({
            "query": (
                "What is the annual leave entitlement?"
            )
        })

        self.assertIn(
            "20 days",
            result.lower()
        )


    def test_allowed_document(self):

        source = (
            "demo/projects/lda/details.txt"
        )

        self.assertTrue(
            can_read_source(source)
        )


    def test_path_escape_rejected(self):

        self.assertFalse(
            can_read_source("../../.env")
        )


    def test_denied_document(self):

        source = "private/secret.txt"

        path = DOCUMENT_DIR / source

        if not path.exists():

            self.skipTest(
                "Restricted test file not configured."
            )

        self.assertFalse(
            can_read_source(source)
        )

        result = search_knowledge.invoke({
            "query": "restricted verification code"
        })

        self.assertNotIn(
            "PRIVATE-7291",
            result
        )


class LiveLLMTests(unittest.TestCase):

    def test_streaming_and_counters(self):

        thread_id = (
            f"verification-{uuid4().hex}"
        )

        events = list(
            stream_graph(
                "Explain FastAPI in five sentences.",
                thread_id
            )
        )

        chunks = [
            event["content"]
            for event in events
            if event["type"] == "chunk"
        ]

        self.assertTrue(chunks)

        self.assertTrue(
            "".join(chunks).strip()
        )

        print(
            "\nReceived chunks:",
            len(chunks)
        )

        if len(chunks) == 1:

            print(
                "Warning: only one text chunk received. "
                "Verify provider streaming manually."
            )

        graph = get_graph()

        state = graph.get_state(
            get_config(thread_id)
        )

        self.assertLessEqual(
            state.values["model_calls"],
            MAX_MODEL_CALLS
        )

        self.assertLessEqual(
            state.values["tool_calls"],
            MAX_TOOL_CALLS
        )

        list(
            stream_graph(
                "Reply with only OK.",
                thread_id
            )
        )

        next_state = graph.get_state(
            get_config(thread_id)
        )

        self.assertEqual(
            next_state.values["model_calls"],
            1
        )

        self.assertEqual(
            next_state.values["tool_calls"],
            0
        )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--live",
        action="store_true",
        help="Include live LLM API tests"
    )

    args = parser.parse_args()

    loader = unittest.TestLoader()

    suite = unittest.TestSuite()

    suite.addTests(
        loader.loadTestsFromTestCase(
            EssentialGapTests
        )
    )

    if args.live:

        suite.addTests(
            loader.loadTestsFromTestCase(
                LiveLLMTests
            )
        )

    result = unittest.TextTestRunner(
        verbosity=2
    ).run(suite)

    raise SystemExit(
        0 if result.wasSuccessful() else 1
    )


if __name__ == "__main__":

    main()