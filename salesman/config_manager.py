"""
Unified Configuration Manager for BoiPoka AI Platform
Handles AI Model settings (Google Gemini Flash, Ollama, Heuristic Engine)
and Recommendation Graph preferences with persistent config.json storage.
"""

import os
import json
import requests
from typing import Dict, Any, Optional

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

DEFAULT_CONFIG: Dict[str, Any] = {
    "gemini_api_key": "",
    "gemini_model": "gemini-1.5-flash",
    "enable_gemini": True,
    "enable_local_ollama": False,
    "ollama_model": "qwen2.5:3b",
    "ollama_url": "http://localhost:11434",
    "enable_book_graph": True,
    "recommendation_limit": 3
}

def load_config() -> Dict[str, Any]:
    """Loads configuration from config.json with fallback to defaults and env vars."""
    config = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    config.update(loaded)
        except Exception as e:
            print(f"[ConfigManager] Error reading config.json: {e}")

    # Fallback to environment variables if not set in config
    env_gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not config.get("gemini_api_key") and env_gemini_key:
        config["gemini_api_key"] = env_gemini_key

    return config

def save_config(new_config: Dict[str, Any]) -> bool:
    """Saves updated configuration to config.json."""
    try:
        current = load_config()
        # Merge
        for k, v in new_config.items():
            if k in DEFAULT_CONFIG or k in current:
                current[k] = v

        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[ConfigManager] Error saving config.json: {e}")
        return False

def get_masked_config() -> Dict[str, Any]:
    """Returns configuration safe for client-side display (masks sensitive API key)."""
    cfg = load_config()
    raw_key = cfg.get("gemini_api_key", "").strip()
    if raw_key:
        if len(raw_key) > 8:
            masked = raw_key[:4] + "..." + raw_key[-4:]
        else:
            masked = "***"
        cfg["gemini_api_key_masked"] = masked
        cfg["has_gemini_key"] = True
    else:
        cfg["gemini_api_key_masked"] = ""
        cfg["has_gemini_key"] = False

    # Do not return full raw key in public masked view
    cfg["gemini_api_key"] = ""
    return cfg

def get_gemini_api_key() -> str:
    """Returns the raw Gemini API key if configured, else empty string."""
    cfg = load_config()
    return cfg.get("gemini_api_key", "").strip()

def get_active_model() -> str:
    """Returns the configured Gemini model."""
    cfg = load_config()
    return cfg.get("gemini_model", "gemini-1.5-flash").strip()

def is_gemini_enabled() -> bool:
    """Checks whether Gemini Cloud AI is enabled and has a valid key."""
    cfg = load_config()
    return bool(cfg.get("enable_gemini") and cfg.get("gemini_api_key", "").strip())

def is_ollama_enabled() -> bool:
    """Checks whether local Ollama execution is enabled."""
    cfg = load_config()
    return bool(cfg.get("enable_local_ollama"))

def is_book_graph_enabled() -> bool:
    """Checks whether Book-to-Book Graph collaborative recommendations are enabled."""
    cfg = load_config()
    return bool(cfg.get("enable_book_graph", True))

def test_gemini_connection(api_key: Optional[str] = None, model: Optional[str] = None) -> Dict[str, Any]:
    """
    Tests Google Gemini API connectivity with a lightweight ping.
    Returns status and friendly Bengali message.
    """
    key = (api_key or get_gemini_api_key()).strip()
    if not key:
        return {"success": False, "message": "কোনো API Key প্রদান করা হয়নি। Google AI Studio থেকে ফ্রি কী সংগ্রহ করুন।"}

    model_name = (model or get_active_model() or "gemini-1.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"

    payload = {
        "contents": [
            {"role": "user", "parts": [{"text": "Hello, respond with 'OK'"}]}
        ],
        "generationConfig": {
            "maxOutputTokens": 5,
            "temperature": 0.1
        }
    }

    try:
        r = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=8)
        if r.status_code == 200:
            return {
                "success": True,
                "model": model_name,
                "message": f"সংযোগ সফল! {model_name} মডেল সম্পূর্ণ সক্রিয় ও প্রস্তুত।"
            }
        else:
            err_data = {}
            try:
                err_data = r.json()
            except Exception:
                pass
            msg = err_data.get("error", {}).get("message", f"HTTP {r.status_code}")
            return {
                "success": False,
                "model": model_name,
                "message": f"Gemini API ত্রুটি ({r.status_code}): {msg}"
            }
    except requests.exceptions.Timeout:
        return {"success": False, "message": "টাইমআউট: ৮ সেকেন্ডের মধ্যে Gemini সার্ভার সাড়া দেয়নি।"}
    except Exception as e:
        return {"success": False, "message": f"সংযোগ স্থাপন করা যায়নি: {str(e)}"}
