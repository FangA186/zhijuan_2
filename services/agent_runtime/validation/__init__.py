"""Engine-neutral output contracts and pure validation utilities.

Moved from `services/hermes_adapter` so neither the active engine nor the shared
schema/peak checks depend on the legacy transport package. The old paths remain
importable as thin re-export shims.
"""