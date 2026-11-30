"""Bounded source segmentation and deterministic merge for v2 parsing."""
from __future__ import annotations

import copy
import json
import os


class ParseFailure(ValueError):
    pass


def _empty(value):
    return value is None or value == "" or value == [] or value == {}


def source_chunks(segments, limit=None):
    limit = limit or int(os.getenv("ZHIJUAN_TEMPLATE_PARSER_INPUT_CHAR_LIMIT", "4000"))
    if limit < 1200:
        raise ParseFailure("template_parser input limit is too small for safe chunking")
    chunks, current, size = [], [], 0
    for segment in segments:
        cost = len(json.dumps(segment, ensure_ascii=False)) + 64
        if cost > limit:
            # ponytail: one source segment over the input cap fails closed; split with part IDs if source segments ever exceed the current 600-character extractor groups.
            raise ParseFailure(f"source segment {segment['source_id']} exceeds parser input limit")
        if current and size + cost > limit:
            chunks.append(current)
            current, size = [], 0
        current.append(segment)
        size += cost
    if current:
        chunks.append(current)
    return chunks


def _merge_items(target, incoming, key="id"):
    by_id = {item[key]: item for item in target}
    for item in incoming:
        item = copy.deepcopy(item)
        current = by_id.get(item[key])
        if current is None:
            target.append(item)
            by_id[item[key]] = item
        else:
            for field in ("blocks", "questions", "materials", "children", "options"):
                if field in item:
                    existing = current.setdefault(field, [])
                    _merge_items(existing, item[field], key="id")
            for field in ("source_ids", "material_ids"):
                if field in item:
                    current[field] = list(dict.fromkeys(current.get(field, []) + item[field]))
            for field, value in item.items():
                if field in {"blocks", "questions", "materials", "children", "options", "source_ids", "material_ids"}:
                    continue
                prior = current.get(field)
                if _empty(prior):
                    if not _empty(value):
                        current[field] = value
                elif not _empty(value) and value != prior:
                    raise ParseFailure(f"conflicting {field} for node {item[key]}")
    return target


def _merge_document_header(target, incoming):
    if target["id"] != incoming["id"]:
        raise ParseFailure("template parser chunks disagree on document id")
    for field in ("title", "duration_minutes", "total_score_x100"):
        current, value = target[field], incoming[field]
        if current is None or current == "":
            target[field] = value
        elif value is not None and value != "" and value != current:
            raise ParseFailure(f"conflicting document {field}")
    _merge_items(target["blocks"], incoming["blocks"])
    target["source_ids"] = list(dict.fromkeys(target["source_ids"] + incoming["source_ids"]))


def merge_results(results):
    if not results:
        raise ParseFailure("Hermes returned no parse chunks")
    merged = copy.deepcopy(results[0])
    document = merged["document"]
    for partial in results[1:]:
        other = partial["document"]
        for field in ("schema_version", "template_id", "source_kind"):
            if document[field] != other[field]:
                raise ParseFailure(f"template parser chunks disagree on {field}")
        _merge_document_header(document["document"], other["document"])
        _merge_items(document["sections"], other["sections"])
        _merge_items(document["unresolved"], other["unresolved"])
        _merge_items(document["source_handling"], other["source_handling"], key="source_id")
        _merge_items(document["assets"], other["assets"], key="id")
        _merge_items(merged["answers"], partial["answers"], key="question_id")
        _merge_items(merged["unclassified"], partial["unclassified"], key="source_id")
    return merged
