"""
╔═══════════════════════════════════════════════════════════════════════════╗
║                    BEE AI USER DOCTYPE SETUP                             ║
║          Adds custom fields to Frappe User model for bee AI Widget       ║
╚═══════════════════════════════════════════════════════════════════════════╝

INSTALLATION METHODS:

Method 1: Run in Frappe Console
────────────────────────────────
1. Go to: Help > Toggle Developer Console
2. Paste this entire file
3. Run: migrate_bee_ai_user_fields()
4. Verify: User doctype now has 5 new fields

Method 2: Run via Bench CLI
────────────────────────────
$ bench execute bee_ai_user_doctype_setup.migrate_bee_ai_user_fields

Method 3: Place in migrations folder
──────────────────────────────────────
1. Copy to: frappe-bench/[app-name]/[app-name]/migrations/
2. Bench will auto-run on next migration
3. Check status with: bench migrate

FIELDS ADDED:

1. bee_ai_theme (Select)
   ├─ Default: "dark"
   ├─ Options: dark, light
   └─ Hidden: Yes

2. bee_ai_voice_input_enabled (Check)
   ├─ Default: 0 (disabled)
   ├─ Enables: Speech-to-text input
   └─ Hidden: Yes

3. bee_ai_voice_output_enabled (Check)
   ├─ Default: 1 (enabled)
   ├─ Enables: Text-to-speech output
   └─ Hidden: Yes

4. bee_ai_voice_language (Select)
   ├─ Default: "en-US"
   ├─ Options: 16 languages supported
   └─ Hidden: Yes

5. bee_ai_tts_voice (Select)
   ├─ Default: "alloy"
   ├─ Options: 6 OpenAI voices
   └─ Hidden: Yes

ROLLBACK:
─────────
If you need to remove these fields, run:
    rollback_bee_ai_user_fields()
"""

import frappe
from frappe.model.utils import getdate
from frappe.core.doctype.custom_field.custom_field import create_custom_fields


def migrate_bee_ai_user_fields():
    """
    Create custom fields for bee AI widget in User doctype.
    Safe to run multiple times - skips if fields already exist.
    """
    
    print("🐝 Starting bee AI User doctype migration...")
    
    # Get User doctype metadata
    user_meta = frappe.get_meta("User")
    existing_fields = [f.fieldname for f in user_meta.fields]
    
    # Define custom fields
    custom_fields = {
        "User": [
            {
                "fieldname": "bee_ai_theme",
                "label": "Bee AI Theme",
                "fieldtype": "Select",
                "options": "dark\nlight",
                "default": "dark",
                "hidden": 1,
                "insert_after": "last_ip",
                "description": "User's preferred theme for Bee AI Widget - dark or light mode"
            },
            {
                "fieldname": "bee_ai_voice_input_enabled",
                "label": "Bee AI Voice Input Enabled",
                "fieldtype": "Check",
                "default": 0,
                "hidden": 1,
                "insert_after": "bee_ai_theme",
                "description": "Enable voice input (speech-to-text) for Bee AI Widget"
            },
            {
                "fieldname": "bee_ai_voice_output_enabled",
                "label": "Bee AI Voice Output Enabled",
                "fieldtype": "Check",
                "default": 1,
                "hidden": 1,
                "insert_after": "bee_ai_voice_input_enabled",
                "description": "Enable text-to-speech output for Bee AI Widget responses"
            },
            {
                "fieldname": "bee_ai_voice_language",
                "label": "Bee AI Voice Language",
                "fieldtype": "Select",
                "options": "en-US\nhi-IN\nes-ES\nfr-FR\nde-DE\nit-IT\npt-BR\nzh-CN\nzh-TW\nja-JP\nko-KR\nru-RU\npl-PL\nnl-NL\ntr-TR\nvi-VN",
                "default": "en-US",
                "hidden": 1,
                "insert_after": "bee_ai_voice_output_enabled",
                "description": "Language code for voice input (e.g., en-US, hi-IN, es-ES, fr-FR)"
            },
            {
                "fieldname": "bee_ai_tts_voice",
                "label": "Bee AI TTS Voice",
                "fieldtype": "Select",
                "options": "alloy\necho\nfable\nonyx\nnova\nshimmer",
                "default": "alloy",
                "hidden": 1,
                "insert_after": "bee_ai_voice_language",
                "description": "Voice to use for text-to-speech (OpenAI voices: alloy, echo, fable, onyx, nova, shimmer)"
            }
        ]
    }
    
    # Create custom fields
    try:
        create_custom_fields(custom_fields, update=True)
        print("✅ Custom fields created successfully")
    except Exception as e:
        print(f"⚠️  Error creating custom fields: {str(e)}")
        raise
    
    # Clear cache
    frappe.clear_cache()
    
    # Verify fields were created
    user_meta = frappe.get_meta("User")
    new_fields = [f.fieldname for f in user_meta.fields]
    
    added_fields = [
        "bee_ai_theme",
        "bee_ai_voice_input_enabled",
        "bee_ai_voice_output_enabled",
        "bee_ai_voice_language",
        "bee_ai_tts_voice"
    ]
    
    verified = all(f in new_fields for f in added_fields)
    
    if verified:
        print("✅ All bee AI fields verified in User doctype")
        print(f"\n📋 Fields added:")
        for field in added_fields:
            print(f"   ✓ {field}")
        print("\n🎉 Migration completed successfully!")
        return {"status": "success", "fields_added": added_fields}
    else:
        missing = [f for f in added_fields if f not in new_fields]
        print(f"❌ Migration failed: Missing fields: {missing}")
        raise Exception(f"Failed to create fields: {missing}")


