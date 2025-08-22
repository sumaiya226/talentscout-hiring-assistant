from __future__ import annotations
import os
import requests
from dataclasses import dataclass
from dotenv import load_dotenv
from typing import Any

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    raw: Any = None

class LLM:
    """Ollama-only wrapper. Returns LLMResponse.text with either the reply or a short error message."""

    def __init__(self):
        self.provider = "ollama"
        self.model = OLLAMA_MODEL
        self.base = OLLAMA_BASE_URL.rstrip("/")

    def chat(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """
        Calls Ollama's /api/chat endpoint. Times out quickly if Ollama isn't available.
        Returns LLMResponse with text set to the assistant reply or an error string starting with ⚠️.
        """
        payload = {
            "model": OLLAMA_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {
                "temperature": 0.2,
                "num_predict": 200   # ⬅️ cap response length (~200 tokens)
            },
            "stream": False
        }


        url = f"{self.base}/api/chat"
        try:
            r = requests.post(url, json=payload, timeout=300)  # quick timeout to fail fast
            r.raise_for_status()
            data = r.json()

            # Ollama usually returns: {"message": {"role":"assistant","content":"..."}}
            # Be defensive about structure:
            text = ""
            if isinstance(data, dict):
                if "message" in data and isinstance(data["message"], dict):
                    text = data["message"].get("content", "") or ""
                elif "output" in data and isinstance(data["output"], list):
                    # some endpoints return list of outputs
                    # join strings if present
                    parts = []
                    for item in data["output"]:
                        if isinstance(item, dict) and "content" in item:
                            parts.append(item["content"])
                        elif isinstance(item, str):
                            parts.append(item)
                    text = "\n".join(parts).strip()
                else:
                    # Fallback: find first string value
                    for v in data.values():
                        if isinstance(v, str) and v.strip():
                            text = v.strip()
                            break

            text = (text or "").strip()
            if not text:
                return LLMResponse(text="⚠️ Ollama responded but returned empty content.", provider=self.provider, model=self.model, raw=data)

            return LLMResponse(text=text, provider=self.provider, model=self.model, raw=data)

        except requests.exceptions.RequestException as e:
            # Clear, short error so UI can show it
            return LLMResponse(text=f"⚠️ Ollama error: {str(e)}", provider="none", model="none", raw=str(e))
        except Exception as e:
            return LLMResponse(text=f"⚠️ Ollama unexpected error: {str(e)}", provider="none", model="none", raw=str(e))
