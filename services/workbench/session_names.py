"""A shared display name for full sessions and lightweight history rows."""

# Older sessions kept the teacher's confirmed title in the settings or workflow.
# Extract just those strings for the index; never load paper contents to list names.
DISPLAY_NAME_SQL = """COALESCE(
    NULLIF(snapshot->>'display_title',''), NULLIF(title,'新建试卷'),
    NULLIF(btrim(snapshot #>> '{draft_setup,values,title}'),''),
    NULLIF(btrim(snapshot #>> '{known_values,title}'),''),
    NULLIF(btrim(snapshot #>> '{workflow,draft,title}'),''), title)"""


def apply_paper_name(state, name):
    if not isinstance(name, str) or not name.strip():
        return False
    name = name.strip()
    if state.get('display_title') == name:
        return False
    state['display_title'] = name
    return True
