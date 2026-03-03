from __future__ import annotations

from video_gen.intake import build_social_research_questions, missing_required_brand_intake_fields


def test_missing_required_brand_intake_fields_detects_empty_values() -> None:
    missing = missing_required_brand_intake_fields(
        {
            "brand_summary": "",
            "target_audience": "founders",
            "primary_goal": "",
            "tone_profile": [],
            "differentiators": ["faster setup"],
            "constraints": "",
        }
    )
    assert missing == ["brand_summary", "primary_goal", "tone_profile", "constraints"]


def test_build_social_research_questions_is_deterministic() -> None:
    answers = {
        "brand_name": "Acme",
        "target_audience": "busy creators",
        "primary_goal": "more signups",
        "tone_profile": ["sharp"],
        "differentiators": ["1-click editing"],
        "constraints": ["avoid fear-based claims", "no fake scarcity"],
    }

    questions = build_social_research_questions(answers)

    assert len(questions) == 6
    assert questions[0].startswith("Which short-form platforms currently give Acme")
    assert "1-click editing" in questions[2]
    assert "avoid fear-based claims" in questions[4]
