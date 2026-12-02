"""Explicit migration boundary: new installs default to independent mode."""
def independent_enabled(entry):
    # Existing installations retain their selected compatibility route
    # until source/binding import and explicit cutover. New entries need no YAML.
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
