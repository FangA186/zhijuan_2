"""Preserve validation patterns throughout the semantic proposal strict schema."""


def preserve_patterns(original, final):
    if isinstance(original, dict) and isinstance(final, dict):
        if 'pattern' in original: final['pattern'] = original['pattern']
        for key in original.keys() & final.keys(): preserve_patterns(original[key], final[key])
    elif isinstance(original, list) and isinstance(final, list):
        for left, right in zip(original, final): preserve_patterns(left, right)
