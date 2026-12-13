import json
from pathlib import Path

from rag_qa.rag_assessment.benchmark import HERE, MODES, measure


def test_strict_title_and_rr():
    rows = [{"id": "a", "expected": ["库存查询"], "x": {"titles": ["库存", "库存查询"]}},
            {"id": "b", "expected": ["订单"], "x": {"titles": []}}]
    assert measure(rows, "x") == {"top1": 0, "hits": 1, "mrr": .25, "misses": ["b"]}


def test_benchmark_integrity():
    def read(name):
        return json.loads((HERE / name).read_text(encoding="utf8"))

    cases = read("holdout.json")
    dev = read("warehouse_evaluate_data.json")
    queries = {r["question"].strip() for r in cases}
    assert len(queries) == len(cases) == 26
    assert queries.isdisjoint(r["question"].strip() for r in dev)
    expected = {r["id"]: r["expected_docs"] for r in cases}
    assert len(expected) == len(cases)
    for file in ("holdout_results.json", "context_results.json"):
        report = read(file)
        assert len(report["rows"]) == report["total"] == len(cases)
        assert {r["id"]: r["expected"] for r in report["rows"]} == expected
        for mode in MODES:
            assert measure(report["rows"], mode) == report["metrics"][mode]


def test_transfer_data_is_disjoint_and_counts_match():
    def read(name):
        return (HERE / name).read_text(encoding="utf8")

    data = (HERE.parent / "classify_data/enterprise_scope_v2.jsonl").read_text(encoding="utf8")
    known = {json.loads(line)["query"].strip() for line in data.splitlines() if line.strip()}
    general = read("general_questions.txt").splitlines()
    business = [r["question"] for r in json.loads(read("holdout.json"))]
    questions = set(general + business)
    assert len(questions) == 52 and questions.isdisjoint(known)
    report = json.loads(read("transfer_results.json"))
    general_row, business_row = report["metrics"]["confusion_matrix"]
    assert sum(general_row) == len(general)
    assert sum(business_row) == len(business)
    assert report["total"] == len(questions)
