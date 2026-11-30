import importlib.util
from unittest.mock import patch
import pytest
spec=importlib.util.spec_from_file_location('before','acceptance-runs/local-font-config-20261114/source_fonts.before.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with patch('services.template_documents.source_conversion.font_environment',m.font_environment), patch('services.template_documents.source_fonts.font_environment',m.font_environment), patch('services.draft_first.layout_versions.RENDERER_VERSION','draft-containers-20261114.3'):
 raise SystemExit(pytest.main(['-q','tests/test_draft_exact_fonts.py','tests/test_template_document_boundaries.py','tests/test_template_container_runtime.py']))
