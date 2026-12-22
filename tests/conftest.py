import os
import tempfile
from unittest.mock import MagicMock

import pytest

# src.config reads these once, at import time, so they must be set before any test
# module imports src. Otherwise the tests would run against the real index in ./data.
_session_dir = tempfile.TemporaryDirectory(prefix="mydocsmcp-tests-")
for _name in ("PDF_DIR", "CHROMA_DIR", "METADATA_DIR"):
    os.environ[_name] = os.path.join(_session_dir.name, _name.lower())


@pytest.fixture
def data_dirs(monkeypatch, tmp_path):
    """Gives each test its own empty data folders and a fake embedder."""
    import src.ingestion.pipeline as pipeline_module
    import src.retrieval.searcher as searcher_module

    monkeypatch.setattr(pipeline_module, "PDF_DIR", str(tmp_path / "pdfs"))
    monkeypatch.setattr(pipeline_module, "METADATA_DIR", str(tmp_path / "metadata"))

    embedder = MagicMock()
    embedder.embed.side_effect = lambda texts: [[0.1] * 384 for _ in texts]
    for module in (pipeline_module, searcher_module):
        monkeypatch.setattr(module, "CHROMA_DIR", str(tmp_path / "chroma"))
        monkeypatch.setattr(module, "LocalEmbedder", lambda: embedder)

    return tmp_path
