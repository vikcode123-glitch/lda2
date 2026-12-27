from fastapi import APIRouter

from app.knowledge.rag import (
    refresh_knowledge,
    get_knowledge_stats,
    search_knowledge
)


router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge"]
)


@router.get("/stats")
def knowledge_stats():

    return get_knowledge_stats()


@router.post("/refresh")
def refresh_index():

    return refresh_knowledge()


@router.get("/search")
def search(query: str):

    result = search_knowledge.invoke({
        "query": query
    })

    return {
        "query": query,
        "context": result
    }