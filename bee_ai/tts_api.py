"""
╔═══════════════════════════════════════════════════════════════════════════╗
║            BEE AI TEXT-TO-SPEECH API HANDLER                             ║
║      Support for OpenAI TTS API and Browser Web Speech API               ║
╚═══════════════════════════════════════════════════════════════════════════╝

SETUP INSTRUCTIONS:

1. OPENAI API KEY (for server-side TTS):
   ───────────────────────────────────────
   a. Get API key from: https://platform.openai.com/api-keys
   b. Add to site_config.json or environment variable:
      - "openai_api_key": "sk-xxx..."
      OR
      - export OPENAI_API_KEY="sk-xxx..."
   
   c. Install openai library:
      $ pip install openai

2. BROWSER SPEECH API (for client-side TTS):
   ──────────────────────────────────────────
   - Built into all modern browsers
   - No API key needed
   - Works in real-time
   - No server-side TTS cost

FEATURES:

✅ Two TTS implementations:
   ├─ OpenAI API (high quality, server-side)
   ├─ Web Speech API (instant, browser-based)
   └─ Automatic fallback if one fails

✅ Support for OpenAI voices:
   ├─ alloy (friendly, neutral)
   ├─ echo (professional, structured)
   ├─ fable (engaging, storytelling)
   ├─ onyx (deep, authoritative)
   ├─ nova (bright, energetic)
   └─ shimmer (warm, personable)

✅ Voice preferences stored per-user:
   ├─ Selected voice
   ├─ Speech rate
   ├─ Volume
   └─ Auto-play preference

✅ Audio playback controls:
   ├─ Play/Pause
   ├─ Stop
   ├─ Volume control
   └─ Speed control
"""

import frappe
from frappe import whitelist
import json
import os
from io import BytesIO
import base64
import requests

# The 'openai' library is optional as we now use 'requests' for maximum compatibility
OPENAI_AVAILABLE = True # We set this to True because we use requests to call the API directly


@whitelist()
def get_user_tts_settings(user=None):
    """
    Get text-to-speech settings for user.
    
    Returns:
        dict: TTS preferences
    """
    
    if not user:
        user = frappe.session.user
    
    try:
        user_doc = frappe.get_doc("User", user)
        settings = frappe.get_single("Bee AI Settings")
        
        # Default voice from settings if user hasn't set one
        voice = user_doc.get("bee_ai_tts_voice") or settings.get("default_tts_voice") or "alloy"
        
        return {
            "tts_enabled": user_doc.get("bee_ai_voice_output_enabled", 1),
            "tts_voice": voice,
            "voice_language": user_doc.get("bee_ai_voice_language", "en-US"),
            "use_openai": OPENAI_AVAILABLE,
            "available_voices": [
                {"id": "alloy", "label": "Alloy (Friendly)", "demo": "Hello there!"},
                {"id": "echo", "label": "Echo (Professional)", "demo": "Good day."},
                {"id": "fable", "label": "Fable (Engaging)", "demo": "Once upon a time..."},
                {"id": "onyx", "label": "Onyx (Deep)", "demo": "Greetings."},
                {"id": "nova", "label": "Nova (Bright)", "demo": "Hi there!"},
                {"id": "shimmer", "label": "Shimmer (Warm)", "demo": "Nice to meet you!"}
            ]
        }
    except Exception as e:
        frappe.logger().error(f"Error getting TTS settings: {str(e)}")
        return {
            "tts_enabled": False,
            "error": str(e)
        }


