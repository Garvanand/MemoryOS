"""
MemoryOS LLM Router.
Handles fallback and model selection based on task complexity.
"""
import os
import json
from loguru import logger
from anthropic import Anthropic
import requests

def extract_claims_claude(text: str) -> list:
    """
    Uses Claude 3 Opus for complex reading comprehension and claim extraction.
    "What discrete, checkable claims does this content make or discuss?"
    """
    logger.info("Routing to Claude-3-Opus for Claim Extraction")
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key or "mock" in api_key.lower():
        # Mock response for testing
        return ["Inflation is driven by supply chain constraints, not just monetary policy."]
        
    try:
        client = Anthropic(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        prompt = f"""
        Extract the core, checkable claims made or discussed in the following text.
        Return ONLY a JSON array of strings, where each string is a distinct claim.
        Focus on structural or philosophical beliefs, not trivial facts.
        
        Text:
        {text[:15000]} # Limit to 15k chars for MVP
        """
        response = client.messages.create(
            model="anthropic/claude-3-opus",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}]
        )
        # Parse JSON
        content = response.content[0].text.strip()
        if content.startswith("```json"):
            content = content[7:-3]
        return json.loads(content)
    except Exception as e:
        logger.error(f"Claude extraction failed: {e}")
        return []

def summarize_dom_groq(raw_text: str) -> str:
    """
    Uses LLaMA 3.3 70B via Groq for high-frequency, low-complexity DOM stripping.
    Strips out ads, navbars, and boilerplate, returning pure reading content.
    """
    logger.info("Routing to Groq (llama-3.3-70b) for DOM Content Extraction")
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or "mock" in api_key.lower():
        return raw_text[:2000] # Mock fallback
        
    try:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": "You are a content extractor. Read the raw HTML/DOM text and return ONLY the primary article/reading text, stripping all navbars, footers, and ads."},
                {"role": "user", "content": raw_text[:30000]} # Groq handles large contexts well
            ]
        }
        resp = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        return resp.json()['choices'][0]['message']['content'].strip()
    except Exception as e:
        logger.error(f"Groq DOM extraction failed: {e}")
        return raw_text[:5000] # Safe fallback
