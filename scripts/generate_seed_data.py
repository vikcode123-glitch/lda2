import json
import csv

from pathlib import Path
from datetime import datetime, timedelta, timezone

import pandas as pd

from reportlab.pdfgen import canvas


SEED_DIR = Path("seed-data")
KNOWLEDGE_DIR = Path("workspace/knowledge/demo")

NOW = datetime.now(timezone.utc)


def future_date(days, hour=10):

    return (
        NOW + timedelta(days=days)
    ).replace(
        hour=hour,
        minute=0,
        second=0,
        microsecond=0
    ).isoformat()


def write_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_text(
        json.dumps(data, indent=2),
        encoding="utf-8"
    )


def write_text(path, content):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_text(
        content.strip(),
        encoding="utf-8"
    )


def generate_tasks():

    tasks = [
        {
            "title": "Complete RAG implementation",
            "description": "Improve document retrieval",
            "status": "in_progress",
            "priority": "high",
            "due_date": future_date(2)
        },
        {
            "title": "Prepare project presentation",
            "description": "Prepare architecture and demo",
            "status": "todo",
            "priority": "high",
            "due_date": future_date(5)
        },
        {
            "title": "Review API documentation",
            "description": "Review FastAPI endpoints",
            "status": "todo",
            "priority": "medium",
            "due_date": future_date(3)
        },
        {
            "title": "Configure SQLite database",
            "description": "Initialize database and migrations",
            "status": "completed",
            "priority": "high",
            "due_date": None
        },
        {
            "title": "Update project README",
            "description": "Document completed milestones",
            "status": "todo",
            "priority": "low",
            "due_date": future_date(7)
        },
        {
            "title": "Write unit tests",
            "description": "Test repository and services",
            "status": "todo",
            "priority": "high",
            "due_date": future_date(4)
        },
        {
            "title": "Review monthly expenses",
            "description": "Check budget spreadsheet",
            "status": "todo",
            "priority": "medium",
            "due_date": future_date(6)
        },
        {
            "title": "Learn LangGraph checkpointing",
            "description": "Understand persistent memory",
            "status": "completed",
            "priority": "medium",
            "due_date": None
        }
    ]

    write_json(
        SEED_DIR / "tasks.json",
        tasks
    )


def generate_events():

    events = [
        {
            "title": "Daily Standup",
            "description": "Engineering team discussion",
            "start_time": future_date(1, 9),
            "end_time": future_date(1, 10)
        },
        {
            "title": "Project Architecture Review",
            "description": "Review assistant architecture",
            "start_time": future_date(2, 11),
            "end_time": future_date(2, 12)
        },
        {
            "title": "Sprint Planning",
            "description": "Plan upcoming sprint",
            "start_time": future_date(3, 14),
            "end_time": future_date(3, 15)
        },
        {
            "title": "Project Demonstration",
            "description": "Demonstrate Local Desktop Assistant",
            "start_time": future_date(5, 10),
            "end_time": future_date(5, 11)
        }
    ]

    write_json(
        SEED_DIR / "events.json",
        events
    )


def generate_notes():

    notes = [
        {
            "title": "Project Review Notes",
            "content": (
                "Explain RAG, LangGraph, SQLite "
                "checkpointing and tool execution."
            )
        },
        {
            "title": "Engineering Guidelines",
            "content": (
                "Use modular architecture, reusable "
                "services and meaningful error handling."
            )
        },
        {
            "title": "Learning Goals",
            "content": (
                "Learn advanced Python, FastAPI, "
                "LangChain and LangGraph."
            )
        }
    ]

    write_json(
        SEED_DIR / "notes.json",
        notes
    )


def generate_memories():

    memories = [
        {
            "key": "name",
            "value": "Meera Iyer",
            "source": "synthetic_seed_data",
            "confidence": 1.0
        },
        {
            "key": "preferred_language",
            "value": "Python",
            "source": "synthetic_seed_data",
            "confidence": 1.0
        },
        {
            "key": "response_style",
            "value": "Concise and practical explanations",
            "source": "synthetic_seed_data",
            "confidence": 1.0
        },
        {
            "key": "working_hours",
            "value": "9 AM to 6 PM IST",
            "source": "synthetic_seed_data",
            "confidence": 1.0
        }
    ]

    write_json(
        SEED_DIR / "memories.json",
        memories
    )


