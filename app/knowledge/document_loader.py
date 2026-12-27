import json
import logging

from pathlib import Path

import pandas as pd
import yaml

from langchain_core.documents import Document

from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader,
    CSVLoader,
    Docx2txtLoader,
    BSHTMLLoader
)

from app.api.dependencies import get_workspace_service


logger = logging.getLogger(__name__)


DOCUMENT_DIR = Path(
    "workspace/knowledge"
).resolve()


def load_json(path):

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    return [
        Document(
            page_content=json.dumps(
                data,
                indent=2,
                ensure_ascii=False
            ),
            metadata={
                "source": str(path)
            }
        )
    ]


def load_excel(path):

    sheets = pd.read_excel(
        path,
        sheet_name=None
    )

    documents = []

    for sheet_name, dataframe in sheets.items():

        dataframe = dataframe.fillna("")

        for index, row in dataframe.iterrows():

            content = "\n".join(
                f"{column}: {value}"
                for column, value in row.items()
            )

            documents.append(
                Document(
                    page_content=(
                        f"Sheet: {sheet_name}\n"
                        f"{content}"
                    ),
                    metadata={
                        "source": str(path),
                        "sheet": sheet_name,
                        "row": int(index) + 2
                    }
                )
            )

    return documents


def load_yaml(path):

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        data = yaml.safe_load(file)

    return [
        Document(
            page_content=yaml.safe_dump(
                data,
                allow_unicode=True,
                sort_keys=False
            ),
            metadata={
                "source": str(path)
            }
        )
    ]


LOADERS = {

    ".txt": lambda path: TextLoader(
        str(path),
        encoding="utf-8"
    ).load(),

    ".md": lambda path: TextLoader(
        str(path),
        encoding="utf-8"
    ).load(),

    ".log": lambda path: TextLoader(
        str(path),
        encoding="utf-8"
    ).load(),

    ".pdf": lambda path: PyPDFLoader(
        str(path)
    ).load(),

    ".csv": lambda path: CSVLoader(
        str(path),
        encoding="utf-8"
    ).load(),

    ".docx": lambda path: Docx2txtLoader(
        str(path)
    ).load(),

    ".html": lambda path: BSHTMLLoader(
        str(path)
    ).load(),

    ".htm": lambda path: BSHTMLLoader(
        str(path)
    ).load(),

    ".json": load_json,

    ".xlsx": load_excel,

    ".xls": load_excel,

    ".yaml": load_yaml,

    ".yml": load_yaml
}


def can_read_source(source: str):

    try:

        path = (
            DOCUMENT_DIR / source
        ).resolve()

        if not path.is_relative_to(
            DOCUMENT_DIR
        ):

            return False

        if not path.is_file():

            return False

        workspace = get_workspace_service()

        workspace.resolve_path(
            str(path),
            "read"
        )

        return True

    except Exception:

        return False


def load_documents():

    DOCUMENT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    workspace = get_workspace_service()

    documents = []

    for path in sorted(
        DOCUMENT_DIR.rglob("*")
    ):

        if not path.is_file():

            continue

        try:

            resolved_path = path.resolve()

            if not resolved_path.is_relative_to(
                DOCUMENT_DIR
            ):

                continue

            extension = path.suffix.lower()

            loader = LOADERS.get(extension)

            if loader is None:

                continue

            # Enforce existing workspace permissions.

            workspace.resolve_path(
                str(resolved_path),
                "read"
            )

            loaded_documents = loader(
                resolved_path
            )

            for document in loaded_documents:

                if not document.page_content.strip():

                    continue

                document.metadata["source"] = str(
                    resolved_path.relative_to(
                        DOCUMENT_DIR
                    )
                )

                document.metadata["file_type"] = (
                    extension.lstrip(".")
                )

                documents.append(document)

            logger.info(
                "Loaded knowledge file: %s",
                resolved_path.name
            )

        except Exception:

            logger.warning(
                "Skipped unreadable, unauthorized "
                "or invalid knowledge file: %s",
                path.name
            )

    logger.info(
        "Total documents loaded: %s",
        len(documents)
    )

    return documents