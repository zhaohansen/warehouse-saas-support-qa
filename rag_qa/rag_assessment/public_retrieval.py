"""公开仓配题的检索对照。仅查询已有索引，不调用生成模型。"""
import json
from pathlib import Path

from rag_qa.core.vector_store import VectorStore
from rag_qa.rag_assessment.warehouse_runner import _doc_hit


def compare(store, cases, k=4):
    rows = []
    for case in cases:
        if not case.get("expected_docs"):
            continue
        row = {"id": case["id"], "expected": case["expected_docs"]}
        for mode in ("dense", "hybrid", "hybrid_rerank"):
            docs = store.hybrid_search_with_rerank(
                case["question"], k=k, filters=case.get("filters"), retrieval_mode=mode)
            titles = [doc.metadata["doc_title"] for doc in docs]
            row[mode] = {"titles": titles, "hit": _doc_hit(
                [{"title": title} for title in titles], row["expected"])}
        rows.append(row)
    return {"k": k, "total": len(rows), "hybrid_mode": store.hybrid_mode,
            "top1": {mode: sum(_doc_hit([{"title": t} for t in row[mode]["titles"][:1]],
                                        row["expected"]) for row in rows)
                     for mode in ("dense", "hybrid", "hybrid_rerank")},
            "hits": {mode: sum(row[mode]["hit"] for row in rows)
                     for mode in ("dense", "hybrid", "hybrid_rerank")}, "rows": rows}


if __name__ == "__main__":
    path = Path(__file__).with_name("warehouse_evaluate_data.json")
    store = VectorStore()
    try:
        print(json.dumps(compare(store, json.loads(path.read_text(encoding="utf8"))),
                         ensure_ascii=False, indent=2))
    finally:
        store.client.close()
