"""Run one local benchmark at a time. No text generation or training."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODES = ("dense", "hybrid", "hybrid_rerank")


def measure(rows, mode):
    if not rows:
        raise ValueError("empty benchmark")
    ranks = [next((i for i, title in enumerate(row[mode]["titles"], 1)
                   if title in row["expected"]), 0) for row in rows]
    return dict(top1=ranks.count(1), hits=sum(bool(r) for r in ranks),
                mrr=round(sum(1/r for r in ranks if r) / len(rows), 4),
                misses=[row["id"] for row, r in zip(rows, ranks) if not r])


def retrieval(context=False):
    from rag_qa.core.vector_store import VectorStore
    from .public_retrieval import compare

    cases = json.loads((HERE / "holdout.json").read_text(encoding="utf8"))
    dev = json.loads((HERE / "warehouse_evaluate_data.json").read_text(encoding="utf8"))
    queries = {item["question"].strip() for item in cases}
    if len(queries) != len(cases) or queries.intersection(item["question"].strip() for item in dev):
        raise ValueError("duplicate question")
    store = VectorStore(rerank_context=context)
    try:
        result = compare(store, cases)
        for row in result["rows"]:
            for mode in MODES:
                row[mode].pop("hit")  # development benchmark uses substring matching
        return dict(context=context, k=result["k"], total=len(cases), hybrid_mode=store.hybrid_mode,
                    metrics={m: measure(result["rows"], m) for m in MODES}, rows=result["rows"])
    finally:
        store.client.close()


def classifier(model, transfer=False):
    from rag_qa.core.query_classifier import QueryClassifier
    q = QueryClassifier(model_path=str(Path(model).resolve()))
    if q.model is None:
        raise RuntimeError("Dedicated classifier weights required")
    data = q._load_records(str(HERE.parent / "classify_data/enterprise_scope_v2.jsonl"))
    train, test = q._split_records(data)
    if {r["query"] for r in train}.intersection(r["query"] for r in test):
        raise ValueError("training/test overlap")
    if transfer:
        cases = json.loads((HERE / "holdout.json").read_text(encoding="utf8"))
        general = (HERE / "general_questions.txt").read_text(encoding="utf8").splitlines()
        test = [{"query": r["question"], "label": "企业资料"} for r in cases]
        test.extend({"query": question, "label": "通用知识"} for question in general)
        unique = {r["query"].strip() for r in test}
        if len(unique) != len(test) or unique.intersection(r["query"].strip() for r in data):
            raise ValueError("duplicate transfer question")
    return dict(total=len(test), metrics=q.evaluate_model(
        [r["query"] for r in test], [r["label"] for r in test]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--classifier", metavar="MODEL_DIR")
    parser.add_argument("--context", action="store_true")
    parser.add_argument("--transfer", action="store_true")
    args = parser.parse_args()
    if (args.transfer and not args.classifier) or (args.classifier and args.context):
        parser.error("--transfer requires --classifier, --context is retrieval only")
    report = classifier(args.classifier, args.transfer) if args.classifier else retrieval(args.context)
    print(json.dumps(report, ensure_ascii=False, indent=2))
