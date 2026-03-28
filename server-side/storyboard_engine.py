"""
Storyboard Generation Engine

Responsible for:
- Converting structured game data into visual storyboard prompts
- Returning array of prompts for client-side generation
"""
from dotenv import load_dotenv
import os

BASE_DIR = os.path.dirname(os.path.dirname(__file__))  
load_dotenv(os.path.join(BASE_DIR, ".env"))


import json
import re
import logging
from typing import List

from google import genai

import storyboard_config

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

USE_GEMINI = bool(GEMINI_API_KEY)

gemini_client = genai.Client(api_key=GEMINI_API_KEY) if USE_GEMINI else None


def extract_json_array(text: str) -> List[str]:
    """
    Extract the first JSON array found in a text response.
    Gemini may return additional text around the JSON.
    """
    match = re.search(r"\[[\s\S]*\]", text or "")
    if not match:
        raise ValueError("No JSON array found in Gemini response.")

    data = json.loads(match.group(0))
    if not isinstance(data, list):
        raise ValueError("Parsed JSON is not a list.")

    return [str(x) for x in data]


def generate_optimized_storyboard(
    json_path: str,
) -> List[str]:
    """
    Generate a 4-frame storyboard prompt array from structured game data.

    Returns:
        List of 4 prompts
    """
    with open(json_path, "r", encoding="utf-8") as f:
        game_data = json.load(f)

    goal_type = game_data.get("goal_type", "Rescue mission")
    character = game_data.get("character", "main character")
    background = game_data.get("background", "game level")
    obstacles = game_data.get("obstacles", "obstacles")
    target = game_data.get("target", "goal")

    scenario_steps = storyboard_config.GAME_SCENARIOS.get(
        goal_type,
        storyboard_config.GAME_SCENARIOS["Rescue mission"],
    )

    prompts: List[str] = []

    if USE_GEMINI and gemini_client is not None:
        system_prompt = f"""
You are a professional storyboard artist.

Return ONLY a JSON array with EXACTLY 4 image prompts.
No markdown. No explanations.

Rules:
- Replace [character] with: {character}
- Replace [target] with: {target}
- Replace [obstacles] with: {obstacles}
- Use this style consistently: {storyboard_config.BASE_STYLE}
- Setting: {background}
- All movement should be left-to-right
- Pure 2D side-view (no perspective)

Scenario steps:
{json.dumps(scenario_steps, ensure_ascii=False)}
"""
        try:
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=system_prompt,
            )
            prompts = extract_json_array(response.text)
        except Exception as exc:
            logger.warning("Gemini prompt generation failed, falling back: %s", exc)

    if not prompts:
        for step in scenario_steps:
            prompt = (
                step.replace("[character]", character)
                .replace("[target]", target)
                .replace("[obstacles]", obstacles)
            )
            prompt += f" Style: {storyboard_config.BASE_STYLE}. Setting: {background}. {storyboard_config.HARD_RULES}"
            prompts.append(prompt)

    prompts = prompts[:4]
    while len(prompts) < 4:
        prompts.append(prompts[-1] if prompts else "A game storyboard scene")

    return prompts