@whitelist()
def synthesize(text, voice=None):
    """
    Main TTS endpoint. Attempts OpenAI synthesis and falls back 
    to browser API instructions on failure.
    """
    if not text:
        return {"error": "Text is required"}
    
    # Get settings
    settings = frappe.get_single("Bee AI Settings")
    api_key = (
        settings.get("tts_openai_api_key") or 
        settings.get("chatbot_api_key") or 
        frappe.conf.get("openai_api_key")
    )
    
    # If no API key, return browser fallback immediately
    if not api_key:
        return {"use_browser_api": True}

    voice = voice or settings.get("default_tts_voice") or "alloy"
    model = settings.get("tts_model") or "tts-1"
    base_url = (settings.get("tts_base_url") or "https://api.openai.com/v1").rstrip('/')
    instructions = settings.get("tts_voice_instructions")

    try:
        payload = {
            "model": model, 
            "voice": voice, 
            "input": text[:4000], 
            "response_format": "mp3"
        }
        if instructions: payload["instructions"] = instructions

        response = requests.post(
            f"{base_url}/audio/speech",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            audio_base64 = base64.b64encode(response.content).decode('utf-8')
            return {
                "success": True, 
                "audio": f"data:audio/mpeg;base64,{audio_base64}",
                "model": model,
                "voice": voice
            }
        else:
            frappe.log_error(f"TTS Error {response.status_code}: {response.text}", "Bee AI TTS")
            return {"use_browser_api": True}
            
    except Exception as e:
        frappe.log_error(f"TTS Exception: {str(e)}", "Bee AI TTS")
        return {"use_browser_api": True}


@whitelist()
def save_user_tts_preference(voice="alloy"):
    """
    Save user's preferred TTS voice.
    
    Args:
        voice (str): Voice preference
    
    Returns:
        dict: Success status
    """
    
    valid_voices = ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]
    if voice not in valid_voices:
        return {"error": f"Invalid voice. Must be one of: {', '.join(valid_voices)}"}
    
    try:
        user = frappe.session.user
        user_doc = frappe.get_doc("User", user)
        user_doc.bee_ai_tts_voice = voice
        user_doc.save()
        frappe.db.commit()
        
        return {
            "success": True,
            "voice": voice,
            "message": f"TTS voice updated to {voice}"
        }
    except Exception as e:
        frappe.logger().error(f"Error saving TTS preference: {str(e)}")
        return {"error": str(e)}


@whitelist()
def toggle_tts(enabled=True):
    """
    Enable or disable text-to-speech for user.
    
    Args:
        enabled (bool): Enable or disable TTS
    
    Returns:
        dict: Updated status
    """
    
    try:
        user = frappe.session.user
        user_doc = frappe.get_doc("User", user)
        user_doc.bee_ai_voice_output_enabled = 1 if enabled else 0
        user_doc.save()
        frappe.db.commit()
        
        return {
            "success": True,
            "tts_enabled": enabled,
            "message": f"Text-to-speech {'enabled' if enabled else 'disabled'}"
        }
    except Exception as e:
        frappe.logger().error(f"Error toggling TTS: {str(e)}")
        return {"error": str(e)}


# Deprecated - use synthesize()
@whitelist()
def synthesize_with_fallback(text, voice="alloy"):
    return synthesize(text, voice)


# Helper function to verify OpenAI configuration
@whitelist()
def verify_openai_config():
    """
    Verify OpenAI API is properly configured.
    
    Returns:
        dict: Configuration status
    """
    
    settings = frappe.get_single("Bee AI Settings")
    api_key = (
        settings.get("tts_openai_api_key") or 
        settings.get("chatbot_api_key") or 
        frappe.conf.get("openai_api_key") or 
        os.environ.get("OPENAI_API_KEY")
    )
    
    return {
        "openai_available": OPENAI_AVAILABLE,
        "api_key_configured": bool(api_key),
        "recommendation": "OpenAI TTS" if OPENAI_AVAILABLE and api_key else "Browser Web Speech API"
    }


# Cleanup function for old audio files
@whitelist()
def cleanup_old_audio_cache():
    """
    Clean up old cached audio files.
    (Optional - for maintenance)
    """
    
    try:
        # This would clean up any stored audio files if you implement caching
        # For now, TTS is generated on-demand
        return {"status": "No cache to cleanup"}
    except Exception as e:
        return {"error": str(e)}