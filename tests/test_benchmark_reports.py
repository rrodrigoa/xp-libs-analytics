"""Benchmark reports contain scalar measurements instead of response payloads."""

import json

import pytest
import yaml

from scripts import benchmark_agent_runtime, benchmark_matching


class MatchingEngine:
    def __init__(self, *, limits):
        self.limits = limits

    def register_records(self, *_):
        pass

    def query_yaml(self, query):
        document = yaml.safe_load(query)
        return {
            "rows": [{"n": 5000 if document["filters"] else 10000}],
            "matching": {"comparisons": 2, "secret": "PRIVATE_RESPONSE_SENTINEL"},
            "private": "PRIVATE_RESPONSE_SENTINEL",
        }


def test_matching_report_contains_only_measurements_and_normalized_flags(
    monkeypatch, tmp_path, capsys
):
    path = tmp_path / "report.json"
    monkeypatch.setattr(benchmark_matching, "AnalyticsEngine", MatchingEngine)
    monkeypatch.setattr(
        "sys.argv", ["benchmark", "--trusted-in-process", "--repeats", "1", "--output", str(path)]
    )
    benchmark_matching.main()
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert report == json.loads(path.read_text())
    assert report["trusted_in_process"] is True
    assert report["repeats"] == 1
    assert len(report["measurements"]) == 7
    for entry in report["measurements"].values():
        assert set(entry) == {"rows", "p50_ms", "p95_ms", "comparisons"}
        assert all(type(value) in (int, float) for value in entry.values())
    assert "PRIVATE_RESPONSE_SENTINEL" not in output.out + output.err + path.read_text()


@pytest.mark.parametrize("fault", ["rows", "comparisons", "baseline"])
def test_matching_failures_do_not_echo_response_or_baseline_values(
    monkeypatch, tmp_path, capsys, fault
):
    class InvalidEngine(MatchingEngine):
        def query_yaml(self, query):
            result = super().query_yaml(query)
            if fault == "rows":
                result["rows"] = [{"n": "PRIVATE_RESPONSE_SENTINEL"}]
            elif fault == "comparisons":
                result["matching"]["comparisons"] = "PRIVATE_RESPONSE_SENTINEL"
            return result

    path = tmp_path / "report.json"
    arguments = ["benchmark", "--repeats", "1", "--output", str(path)]
    if fault == "baseline":
        baseline = tmp_path / "baseline.json"
        baseline.write_text(
            json.dumps(
                {
                    "measurements": {
                        "count": {"p50_ms": "PRIVATE_RESPONSE_SENTINEL"},
                        "literal": {"p50_ms": 1},
                    }
                }
            )
        )
        arguments.extend(["--compare-baseline", str(baseline)])
    monkeypatch.setattr(benchmark_matching, "AnalyticsEngine", InvalidEngine)
    monkeypatch.setattr("sys.argv", arguments)
    with pytest.raises((RuntimeError, ValueError)) as error:
        benchmark_matching.main()
    output = capsys.readouterr()
    assert "PRIVATE_RESPONSE_SENTINEL" not in str(error.value) + output.out + output.err
    assert not path.exists()


def test_sdk_benchmark_failure_does_not_echo_query_result(monkeypatch, capsys):
    class InvalidEngine:
        def __init__(self, **_):
            pass

        def register_records(self, *_):
            pass

        def query_yaml(self, *_):
            return {"status": "ERROR", "private": "PRIVATE_RESPONSE_SENTINEL"}

    monkeypatch.setattr(benchmark_agent_runtime, "AnalyticsEngine", InvalidEngine)
    monkeypatch.setattr("sys.argv", ["benchmark", "--rows", "10", "--repeats", "3"])
    with pytest.raises(RuntimeError, match="fixed_yaml") as error:
        benchmark_agent_runtime.main()
    output = capsys.readouterr()
    assert "PRIVATE_RESPONSE_SENTINEL" not in str(error.value) + output.out + output.err
