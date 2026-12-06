from typing import List

from pydantic import BaseModel, Field
from typing import List, Literal

ASPECT_RATIO = {"long": "16:9", "short": "9:16"}
WORDS_PER_SECOND = 2.5  # about 150 spoken words per minute


class Scene(BaseModel):
    number: int
    title: str
    narration: str = Field(
        ..., description="Spoken lines for this scene, copied word for word from the script. No cue tags."
    )
    location: str = Field(..., description="Setting and background, concrete and visual")
    visual_concept: str = Field(..., description="What the viewer sees, in one or two sentences")
    mood: str = Field(..., description="Emotional tone, e.g. curious, tense, upbeat")
    on_screen_text: str = Field(..., description="Text shown on screen, or an empty string if none")
    music_sfx: str = Field(..., description="Music and sound effects for this scene")
    transition: str = Field(..., description="Transition into the next scene, e.g. cut, dissolve")


class Storyboard(BaseModel):
    video_title: str
    visual_style: str = Field(
        ..., description="One overall look for the whole video: medium, color, tone"
    )
    scenes: List[Scene]


class Shot(BaseModel):
    shot_type: str = Field(..., description="e.g. wide, medium, close-up, extreme close-up")
    camera_angle: str = Field(..., description="e.g. eye level, low angle, overhead")
    camera_movement: str = Field(..., description="e.g. static, slow push-in, pan left, handheld")
    lens: str = Field(..., description="e.g. 35mm, 85mm portrait, macro")
    lighting: str = Field(..., description="Light direction, quality and color")
    color_palette: str
    composition: str = Field(..., description="Where the subject sits in the frame")
    image_prompt: str = Field(
        ..., description="Self-contained prompt for an image generator. Never refer to other shots."
    )


class SceneShots(BaseModel):
    scene_number: int
    shots: List[Shot]


class ShotList(BaseModel):
    scenes: List[SceneShots]

class Packaging(BaseModel):
    titles: List[str] = Field(..., description="5 title options, each under 70 characters")
    description: str = Field(..., description="2-4 sentences, first line is the hook")
    tags: List[str] = Field(..., description="8-12 search keywords")
    hashtags: List[str] = Field(..., description="3-5 hashtags, each starting with #")
    thumbnail_concept: str = Field(..., description="One concrete image, easy to read on a phone")
    thumbnail_text: str = Field(..., description="2-4 words at most")
    pinned_comment: str = Field(..., description="A question that invites replies")

class ClipRequest(BaseModel):
    scene_number: int
    queries: List[str] = Field(
        ..., description="2-3 stock footage search queries, most specific first, 1-4 words each"
    )
    is_abstract: bool = Field(
        ..., description="True if real-world footage cannot show this (math, data, diagrams, UI)"
    )


class ScoutPlan(BaseModel):
    scenes: List[ClipRequest]

class MotionSpec(BaseModel):
    scene_number: int
    template: Literal["title_card", "big_number", "bullet_reveal", "bar_chart", "cta_card"]
    headline: str = Field(..., description="Main text, at most 8 words. Empty string if unused")
    subline: str = Field(..., description="Secondary text. Empty string if unused")
    number_start: float = Field(..., description="big_number only, else 0")
    number_end: float = Field(..., description="big_number only, else 0")
    prefix: str = Field(..., description="Before the number, e.g. '$'. Empty if unused")
    suffix: str = Field(..., description="After the number or bar values, e.g. '%'. Empty if unused")
    bullets: List[str] = Field(..., description="bullet_reveal only, else empty list")
    labels: List[str] = Field(..., description="bar_chart only, else empty list")
    values: List[float] = Field(..., description="bar_chart only, else empty list")


class MotionPlan(BaseModel):
    scenes: List[MotionSpec]