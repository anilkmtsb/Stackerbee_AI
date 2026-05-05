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
from frappe.decorators import whitelist
import json
import os
from io import BytesIO
import base64
import requests

# Try to import OpenAI library (optional)
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    frappe.logger().warning("OpenAI library not installed. Text-to-speech will use browser API only.")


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
        
        return {
            "tts_enabled": user_doc.get("bee_ai_voice_output_enabled", 1),
            "tts_voice": user_doc.get("bee_ai_tts_voice", "alloy"),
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
def generate_tts_audio(text, voice="alloy", use_openai=False):
    """
    Generate text-to-speech audio.
    
    Args:
        text (str): Text to convert to speech (max 4096 chars)
        voice (str): Voice to use (alloy, echo, fable, onyx, nova, shimmer)
        use_openai (bool): Use OpenAI API if True, otherwise use browser API
    
    Returns:
        dict: Audio data and metadata
    """
    
    # Validate input
    if not text or len(text) == 0:
        return {"error": "Text is required"}
    
    if len(text) > 4096:
        return {"error": "Text exceeds maximum length (4096 characters)"}
    
    # Validate voice
    valid_voices = ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]
    if voice not in valid_voices:
        voice = "alloy"  # Default voice
    
    # If server-side TTS requested
    if use_openai and OPENAI_AVAILABLE:
        return _openai_tts(text, voice)
    
    # Otherwise return browser-compatible format
    return {
        "use_browser_api": True,
        "text": text,
        "voice": voice,
        "method": "Web Speech API",
        "notes": "Browser will generate audio in real-time"
    }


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


def _openai_tts(text, voice):
    """
    Generate TTS audio using OpenAI API.
    
    Args:
        text (str): Text to synthesize
        voice (str): Voice to use
    
    Returns:
        dict: Audio data in base64 format
    """
    
    try:
        # Get OpenAI API key
        api_key = frappe.conf.get("openai_api_key") or os.environ.get("OPENAI_API_KEY")
        
        if not api_key:
            return {
                "error": "OpenAI API key not configured",
                "use_browser_api": True,
                "text": text,
                "voice": voice
            }
        
        # Initialize OpenAI client
        client = OpenAI(api_key=api_key)
        
        # Call OpenAI TTS API
        response = client.audio.speech.create(
            model="tts-1",  # or "tts-1-hd" for higher quality
            voice=voice,
            input=text,
            response_format="mp3"
        )
        
        # Convert audio to base64
        audio_bytes = response.content
        audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
        
        return {
            "success": True,
            "audio": f"data:audio/mpeg;base64,{audio_base64}",
            "voice": voice,
            "text": text,
            "method": "OpenAI TTS API",
            "model": "tts-1"
        }
        
    except Exception as e:
        frappe.logger().error(f"OpenAI TTS error: {str(e)}")
        
        # Fallback to browser API
        return {
            "error": str(e),
            "use_browser_api": True,
            "text": text,
            "voice": voice,
            "method": "Fallback to Web Speech API"
        }


@whitelist()
def synthesize_with_fallback(text, voice="alloy"):
    """
    Attempt OpenAI TTS with automatic fallback to browser API.
    
    Args:
        text (str): Text to synthesize
        voice (str): Preferred voice
    
    Returns:
        dict: Audio data or browser API instructions
    """
    
    # Try OpenAI first
    if OPENAI_AVAILABLE:
        result = _openai_tts(text, voice)
        if result.get("success"):
            return result
    
    # Fallback to browser API
    return {
        "use_browser_api": True,
        "text": text,
        "voice": voice,
        "method": "Web Speech API (Browser-based)",
        "advantages": [
            "No server cost",
            "Real-time synthesis",
            "No API key needed",
            "Works offline"
        ]
    }


# Helper function to verify OpenAI configuration
@whitelist()
def verify_openai_config():
    """
    Verify OpenAI API is properly configured.
    
    Returns:
        dict: Configuration status
    """
    
    api_key = frappe.conf.get("openai_api_key") or os.environ.get("OPENAI_API_KEY")
    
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