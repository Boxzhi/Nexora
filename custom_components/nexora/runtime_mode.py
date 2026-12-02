"""Settings for the single Native runtime.

Existing Beta.2 entries may contain obsolete mode markers. They are inert:
neither setup nor option flow uses them to select a runtime.
"""
LEGACY_SWITCHES=frozenset(("native_lights","native_appliances","native_utilities","native_home"))
BASIC_KEYS=("fallback_agent","primary_label","secondary_label","secondary")

def native_options(options):
    """Retain explicit option-save behavior; never rewrite options at setup."""
    return {k:v for k,v in options.items() if k not in LEGACY_SWITCHES}

def effective_settings(entry):
    settings=dict(entry.data)
    settings.update({k:entry.options[k] for k in BASIC_KEYS if k in entry.options})
    return settings

def validate_setup_settings(settings,entry_id):
    """Reject invalid current configuration rather than testing old cutover flags."""
    fallback=settings.get("fallback_agent")
    primary=settings.get("primary_label")
    if (type(fallback) is not str or not fallback.strip() or fallback==entry_id
            or type(primary) is not str or not primary.strip()):
        raise ValueError("Invalid required Nexora settings")
    for key in BASIC_KEYS[1:]:
        value=settings.get(key,"")
        if type(value) is not str or len(value)>40:
            raise ValueError("Invalid account label")
    return settings
