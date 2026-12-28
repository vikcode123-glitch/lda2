from langchain_core.tools import tool
from app.operations import ui_memory as m

@tool
def remember_preference(key:str,value:str,source:str="conversation",confidence:float=0.5)->dict:
    """Propose saving an explicit preference; existing approval policy applies. Conflicts are retained, not overwritten."""
    return m.save(key,value,"assistant",confidence)

@tool
def recall_preferences(limit:int=20)->list[dict]:
    """Read existing active memory facts. Conflicting values must not be silently resolved."""
    return m.recall("",limit)

@tool
def find_preference(key:str="",query:str="",limit:int=10)->list[dict]:
    """Find currently active memories by key or query. Respect conflict flags."""
    return m.recall(query or key,limit)
