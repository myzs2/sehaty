# Data contracts: every agent receives and returns one of these shapes.
# Pydantic checks the types when an object is made, so a wrong value stops at the border, not deep inside an agent.
# The class syntax is forced by Pydantic: each class is only a list of named fields.

import uuid
from typing import Literal, Optional

from pydantic import BaseModel, Field

AgentName = Literal["triage", "chair", "knowledge", "medicine", "lab", "care", "reviewer"]
RiskLevel = Literal["low", "medium", "high", "critical"]


# a short random id for one run: "3f9a0c1b2d4e"
def new_run_id():
    return uuid.uuid4().hex[:12]


# ---------- input ----------

class PatientProfile(BaseModel):
    age_years: Optional[int] = Field(None, ge=0, le=120, description="Age in years, if the user gave it")
    sex: Optional[Literal["male", "female"]] = Field(None, description="Biological sex, used by lab ranges and medicine checks")
    pregnant: Optional[bool] = Field(None, description="True if the person is pregnant")
    conditions: list[str] = Field(default_factory=list, description="Long-term diseases, in English or Arabic")
    medicines: list[str] = Field(default_factory=list, description="Medicines the person already takes")
    allergies: list[str] = Field(default_factory=list, description="Known allergies")


class PatientInput(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="The user's message, Arabic or English")
    profile: PatientProfile = Field(default_factory=PatientProfile, description="Saved facts; kept in the browser only")


# ---------- the chair's plan ----------

class LabValue(BaseModel):
    test: str = Field(..., description="Test name in English, e.g. 'A1C'")
    value: float = Field(..., description="The number the user wrote")
    unit: Optional[str] = Field(None, description="Unit if written, e.g. 'mg/dL'")


class Reminder(BaseModel):
    medicine: str = Field(..., description="Medicine to remind about")
    times: list[str] = Field(default_factory=list, description="Times of day, 24h 'HH:MM'")
    days: Optional[int] = Field(None, ge=1, le=365, description="How many days, if said")


class Plan(BaseModel):
    question_en: str = Field(..., description="The user's question rewritten in clear English for the library search")
    keywords: str = Field("", description="Short English keywords for the word search and the rerank")
    agents: list[Literal["knowledge", "medicine", "lab", "care"]] = Field(default_factory=list, description="Specialists to call")
    emergency: Literal["none", "urgent", "emergency"] = Field("none", description="Danger level of the NEW message")
    emergency_sign: Optional[str] = Field(None, description="The danger sign in short English")
    medicines: list[str] = Field(default_factory=list, description="Medicine names as the user wrote them")
    prescribed: Optional[str] = Field(None, description="For a substitute question: the medicine the doctor wrote")
    foods: list[str] = Field(default_factory=list, description="Foods asked about with a medicine, in English")
    labs: list[LabValue] = Field(default_factory=list, description="Lab numbers in the message")
    reminder: Optional[Reminder] = Field(None, description="A reminder request, if any")
    off_topic: bool = Field(False, description="True only when the message has nothing to do with health")
    language: Literal["ar", "en"] = Field("ar", description="Language for the reply")


# ---------- what the agents return ----------

class TriageResult(BaseModel):
    level: Literal["none", "urgent", "emergency"] = Field(..., description="Danger level")
    sign: Optional[str] = Field(None, description="What matched, short")
    decided_by: Literal["rules", "llm"] = Field(..., description="Fixed rules in code, or the chair's LLM plan")


class Citation(BaseModel):
    number: int = Field(..., ge=1, description="Source number shown in the answer as [1], [2] ...")
    title: str = Field(..., description="Page title")
    url: str = Field(..., description="MedlinePlus or data source link")
    quote: Optional[str] = Field(None, description="Exact English sentence from the source, checked by code")


class AgentReport(BaseModel):
    agent: AgentName = Field(..., description="Who wrote this report")
    status: Literal["ok", "no_data", "needs_info", "error"] = Field(..., description="How the work ended")
    risk: RiskLevel = Field("low", description="The risk this specialist sees")
    findings: list[str] = Field(default_factory=list, description="Facts for the chair, one per line")
    citations: list[Citation] = Field(default_factory=list, description="Where the facts come from")
    metrics: dict[str, float] = Field(default_factory=dict, description="Numbers: scores, counts, seconds")


class FinalDecision(BaseModel):
    decision: Literal["answer", "answer_with_warning", "see_doctor_today", "go_to_emergency", "ask_more", "out_of_scope"] = Field(
        ..., description="What the system decided to do")
    risk_level: RiskLevel = Field(..., description="Overall risk")
    needs_human_review: bool = Field(..., description="True when a doctor or pharmacist should look at this case")
    summary: str = Field(..., description="One-line reason in English")
    reasons: list[str] = Field(default_factory=list, description="The rules that fired")


class StepTrace(BaseModel):
    speaker: AgentName = Field(..., description="The agent that did this step")
    step_type: Literal["route", "tool", "check", "decision", "answer", "error"] = Field(..., description="Kind of step")
    content: str = Field(..., description="What happened, short")
    seconds: float = Field(0.0, ge=0, description="Time this step took")


class BoardResult(BaseModel):
    run_id: str = Field(default_factory=new_run_id, description="Id of this run")
    input: PatientInput = Field(..., description="What the user sent")
    plan: Optional[Plan] = Field(None, description="The chair's plan (None when triage stopped early)")
    reports: list[AgentReport] = Field(default_factory=list, description="Specialist reports")
    answer: str = Field(..., description="The text the user reads")
    citations: list[Citation] = Field(default_factory=list, description="Checked sources under the answer")
    decision: FinalDecision = Field(..., description="The final decision")
    traces: list[StepTrace] = Field(default_factory=list, description="Every step, in order")
    seconds: float = Field(0.0, description="Total time")
