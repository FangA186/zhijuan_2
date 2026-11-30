"""Wire deterministic score derivation into the confirmation workflow."""
from copy import deepcopy

from .score_derivation import derive_section_scores


def scored_structure(structure):
    copy = deepcopy(structure)
    return copy, derive_section_scores(copy.get("sections") or [])


def record_derivation(workflow, draft, confirmed):
    derived = draft.get("score_derivation") or (
        derive_section_scores(draft.get("sections") or []) if confirmed else [])
    if derived:
        workflow["score_derivation"] = derived
    return derived
