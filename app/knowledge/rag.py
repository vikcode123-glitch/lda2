from pathlib import Path
from functools import lru_cache

from langchain_core.tools import tool
from langchain_core.vectorstores import InMemoryVectorStore

from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader
)

from langchain_huggingface import HuggingFaceEmbeddings

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)


DOCUMENT_DIR = Path("workspace/knowledge").resolve()


@lru_cache(maxsize=1)
def get_vector_store():

    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

    vector_store = InMemoryVectorStore(
        embedding=embeddings
    )

    documents = []

    DOCUMENT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    for path in DOCUMENT_DIR.iterdir():

        if not path.is_file():
            continue

        if not path.resolve().is_relative_to(DOCUMENT_DIR):
            continue

        if path.suffix.lower() == ".txt":

            loader = TextLoader(
                str(path),
                encoding="utf-8"
            )

        elif path.suffix.lower() == ".pdf":

            loader = PyPDFLoader(str(path))

        else:
            continue

        documents.extend(loader.load())

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100
    )

    chunks = splitter.split_documents(documents)

    if chunks:
        vector_store.add_documents(chunks)

    return vector_store


@tool
def search_knowledge(query: str) -> str:
    """Search permitted local documents for relevant information."""

    vector_store = get_vector_store()

    results = vector_store.similarity_search(
        query,
        k=3
    )

    if not results:
        return "No relevant documents found."

    context = []

    for document in results:

        source = Path(
            document.metadata.get("source", "unknown")
        ).name

        page = document.metadata.get("page")

        citation = source

        if isinstance(page, int):
            citation += f", page {page + 1}"

        context.append(
            f"Source: {citation}\n"
            f"Content: {document.page_content}"
        )

    return "\n\n".join(context)