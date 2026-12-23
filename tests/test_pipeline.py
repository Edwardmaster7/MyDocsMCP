import threading
import unicodedata

import fitz
import pytest
from src.ingestion.pipeline import IngestionPipeline


@pytest.fixture
def pipeline(data_dirs):
    return IngestionPipeline()


@pytest.fixture
def sample_pdf(data_dirs):
    pdf_path = data_dirs / "pdfs" / "test_module" / "test.pdf"
    pdf_path.parent.mkdir(parents=True)

    doc = fitz.open()
    doc.new_page().insert_text((50, 50), "Conteúdo valioso para o RAG. " * 50)
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


def test_pipeline_ingestion(pipeline, sample_pdf):
    assert pipeline.ingest() == {"new": 1, "skipped": 0, "errors": 0}

    # Rodar de novo deve dar skip
    assert pipeline.ingest() == {"new": 0, "skipped": 1, "errors": 0}


def test_ingest_from_another_thread(pipeline, sample_pdf):
    # The server creates the pipeline in the main thread and ingests in a background one.
    results = []
    thread = threading.Thread(target=lambda: results.append(pipeline.ingest()))
    thread.start()
    thread.join()

    assert results == [{"new": 1, "skipped": 0, "errors": 0}]


def test_ingest_from_nfd_folder_stores_discipline_in_nfc(pipeline, sample_pdf):
    name = "MOD4 - Avaliação e Observabilidade em LLMOps"
    nfc, nfd = (unicodedata.normalize(form, name) for form in ("NFC", "NFD"))
    assert nfc != nfd
    folder = sample_pdf.parent.rename(sample_pdf.parent.with_name(nfd))
    assert next(folder.parent.iterdir()).name == nfd  # the disk really holds NFD

    assert pipeline.ingest() == {"new": 1, "skipped": 0, "errors": 0}

    metadatas = pipeline.collection.get(include=["metadatas"])["metadatas"]
    assert {meta["discipline"] for meta in metadatas} == {nfc}
