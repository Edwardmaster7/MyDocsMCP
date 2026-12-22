import chromadb
import pytest
from src.retrieval.searcher import SemanticSearcher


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
