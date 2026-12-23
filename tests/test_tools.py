import unicodedata

import chromadb
import pytest
from src.retrieval.searcher import SemanticSearcher


def nfc(text):
    return unicodedata.normalize("NFC", text)


def nfd(text):
    return unicodedata.normalize("NFD", text)


DISCIPLINE = "MOD4 - Avaliação e Observabilidade em LLMOps"
FILENAME = "Avaliação.pdf"

# (chunk text, Unicode form of the stored metadata, filename)
STORED = {
    "nfd_only": [("nfd chunk", nfd, FILENAME)],
    "mixed": [
        ("nfd chunk", nfd, FILENAME),
        ("nfc chunk", nfc, FILENAME),
        ("nfc other file", nfc, "extra.pdf"),
    ],
}


@pytest.fixture(params=STORED)
def stored(request, data_dirs):
    """An index written before the fix: a searcher plus the chunks of DISCIPLINE."""
    chunks = STORED[request.param]
    chroma = chromadb.PersistentClient(path=str(data_dirs / "chroma"))
    col = chroma.get_or_create_collection("fiap_pdfs")
    col.upsert(
        ids=[text for text, _, _ in chunks] + ["unrelated"],
        embeddings=[[0.1] * 384] * (len(chunks) + 1),
        documents=[text for text, _, _ in chunks] + ["unrelated"],
        metadatas=[
            {"filename": form(filename), "discipline": form(DISCIPLINE), "page": 1}
            for _, form, filename in chunks
        ]
        + [{"filename": "other.pdf", "discipline": "other", "page": 1}],
    )
    return SemanticSearcher(), chunks


@pytest.mark.asyncio
@pytest.mark.parametrize("form", [nfc, nfd])
async def test_search_matches_discipline_in_any_form(stored, form):
    searcher, chunks = stored

    results = await searcher.search("q", top_k=10, filter_discipline=form(DISCIPLINE))

    assert sorted(r["text"] for r in results) == sorted(text for text, _, _ in chunks)


@pytest.mark.asyncio
@pytest.mark.parametrize("form", [nfc, nfd])
async def test_list_documents_matches_discipline_in_any_form(stored, form):
    searcher, chunks = stored
    expected = sorted({f"{nfc(DISCIPLINE)}/{nfc(name)}" for _, _, name in chunks})

    filtered = await searcher.list_documents(form(DISCIPLINE))
    assert filtered.splitlines()[1:] == expected

    unfiltered = await searcher.list_documents()
    assert unfiltered.splitlines()[1:] == expected + ["other/other.pdf"]


@pytest.mark.asyncio
@pytest.mark.parametrize("form", [nfc, nfd])
async def test_cross_search_matches_discipline_in_any_form(stored, form):
    searcher, chunks = stored

    output = await searcher.cross_search("q", [form(DISCIPLINE)], 10)

    for text, _, _ in chunks:
        assert f"\n{text}\n" in output
    assert "unrelated" not in output


@pytest.fixture
def searcher(data_dirs):
    chroma = chromadb.PersistentClient(path=str(data_dirs / "chroma"))
    col = chroma.get_or_create_collection("fiap_pdfs")

    # Popula com alguns dados fakes para o teste de search
    col.upsert(
        ids=["fake_1", "fake_2"],
        embeddings=[[0.1] * 384, [0.2] * 384],
        documents=["RAG é Retrieval Augmented Generation", "LLMs são muito bons em RAG"],
        metadatas=[
            {"filename": "doc1.pdf", "discipline": "ai", "page": 1, "parent_id": "1"},
            {"filename": "doc2.pdf", "discipline": "ai", "page": 2, "parent_id": "2"},
        ],
    )
    return SemanticSearcher()


@pytest.mark.asyncio
async def test_semantic_search(searcher):
    results = await searcher.search("RAG e LLM", top_k=2)

    assert len(results) == 2
    assert "RAG é Retrieval Augmented Generation" in [r["text"] for r in results]
    assert "ai" in [r["metadata"]["discipline"] for r in results]


@pytest.mark.asyncio
async def test_list_documents_reads_every_page(searcher):
    # More chunks than one page (5000), with the last document only in the last page.
    total = 5001
    searcher.collection.upsert(
        ids=[f"big_{i}" for i in range(total)],
        embeddings=[[0.1] * 384] * total,
        documents=["x"] * total,
        metadatas=[
            {"filename": "last.pdf" if i == total - 1 else "big.pdf", "discipline": "big"}
            for i in range(total)
        ],
    )

    listed = (await searcher.list_documents()).splitlines()[1:]
    assert listed == ["ai/doc1.pdf", "ai/doc2.pdf", "big/big.pdf", "big/last.pdf"]
    assert (await searcher.list_documents("missing")) == "No documents indexed yet."