def generate_knowledge():

    # JSON document

    write_json(
        KNOWLEDGE_DIR / "personal/profile.json",
        {
            "name": "Meera Iyer",
            "role": "Software Engineer",
            "department": "Engineering",
            "location": "Bengaluru",
            "skills": [
                "Python",
                "FastAPI",
                "SQLAlchemy",
                "LangGraph"
            ],
            "manager": "Arjun Rao"
        }
    )

    # TXT document

    write_text(
        KNOWLEDGE_DIR / "projects/lda/details.txt",
        f"""
Project: Local Desktop Assistant
Project Code: LDA-101
Project Owner: Meera Iyer
Backend: FastAPI
Database: SQLite
LLM Provider: Anthropic Claude
Framework: LangGraph
Demo Deadline: {future_date(5)}
Current Milestone: 7
        """
    )

    # Markdown document

    write_text(
        KNOWLEDGE_DIR / "projects/lda/architecture.md",
        """
# Local Desktop Assistant Architecture

The backend uses FastAPI and SQLite.

The repository layer manages database operations.

The service layer implements business rules.

LangGraph manages AI execution and tool calling.

RAG retrieves knowledge using local embeddings.

Conversation checkpoints are stored in SQLite.
        """
    )

    # Excel document

    excel_path = (
        KNOWLEDGE_DIR /
        "finance/monthly/expenses.xlsx"
    )

    excel_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    expenses = pd.DataFrame([
        {
            "Category": "Food",
            "Amount": 6500,
            "Currency": "INR"
        },
        {
            "Category": "Travel",
            "Amount": 4200,
            "Currency": "INR"
        },
        {
            "Category": "Rent",
            "Amount": 18000,
            "Currency": "INR"
        },
        {
            "Category": "Internet",
            "Amount": 999,
            "Currency": "INR"
        }
    ])

    budget = pd.DataFrame([
        {"Category": "Food", "Budget": 8000},
        {"Category": "Travel", "Budget": 5000},
        {"Category": "Rent", "Budget": 18000}
    ])

    with pd.ExcelWriter(
        excel_path,
        engine="openpyxl"
    ) as writer:

        expenses.to_excel(
            writer,
            sheet_name="Expenses",
            index=False
        )

        budget.to_excel(
            writer,
            sheet_name="Budget",
            index=False
        )

    # CSV document

    csv_path = (
        KNOWLEDGE_DIR /
        "projects/lda/reports/progress.csv"
    )

    csv_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerows([
            ["Milestone", "Status"],
            ["1", "Implemented"],
            ["2", "Implemented"],
            ["3", "Implemented"],
            ["4", "Core implemented"],
            ["5", "Fast-track implemented"],
            ["6", "Fast-track implemented"],
            ["7", "Fast-track implemented"]
        ])

    # PDF document

    pdf_path = (
        KNOWLEDGE_DIR /
        "reference/policies/leave_policy.pdf"
    )

    pdf_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    pdf = canvas.Canvas(str(pdf_path))

    pdf.setFont("Helvetica", 12)

    lines = [
        "Demo Company - Leave Policy",
        "Annual leave entitlement: 20 days",
        "Sick leave entitlement: 10 days",
        "Leave approval requires manager consent.",
        "Employees should apply 3 days in advance.",
        "This is a fictional demonstration policy."
    ]

    y = 780

    for line in lines:

        pdf.drawString(50, y, line)

        y -= 25

    pdf.save()


def main():

    generate_tasks()
    generate_events()
    generate_notes()
    generate_memories()
    generate_knowledge()

    print("Seed data generated successfully.")

    print(f"Structured data: {SEED_DIR}")

    print(f"Knowledge documents: {KNOWLEDGE_DIR}")


if __name__ == "__main__":

    main()