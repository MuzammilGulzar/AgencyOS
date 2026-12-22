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
    template: Literal["title_card", "big_number", "bullet_reveal", "bar_chart", "cta_card", "diagram",
                      "timeline", "donut", "line_chart", "icon_row", "chat", "panel", "checklist"]
    headline: str = Field(..., description="Main text, at most 8 words. Empty string if unused")
    subline: str = Field(..., description="Secondary text. Empty string if unused")
    number_start: float = Field(..., description="big_number only, else 0")
    number_end: float = Field(..., description="big_number only, else 0")
    prefix: str = Field(..., description="Before the number, e.g. '$'. Empty if unused")
    suffix: str = Field(..., description="After the number or bar values, e.g. '%'. Empty if unused")
    bullets: List[str] = Field(..., description="bullet_reveal only, else empty list")
    labels: List[str] = Field(
        ..., description="bar_chart, timeline (event names, no digits), donut (slice names), line_chart (x labels); else empty list")
    values: List[float] = Field(
        ..., description="bar_chart values; timeline years; donut percentages; line_chart y values; else empty list")
    layout: Literal["none", "flow", "fan_in", "fan_out", "pick", "compare", "arrow", "plus", "versus"] = Field(
        ..., description="diagram: flow, fan_in, fan_out, pick or compare. icon_row: arrow (A leads to B), plus "
                         "(A and B together) or versus (A against B). 'none' for every other template")
    items: List[str] = Field(
        ..., description="diagram only. flow: 3-5 steps in order. fan_in: 3-5 inputs. fan_out: 3-5 outputs. pick: 4-8 options. compare: left column, "
                         "first entry is its title then 2-3 points. Labels of 1-3 words, no digits. Else empty list")
    items2: List[str] = Field(
        ..., description="diagram only. fan_in: exactly one result label. fan_out: exactly one source label. pick: the chosen options, copied exactly from items. compare: right column, first entry is "
                         "its title then 2-3 points. Else empty list")
    icon: Literal["none", "tree", "data", "person", "gear", "check", "factory", "coin", "people", "building", "globe",
                  "scale", "up", "down", "lock", "book", "bulb", "heart", "shield", "cart", "house", "clock",
                  "chart", "flag", "vote"] = Field(
        ..., description="diagram or title_card: the picture used. 'none' otherwise")
    icons: List[str] = Field(default_factory=list, description="icon_row only: one icon name per item, from the same "
                             "list as icon (factory, coin, people, building, globe, scale, up, down, lock, book, bulb, "
                             "heart, shield, cart, house, clock, chart, flag, vote, person, gear, check, data, tree)")


class MotionPlan(BaseModel):
    scenes: List[MotionSpec]

BEAT_ROLES = ["hook", "establish_place", "introduce_concept", "explain_process", "show_statistic",
              "show_comparison", "show_timeline", "present_evidence", "emotional_impact",
              "transition", "conclusion"]


class Beat(BaseModel):
    scene_number: int
    role: Literal["hook", "establish_place", "introduce_concept", "explain_process", "show_statistic",
                  "show_comparison", "show_timeline", "present_evidence", "emotional_impact",
                  "transition", "conclusion"] = Field(..., description="What this beat does in the story")
    explains: str = Field(..., description="One sentence: what the viewer should understand after this beat")
    claim_ids: List[int] = Field(..., description="Indexes of the listed claims this beat illustrates, else empty")
    source_ids: List[str] = Field(..., description="Always an empty list; the code fills it in")
    concrete: bool = Field(..., description="True only if a camera could film what is being talked about")
    tangent: bool = Field(..., description="True if a viewer needs this beat less than the main explanation")
    ideal_visual: str = Field(
        ..., description="The best visual if anything could be drawn, e.g. 'animated diagram of many trees voting'")
    visual: str = Field(..., description="One name from the available visuals list")
    fallback: str = Field(..., description="A different name from the available visuals list")
    image_prompt: str = Field("", description="Prompt for an image model: subject, environment, composition, lighting, "
                              "camera angle, lens, atmosphere, style. 25 to 60 words. No text or logos in the picture.")
    video_prompt: str = Field("", description="Prompt for a video model: the same scene as it MOVES. Say what the subject "
                              "does over the 2 to 4 seconds. 20 to 50 words.")
    camera_movement: str = Field("", description="Camera only, e.g. 'slow push-in', 'static macro', 'pan left'")
    subject_motion: str = Field("", description="What the subject or object does, separate from the camera")
    composition_lighting: str = Field("", description="Framing and light, e.g. 'tight close-up, soft side light, shallow focus'")
    sound_ambience: str = Field("", description="Short ambience or effect that fits the moment, or an empty string")


class BeatPlan(BaseModel):
    beats: List[Beat]