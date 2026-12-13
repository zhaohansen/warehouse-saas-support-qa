import threading
from types import SimpleNamespace

from rag_qa.core.vector_store import VectorStore, conf


def test_version_refill_reuses_embedding(monkeypatch):
    store = object.__new__(VectorStore)
    store._model_lock = threading.RLock()
    store.rerank_context = True
    monkeypatch.setattr(conf, "RECALL_CANDIDATES", 2)
    embeddings, limits = [], []
    store._query_vectors = lambda query: (embeddings.append(query), None)

    def recall(dense, sparse, limit, expr, mode):
        limits.append(limit)
        return [{"entity": {"text": str(i), "parent_content": str(i),
                            "version": "网页版" if i < 6 else "客户端 V2.4.5.0"}}
                for i in range(limit)]

    store._recall = recall
    docs = store.hybrid_search_with_rerank("库存", k=1, filters={"version": "客户端 V2.4.5.0"},
                                           retrieval_mode="hybrid")
    assert limits == [6, 12]
    assert embeddings == ["库存"]
    assert [doc.page_content for doc in docs] == ["6"]


def test_rank_fusion_tie_and_score_gate():
    store = object.__new__(VectorStore)
    store._model_lock = threading.RLock()
    store.rerank_context = True
    store.reranker = SimpleNamespace(predict=lambda *args, **kwargs: [0.75, 0.9, float("nan"), 0])
    docs = [SimpleNamespace(page_content=str(i), metadata={}) for i in range(4)]
    assert store.rerank_documents("q", docs) == [docs[1], docs[0]]
    assert store.rerank_documents("q", docs, fuse_recall=True) == docs[:2]
    assert docs[0].metadata["score"] == 0.75


def test_rerank_context_does_not_change_citation_text():
    store = object.__new__(VectorStore)
    store._model_lock = threading.RLock()
    observed = []

    def predict(pairs, **kwargs):
        observed.extend(pairs)
        return [0.88]

    store.reranker = SimpleNamespace(predict=predict)
    doc = SimpleNamespace(page_content="原始正文", metadata={
        "platform": "平台", "product": "产品", "doc_title": "标题", "section": "章节"})
    for enabled in (True, False):
        store.rerank_context = enabled
        assert store.rerank_documents("查询", [doc]) == [doc]
        assert doc.page_content == "原始正文"
    assert observed == [["查询", "平台 产品 标题 章节\n原始正文"], ["查询", "原始正文"]]
