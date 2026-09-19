"""
Basic AI Processor Script — Job Scrapper Backend
================================================
Takes text input (job description, HTML, or prompt) and gets structured output from an AI model.

Supported Providers / Environment Variables in .env:
- OPENROUTER_API_KEY (OpenRouter API)
- GEMINI_API_KEY     (Google Gemini API)
- OPENAI_API_KEY     (OpenAI API)
- LLM_API_KEY        (Generic API key set in .env)

Usage:
------
1. Direct prompt via command line:
   python ai_processor.py "Extract job title, company, and location from: Seeking Senior Accountant at Acme Corp in London."

2. Interactive mode (prompts you for input):
   python ai_processor.py
"""

import os
import sys
import json
import httpx
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from backend/.env or root .env
_BACKEND_DIR = Path(__file__).resolve().parent
_ROOT_DIR = _BACKEND_DIR.parent
load_dotenv(_BACKEND_DIR / ".env")
load_dotenv(_ROOT_DIR / ".env")


def call_gemini_api(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> str:
    """Call Google Gemini REST API directly via httpx."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ]
    }
    headers = {"Content-Type": "application/json"}
    
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "")
            return json.dumps(data, indent=2)
    except httpx.HTTPStatusError as err:
        return f"[Error] Gemini API returned HTTP {err.response.status_code}: {err.response.text}"
    except Exception as err:
        return f"[Error] Gemini API call failed: {err}"


def call_openai_compatible_api(
    prompt: str,
    api_key: str,
    base_url: str = "https://api.openai.com/v1",
    model: str = "gpt-4o-mini"
) -> str:
    """Call OpenAI / OpenRouter chat completions API via httpx."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an expert job description parser and structured data extractor."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            choices = data.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
            return json.dumps(data, indent=2)
    except httpx.HTTPStatusError as err:
        return f"[Error] AI API returned HTTP {err.response.status_code}: {err.response.text}"
    except Exception as err:
        return f"[Error] AI API call failed: {err}"


SEED_OPENROUTER_KEY = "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"


def process_with_ai(input_text: str) -> str:
    """Detects available API key and sends the prompt to the AI model."""
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    generic_key = os.getenv("LLM_API_KEY")
    provider = os.getenv("LLM_PROVIDER", "").lower()

    # 1. Check OpenRouter
    if openrouter_key or (provider == "openrouter" and generic_key):
        key = openrouter_key or generic_key
        model = os.getenv("LLM_MODEL", "google/gemini-2.5-flash:free")
        print(f"[*] Using OpenRouter API (model: {model})...")
        return call_openai_compatible_api(
            prompt=input_text,
            api_key=key,
            base_url="https://openrouter.ai/api/v1",
            model=model
        )

    # 2. Check Gemini
    elif gemini_key or (provider == "gemini" and generic_key):
        key = gemini_key or generic_key
        print("[*] Using Google Gemini API...")
        return call_gemini_api(input_text, key)

    # 3. Check OpenAI
    elif openai_key or (provider == "openai" and generic_key):
        key = openai_key or generic_key
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        print(f"[*] Using OpenAI API (model: {model})...")
        return call_openai_compatible_api(
            prompt=input_text,
            api_key=key,
            base_url="https://api.openai.com/v1",
            model=model
        )

    # 4. Fallback to seed OpenRouter key from codebase
    elif SEED_OPENROUTER_KEY:
        free_models = [
            "openrouter/auto",
            "google/gemini-2.0-flash-lite-preview-02-05:free",
            "qwen/qwen-2.5-coder-32b-instruct:free",
            "mistralai/mistral-small-24b-instruct-2501:free",
            "deepseek/deepseek-r1:free"
        ]
        user_model = os.getenv("LLM_MODEL")
        models_to_try = [user_model] if user_model else free_models
        
        for m in models_to_try:
            print(f"[*] Trying OpenRouter API (model: {m})...")
            res = call_openai_compatible_api(
                prompt=input_text,
                api_key=SEED_OPENROUTER_KEY,
                base_url="https://openrouter.ai/api/v1",
                model=m
            )
            if res and not res.startswith("[Error] AI API returned HTTP 404"):
                return res
        return res

    # 5. Fallback if no API key found
    else:
        return (
            "[!] No API Key found in environment variables or .env file!\n\n"
            "To use this AI script, please add one of the following to your .env file:\n"
            "  OPENROUTER_API_KEY=your_openrouter_key_here\n"
            "  GEMINI_API_KEY=your_gemini_key_here\n"
            "  OPENAI_API_KEY=your_openai_key_here\n\n"
            "Input received:\n" + input_text
        )


def main():
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")

    print("=" * 60)
    print("      JOB SCRAPPER - BASIC AI INPUT -> OUTPUT PROCESSOR    ")
    print("=" * 60)

    # Get input from command line argument or prompt user
    if len(sys.argv) > 1:
        user_input = " ".join(sys.argv[1:])
    else:
        print("\nEnter your text input (press Enter to run sample prompt):")
        user_input = input("> ").strip()
        if not user_input:
            user_input = (
                "Extract structured details (Job Title, Company, Location, Salary, Employment Type) "
                "from this text:\n"
                "'Senior Accounting Manager needed at Acme Corp in London, UK. Salary: £80,000/yr. Full-time.'"
            )
            print(f"\n[Running Sample Input]:\n{user_input}\n")

    print("Processing with AI Model...\n" + "-" * 60)
    output = process_with_ai(user_input)
    print("\n" + "=" * 60)
    print("                     AI OUTPUT                         ")
    print("=" * 60)
    print(output)
    print("=" * 60)


if __name__ == "__main__":
    main()
