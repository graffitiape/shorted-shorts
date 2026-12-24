"""Editorial direction shared by post writing and transcript analysis."""
from enum import StrEnum


class EditorialStyle(StrEnum):
    JOURNALISTIC = "journalistic"
    CURIOSITY = "curiosity"
    BOLD = "bold"
    HUMAN = "human"
    INVESTIGATIVE = "investigative"
    EXPLAINER = "explainer"


_DIRECTIONS = {
    EditorialStyle.JOURNALISTIC: "Lead with the key event, who was involved and what changed. Use neutral, precise language.",
    EditorialStyle.CURIOSITY: "Lead with a surprising detail or a specific question the material answers. Give the answer in the piece.",
    EditorialStyle.BOLD: "Open with the strongest supported point. Use short, direct sentences and active verbs. Avoid hype.",
    EditorialStyle.HUMAN: "Start with a person's experience or a concrete effect on daily life. Never infer emotions or invent anecdotes.",
    EditorialStyle.INVESTIGATIVE: "Examine evidence and documented discrepancies. Separate verified facts, attributed claims and open questions. Avoid insinuations.",
    EditorialStyle.EXPLAINER: "Explain what changed, how it works and why it matters in plain language. Define unfamiliar terms.",
}


def style_brief(style: EditorialStyle) -> str:
    return (
        f"Editorial style: {style.value}. {_DIRECTIONS[style]} "
        "Use only supported details. Preserve meaning, attribution, conditions and uncertainty. "
        "Never invent quotes or facts, exaggerate, or imply a conclusion the material cannot support."
    )
