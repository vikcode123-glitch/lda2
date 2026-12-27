import unittest

from pathlib import Path

from sqlalchemy import text

from app.db.database import SessionLocal

from app.db.schemas import TaskCreate, EventCreate

from app.knowledge.document_loader import load_documents

from app.knowledge.rag import (
    refresh_knowledge,
    search_knowledge
)


class ProjectSmokeTests(unittest.TestCase):

    # Milestone 2: Database

    def test_database_connection(self):

        with SessionLocal() as db:

            result = db.execute(
                text("SELECT 1")
            ).scalar()

            self.assertEqual(result, 1)


    # Milestone 2: Schema validation

    def test_valid_task(self):

        task = TaskCreate(
            title="Testing",
            priority="high"
        )

        self.assertEqual(
            task.status,
            "todo"
        )


    def test_invalid_task(self):

        with self.assertRaises(ValueError):

            TaskCreate(
                title="",
                priority="high"
            )


    def test_invalid_priority(self):

        with self.assertRaises(ValueError):

            TaskCreate(
                title="Testing",
                priority="invalid"
            )


    # Milestone 3: Calendar validation

    def test_invalid_event(self):

        with self.assertRaises(ValueError):

            EventCreate(
                title="Invalid Meeting",
                start_time=(
                    "2027-02-01T12:00:00+05:30"
                ),
                end_time=(
                    "2027-02-01T11:00:00+05:30"
                )
            )


    # Milestone 6: Document loading

    def test_knowledge_directory(self):

        directory = Path(
            "workspace/knowledge"
        )

        self.assertTrue(directory.is_dir())


    def test_document_loading(self):

        documents = load_documents()

        self.assertGreater(
            len(documents),
            0
        )


    def test_document_metadata(self):

        documents = load_documents()

        for document in documents:

            self.assertIn(
                "source",
                document.metadata
            )

            self.assertTrue(
                document.page_content.strip()
            )


    # Milestone 6: RAG

    def test_rag_refresh(self):

        stats = refresh_knowledge()

        self.assertTrue(stats["indexed"])

        self.assertGreater(
            stats["chunks"],
            0
        )


    def test_rag_retrieval(self):

        cases = [
            (
                "What is the project code for LDA?",
                "LDA-101"
            ),
            (
                "What is the annual leave entitlement?",
                "20 days"
            ),
            (
                "Who is Meera Iyer's manager?",
                "Arjun Rao"
            ),
            (
                "What is the amount spent on travel?",
                "4200"
            )
        ]

        for query, expected in cases:

            with self.subTest(query=query):

                result = search_knowledge.invoke({
                    "query": query
                })

                self.assertIn(
                    expected.lower(),
                    result.lower()
                )


if __name__ == "__main__":

    unittest.main(verbosity=2)