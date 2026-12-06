import operator
from typing import Annotated, List, TypedDict

from pydantic import BaseModel, Field


class Task(BaseModel):
    id: int
    title: str
    brief: str = Field(..., description="What this section should cover")


class Plan(BaseModel):
    blog_title: str
    tasks: List[Task]

class Review(BaseModel):
    approved: bool = Field(..., description="True if the draft needs no major changes")
    feedback: str = Field(..., description="Concrete, actionable improvements")

class State(TypedDict, total=False):
    topic: str
    formats: List[str]
    research: str
    plan: Plan
    sections: Annotated[List[dict], operator.add]
    draft: str
    review: Review
    long_script: str
    short_script: str
    video_plan: bool
    storyboards: dict
    shot_lists: dict
    productions: dict
    packaging: dict