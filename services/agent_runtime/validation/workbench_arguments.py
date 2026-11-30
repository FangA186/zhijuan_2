"""Narrow command-envelope normalization without inventing business values."""
import json

_FLAGS = {"confirm_template", "authorize_generation", "retry_render"}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate command argument key")
        result[key] = value
    return result


def decode_workbench_arguments(text, operation):
    decoder = json.JSONDecoder(object_pairs_hook=_unique_object)
    try:
        arguments = decoder.decode(text)
    except json.JSONDecodeError as error:
        if operation != "advance_workflow" or error.msg != "Extra data":
            raise
        # A complete changes object was closed before the three workflow flags.
        prefix, end = decoder.raw_decode(text.lstrip())
        suffix = text.lstrip()[end:].lstrip()
        if (not isinstance(prefix, dict) or "changes" not in prefix
                or set(prefix) - {"changes", "english_config"} or not suffix.startswith(",")):
            raise error
        flags = decoder.decode("{" + suffix[1:])
        if (not isinstance(flags, dict) or set(flags) != _FLAGS
                or any(type(value) is not bool for value in flags.values())):
            raise error
        arguments = {**prefix, **flags}
    if not isinstance(arguments, dict):
        raise ValueError("Workbench arguments must be an object")
    if operation == "advance_workflow" and "english_config" in arguments:
        changes = arguments.get("changes")
        if (not isinstance(changes, dict) or "english_config" in changes
                or not isinstance(arguments["english_config"], dict)):
            raise ValueError("Ambiguous English configuration")
        arguments = {**arguments, "changes": {**changes, "english_config": arguments["english_config"]}}
        arguments.pop("english_config")
    return arguments