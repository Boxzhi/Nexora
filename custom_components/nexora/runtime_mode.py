"""Explicit migration boundary: new installs default to independent mode."""
def independent_enabled(entry):
    # Existing installations retain their selected compatibility route
    # until source/binding import and explicit cutover. New entries need no YAML.
    return entry.options.get("independent_native",getattr(entry,"data",{}).get("independent_native_default",False)) is True
