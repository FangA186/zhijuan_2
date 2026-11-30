"""Isolate pre-template generation unit tests from the production template store."""
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def offline_template_context():
    with patch("services.exam.question_generation.frozen_template_context", return_value={"structure": {"sections": []}}), \
         patch("services.exam.question_generation.validate_generation_slot"), \
         patch("services.exam.question_generation.reference_text_for_originality",
               return_value=["唯一参考卷原题内容，与当前离线候选文本不同。"]):
        yield
