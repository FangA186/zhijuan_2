"""Select once at upload admission; jobs and stored bundles without a tag are legacy."""

import os
from .mineru.runner import VERSION


def configured_parser():
    value = os.getenv("ZHIJUAN_DOCUMENT_PARSER", "mineru")
    if value == "mineru":
        return VERSION
    if value == "legacy":
        return "legacy"
    raise ValueError("ZHIJUAN_DOCUMENT_PARSER 仅支持 mineru 或 legacy")


def bundle_parser(engine):
    if engine == VERSION:
        from .mineru.bundle import prepare_source_bundle
    elif engine == "legacy":
        from .source_bundle import prepare_source_bundle
    else:
        raise ValueError("来源解析器版本不可用")
    return prepare_source_bundle


def create_upload_with_parser(repository, snapshot, draft, job):
    snapshot["file_parser"] = job["file_parser"] = configured_parser()
    return repository.create_upload(snapshot, draft, job)
