"""Read the Alpha.9 cutover marker; Beta has no compatibility runtime."""
def independent_enabled(entry):
    # Explicit False overrides the new-install default. Missing or malformed
    # markers require migration on Alpha.9, never automatic cutover on Beta.
    return entry.options.get("independent_native",getattr(entry,"data",{}).get("independent_native_default",False)) is True

LEGACY_SWITCHES=frozenset(("native_lights","native_appliances","native_utilities","native_home"))
BASIC_KEYS=("fallback_agent","primary_label","secondary_label","secondary")

def native_options(options):
    """Keep all unrelated options and the one-way migration marker."""
    return {k:v for k,v in options.items() if k not in LEGACY_SWITCHES}

def effective_settings(entry):
    settings=dict(entry.data)
    if independent_enabled(entry):
        settings.update({k:entry.options[k] for k in BASIC_KEYS if k in entry.options})
    return settings
