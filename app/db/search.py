import re

from sqlalchemy import text


def create_search_index(connection):
    connection.execute(text("""
        CREATE VIRTUAL TABLE IF NOT EXISTS
        search_index USING fts5(
            entity_type UNINDEXED,
            entity_id UNINDEXED,
            title,
            content
        )
    """))


def rebuild_index(session):
    session.execute(
        text("DELETE FROM search_index")
    )

    session.execute(text("""
        INSERT INTO search_index
        SELECT 'task', id, title, description
        FROM tasks
        WHERE deleted_at IS NULL
    """))

    session.execute(text("""
        INSERT INTO search_index
        SELECT 'note', id, title, content
        FROM notes
        WHERE deleted_at IS NULL
    """))

    session.execute(text("""
        INSERT INTO search_index
        SELECT 'message', m.id, m.role, m.content
        FROM messages m
        JOIN conversations c
            ON m.conversation_id = c.id
        WHERE m.deleted_at IS NULL
          AND c.deleted_at IS NULL
    """))


def search(session, query, limit=20):
    words = re.findall(r"\w+", query)

    if not words:
        return []

    expression = " AND ".join(
        f'"{word}"' for word in words
    )

    try:
        rebuild_index(session)

        rows = session.execute(
            text("""
                SELECT entity_type,
                       entity_id,
                       title,
                       content,
                       bm25(search_index) AS score
                FROM search_index
                WHERE search_index MATCH :query
                ORDER BY score
                LIMIT :limit
            """),
            {
                "query": expression,
                "limit": min(max(limit, 1), 100),
            },
        ).mappings().all()

        results = [dict(row) for row in rows]

        session.commit()

        return results

    except Exception:
        session.rollback()
        raise