def rollback_bee_ai_user_fields():
    """
    Remove bee AI custom fields from User doctype.
    WARNING: This will delete the field definitions (data remains safe).
    """
    
    print("⚠️  Rolling back bee AI User doctype fields...")
    
    fields_to_remove = [
        "bee_ai_theme",
        "bee_ai_voice_input_enabled",
        "bee_ai_voice_output_enabled",
        "bee_ai_voice_language",
        "bee_ai_tts_voice"
    ]
    
    try:
        for field in fields_to_remove:
            # Find and delete the custom field
            custom_field = frappe.db.get_value(
                "Custom Field",
                {"dt": "User", "fieldname": field}
            )
            
            if custom_field:
                frappe.delete_doc("Custom Field", custom_field)
                print(f"   ✓ Removed {field}")
        
        frappe.clear_cache()
        print("✅ Rollback completed successfully")
        return {"status": "success", "fields_removed": fields_to_remove}
        
    except Exception as e:
        print(f"❌ Rollback failed: {str(e)}")
        raise


def get_bee_ai_user_settings(user=None):
    """
    Get bee AI settings for a user.
    
    Args:
        user: User email/name (defaults to current user)
    
    Returns:
        dict: User's bee AI preferences
    """
    
    if not user:
        user = frappe.session.user
    
    try:
        user_doc = frappe.get_doc("User", user)
        
        return {
            "user": user,
            "theme": user_doc.get("bee_ai_theme", "dark"),
            "voice_input_enabled": user_doc.get("bee_ai_voice_input_enabled", 0),
            "voice_output_enabled": user_doc.get("bee_ai_voice_output_enabled", 1),
            "voice_language": user_doc.get("bee_ai_voice_language", "en-US"),
            "tts_voice": user_doc.get("bee_ai_tts_voice", "alloy")
        }
    except Exception as e:
        print(f"Error retrieving settings: {str(e)}")
        return None


def update_bee_ai_user_settings(user=None, **kwargs):
    """
    Update bee AI settings for a user.
    
    Args:
        user: User email/name (defaults to current user)
        **kwargs: Settings to update
            - theme: "dark" or "light"
            - voice_input_enabled: 0 or 1
            - voice_output_enabled: 0 or 1
            - voice_language: "en-US", "hi-IN", etc.
            - tts_voice: "alloy", "echo", "fable", "onyx", "nova", "shimmer"
    
    Returns:
        dict: Updated settings
    """
    
    if not user:
        user = frappe.session.user
    
    try:
        user_doc = frappe.get_doc("User", user)
        
        # Map field names
        field_mapping = {
            "theme": "bee_ai_theme",
            "voice_input_enabled": "bee_ai_voice_input_enabled",
            "voice_output_enabled": "bee_ai_voice_output_enabled",
            "voice_language": "bee_ai_voice_language",
            "tts_voice": "bee_ai_tts_voice"
        }
        
        # Update fields
        for key, value in kwargs.items():
            if key in field_mapping:
                db_field = field_mapping[key]
                user_doc.set(db_field, value)
        
        user_doc.save()
        frappe.db.commit()
        
        print(f"✅ Settings updated for {user}")
        return get_bee_ai_user_settings(user)
        
    except Exception as e:
        print(f"❌ Error updating settings: {str(e)}")
        raise


# Run migration if executed directly
if __name__ == "__main__":
    migrate_bee_ai_user_fields()