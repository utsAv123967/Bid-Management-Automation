from pydantic import BaseModel, Field
from typing import Optional

class FinalReportState(BaseModel):
    """LangGraph State for Report Compilation (Markdown Strings for Map-Reduce Architecture)"""
    exec_summary: Optional[str] = None
    eligibility: Optional[str] = None
    technical: Optional[str] = None
    financial: Optional[str] = None
    legal: Optional[str] = None
    compliance: Optional[str] = None
    timeline: Optional[str] = None
    risk: Optional[str] = None
    strategic: Optional[str] = None
