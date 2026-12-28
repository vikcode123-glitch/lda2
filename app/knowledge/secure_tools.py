"""The agent uses the same current permissions and index as the frontend."""
from langchain_core.tools import tool
from app.api import ui_files
from app.knowledge.secure_index import retrieve

@tool
def search_knowledge(query:str,k:int=5)->list[dict]:
    """Search the selected readable knowledge folder; return ranked passages with citation identifiers."""
    return retrieve(query,min(max(k,1),8))

@tool
def read_workspace_file(path:str)->dict:
    """Read a UTF-8 workspace file only if current workspace permissions permit."""
    return ui_files.read_file(path)

@tool
def list_workspace_files(path:str)->dict:
    """List a workspace folder using current workspace permissions."""
    return ui_files.browse(path)
