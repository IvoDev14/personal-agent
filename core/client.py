"""Google GenAI client setup."""

import os

from dotenv import load_dotenv
from google import genai

load_dotenv()


def get_client() -> genai.Client:
    """Initializes and returns the Google GenAI client."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

    if not api_key:
        print("Warning: Neither GEMINI_API_KEY nor GOOGLE_API_KEY found in environment variables.")
        return genai.Client()

    return genai.Client(api_key=api_key)
