from pathlib import Path

from sqlalchemy import inspect, select, func

from app.db.database import SessionLocal

from app.db.models import (
    Task,
    Event,
    Note,
    Memory
)

from app.knowledge.document_loader import (
    load_documents
)

from app.knowledge.rag import (
    refresh_knowledge,
    search_knowledge
)


def verify_database():

    print("\n--- Database Verification ---")

    with SessionLocal() as db:

        inspector = inspect(db.get_bind())

        print(
            "Tables:",
            inspector.get_table_names()
        )

        for model in [
            Task,
            Event,
            Note,
            Memory
        ]:

            count = db.scalar(
                select(func.count()).select_from(
                    model
                )
            )

            print(
                f"{model.__tablename__}: "
                f"{count} records"
            )


def verify_documents():

    print("\n--- Document Verification ---")

    documents = load_documents()

    sources = {
        document.metadata.get("source")
        for document in documents
    }

    for source in sorted(
        source for source in sources if source
    ):

        print(source)

    print(
        f"Document objects: {len(documents)}"
    )

    assert documents, "No documents loaded"


def verify_rag():

    print("\n--- RAG Verification ---")

    stats = refresh_knowledge()

    print(stats)

    test_cases = [
        (
            "What is the annual leave entitlement?",
            "20 days"
        ),
        (
            "What is the project code for LDA?",
            "LDA-101"
        ),
        (
            "What is the amount spent on travel?",
            "4200"
        )
    ]

    passed = 0

    for query, expected in test_cases:

        result = search_knowledge.invoke({
            "query": query
        })

        success = (
            expected.lower() in result.lower()
        )

        print(
            f"\nQuery: {query}"
        )

        print(
            "PASS" if success else "FAIL"
        )

        print(result)

        if success:

            passed += 1

    print(
        f"\nRAG checks: "
        f"{passed}/{len(test_cases)} passed"
    )

    return passed == len(test_cases)


def main():

    verify_database()

    verify_documents()

    rag_passed = verify_rag()

    print("\n--- Checkpoint Database ---")

    checkpoint = Path(
        "data/checkpoints.db"
    )

    print(
        "Exists:",
        checkpoint.exists()
    )

    if not rag_passed:

        raise SystemExit(
            "Some RAG checks failed."
        )

    print("\nVerification script completed.")


if __name__ == "__main__":

    main()