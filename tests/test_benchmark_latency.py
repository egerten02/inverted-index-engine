from src.optimization.benchmark_latency import format_markdown_table, run_benchmark


def test_benchmark_latency_results():
    results = run_benchmark([100, 1000], repeats=2)
    assert len(results) == 2
    for r in results:
        assert r.standard_comparisons > 0
        assert r.skip_comparisons > 0
        assert r.standard_ms >= 0.0
        assert r.skip_ms >= 0.0

    table = format_markdown_table(results)
    assert "Standart Karşılaştırma" in table