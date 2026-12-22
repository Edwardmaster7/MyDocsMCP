import pytest
import os
import tempfile
import fitz
from pathlib import Path
from unittest.mock import MagicMock
from src.ingestion.pipeline import IngestionPipeline

@pytest.fixture
def mock_pipeline(monkeypatch):
    # Mock Chroma e Env vars
    temp_dir = tempfile.mkdtemp()
    monkeypatch.setenv("PDF_DIR", temp_dir)
    monkeypatch.setenv("CHROMA_DIR", temp_dir)
    
    pipeline = IngestionPipeline()
    # Mocking os componentes pesados para evitar instanciar embeddings no teste
    def mock_embed(texts):
        return [[0.1] * 384] * len(texts)
    pipeline.embedder.embed = MagicMock(side_effect=mock_embed)
    return pipeline, temp_dir

def test_pipeline_ingestion(mock_pipeline):
    pipeline, temp_dir = mock_pipeline
    
    # Criar um PDF temporário
    pdf_path = Path(temp_dir) / "test_module" / "test.pdf"
    pdf_path.parent.mkdir(parents=True)
    
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Conteúdo valioso para o RAG. " * 50)
    doc.save(str(pdf_path))
    doc.close()
    
    # Rodar ingestão
    result = pipeline.ingest()
    
    assert result["new"] == 1
    assert result["skipped"] == 0
    assert result["errors"] == 0
    
    # Tentar rodar de novo (deve dar skip)
    result_skip = pipeline.ingest()
    assert result_skip["new"] == 0
    assert result_skip["skipped"] == 1
    
    # Limpar
    os.remove(pdf_path)

def test_ingest_from_another_thread(monkeypatch, tmp_path):
    # The server creates the pipeline in the main thread and ingests in a background one.
    import threading
    import src.ingestion.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "PDF_DIR", str(tmp_path / "pdfs"))
    monkeypatch.setattr(pipeline_module, "CHROMA_DIR", str(tmp_path / "chroma"))
    monkeypatch.setattr(pipeline_module, "METADATA_DIR", str(tmp_path / "metadata"))
    embedder = MagicMock()
    embedder.embed.side_effect = lambda texts: [[0.1] * 384] * len(texts)
    monkeypatch.setattr(pipeline_module, "LocalEmbedder", lambda: embedder)
    pipeline = pipeline_module.IngestionPipeline()

    pdf_path = tmp_path / "pdfs" / "test_module" / "test.pdf"
    pdf_path.parent.mkdir(parents=True)
    doc = fitz.open()
    doc.new_page().insert_text((50, 50), "Conteúdo para o RAG.")
    doc.save(str(pdf_path))
    doc.close()

    results = []
    thread = threading.Thread(target=lambda: results.append(pipeline.ingest()))
    thread.start()
    thread.join()

    assert results == [{"new": 1, "skipped": 0, "errors": 0}]
