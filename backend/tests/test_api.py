"""Backend API tests for Round 2.

Run from the repository root::

    python -m pytest backend/tests -v
"""

from __future__ import annotations

import json
import re
import time

import pytest
from fastapi.testclient import TestClient

from backend.app import services
from backend.app.main import app

client = TestClient(app)

#: Round 1 regression baseline: exact decision scores saved in
#: data/eeg/demo/demo_index.json. These are *reference values*, used only to
#: assert the Round 2 backend reuses the Round 1 model unchanged.
ROUND1_REFERENCE_SCORES = {
    "EEG-01": 0.5710275309922389,
    "EEG-02": 1.5484711305563617,
    "EEG-03": 1.1332645307912406,
    "EEG-04": 1.109411436108415,
    "EEG-05": 1.1741746878652286,
}

FORBIDDEN_LEAK_PATTERNS = (
    r"[A-Za-z]:\\",
    r"sub-MDDS",
    r"sub-HS",
    r"internal_subject_id",
    r"archive_label_of_record",
)


def _assert_no_leak(payload: object) -> None:
    text = json.dumps(payload, ensure_ascii=False)
    for pattern in FORBIDDEN_LEAK_PATTERNS:
        assert re.search(pattern, text) is None, f"response leaks {pattern!r}"


# ------------------------------------------------------------------ health
def test_health_ok():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["version"].startswith("2.")
    assert body["modules"]["eeg"]["ready"] is True
    assert body["modules"]["eeg"]["n_samples"] == 5
    _assert_no_leak(body)


# ----------------------------------------------------------------- samples
def test_samples_eeg_five_public_entries():
    resp = client.get("/api/samples")
    assert resp.status_code == 200
    body = resp.json()
    eeg = body["eeg"]
    assert eeg["ready"] is True
    assert eeg["status"] == "ready"
    ids = [s["sample_id"] for s in eeg["samples"]]
    assert ids == ["EEG-01", "EEG-02", "EEG-03", "EEG-04", "EEG-05"]
    for item in eeg["samples"]:
        assert item["display_name"].startswith("EEG 样本")
        assert set(item) == {"sample_id", "display_name", "description"}
    _assert_no_leak(body)


def test_samples_voice_ready_lists_five_public_entries():
    body = client.get("/api/samples").json()
    voice = body["voice"]
    assert voice["ready"] is True
    assert voice["status"] == "ready"
    assert voice["message"] is None
    ids = [s["sample_id"] for s in voice["samples"]]
    assert ids == ["VOICE-01", "VOICE-02", "VOICE-03", "VOICE-04", "VOICE-05"]
    for item in voice["samples"]:
        assert item["display_name"].startswith("语音样本")
        # public fields only: no filename, true label, subject id or path
        assert set(item) == {"sample_id", "display_name", "description"}
    _assert_no_leak(body)


def test_samples_voice_not_ready_shape_when_resources_missing(monkeypatch):
    """Simulated missing resources: the not-ready shape must stay contract-compatible."""
    from backend.app import main as backend_main

    monkeypatch.setattr(
        backend_main.registry,
        "voice_status",
        lambda: {"ready": False, "n_samples": 0, "message": "语音模块暂未就绪", "reasons": ["MODEL_MISSING"]},
    )
    body = client.get("/api/samples").json()
    voice = body["voice"]
    assert voice["ready"] is False
    assert voice["status"] == "not_ready"
    assert voice["message"] == "语音模块暂未就绪"
    assert voice["samples"] == []


# ----------------------------------------------------------------- analyze
@pytest.mark.parametrize("sample_id", sorted(ROUND1_REFERENCE_SCORES))
def test_analyze_eeg_real_inference_matches_round1(sample_id: str):
    resp = client.post("/api/analyze", json={"eeg_sample_id": sample_id})
    assert resp.status_code == 200
    body = resp.json()
    assert body["overall_status"] == "complete", "voice resources are now present"
    eeg = body["eeg"]
    assert eeg["status"] == "success"
    assert eeg["module"] == "eeg"
    assert eeg["predicted_label"] in {"archive_MDD", "archive_HC"}
    # exact regression against the Round 1 saved decision score
    assert eeg["model_score"] == pytest.approx(
        ROUND1_REFERENCE_SCORES[sample_id], abs=1e-9
    )
    assert eeg["model_score"] != 0
    viz = eeg["visualization"]
    assert len(viz["waveform"]["channel_order"]) == 19
    assert len(viz["waveform"]["times_sec"]) == 256
    assert set(viz["band_powers"]["bands"]) == {"delta", "theta", "alpha", "beta"}
    assert len(viz["band_powers"]["channel_order"]) == 19
    assert eeg["quality"]["n_scalp_channels_used"] == 19
    assert "不是患病概率" in eeg["score_description"] or "不是" in eeg["score_description"]
    eeg_explanation = eeg.get("explanation")
    assert isinstance(eeg_explanation, dict) and eeg_explanation.get("available") is True
    assert len(eeg_explanation["features"]) == 76
    eeg_total = float(eeg_explanation["model"]["intercept"]) + sum(
        float(item["contribution"]) for item in eeg_explanation["features"]
    )
    assert abs(eeg_total - float(eeg_explanation["model"]["decision_logit"])) < 1e-4
    assert float(eeg_explanation["model"]["consistency_error_vs_decision_function"]) < 1e-6
    assert abs(eeg_total - float(eeg["model_score"])) < 1e-4
    assert set(eeg_explanation["band_contributions"]) == {"delta", "theta", "alpha", "beta"}
    # the same request also runs the real voice module
    assert body["voice"]["status"] == "success"
    assert body["voice"]["predicted_label"] in {"PT", "HC"}
    # no fabricated success shape leaks
    _assert_no_leak(body)


def _assert_voice_success_contract(voice: dict) -> None:
    from src.common.contract import validate_result

    assert voice["status"] == "success", voice.get("error")
    assert voice["module"] == "voice"
    assert voice["predicted_label"] in {"PT", "HC"}
    assert isinstance(voice["model_score"], float)
    assert 0.0 <= voice["model_score"] <= 100.0
    assert "不是患病概率" in voice["score_description"]
    explanation = voice.get("explanation")
    assert isinstance(explanation, dict), "voice result must carry explanation"
    assert explanation.get("available") is True, explanation.get("reason")
    model = explanation["model"]
    features = [item for item in explanation["features"] if item.get("source") == "feature"]
    assert len(features) == 21
    total = float(model["intercept"]) + sum(
        float(item["contribution"]) for item in explanation["features"]
    )
    assert abs(total - float(model["decision_logit"])) < 1e-4
    assert float(model["consistency_error_vs_decision_function"]) < 1e-6
    assert abs(float(model["score_0_100"]) - float(voice["model_score"])) <= 0.05
    assert explanation["top_positive"] and explanation["top_negative"]
    note = voice["source_note"]
    assert "https://github.com/66lenomee66/-" in note, (
        "source URL must survive the absolute-path filter"
    )
    assert services._ABS_PATH_RE.search(note) is None, "source_note must not contain local paths"
    quality = voice["quality"]
    for key in ("duration_sec", "sample_rate", "rms_dbfs", "clipping_ratio", "notes"):
        assert key in quality, f"voice quality missing contract key {key}"
    viz = voice["visualization"]
    wave = viz["waveform"]
    assert len(wave["times_sec"]) > 0 and len(wave["amplitude"]) == len(wave["times_sec"])
    spec = viz["spectrogram"]
    assert len(spec["freqs_hz"]) > 0 and len(spec["times_sec"]) > 0
    assert len(spec["power_db"]) == len(spec["freqs_hz"])
    assert all(len(row) == len(spec["times_sec"]) for row in spec["power_db"])
    assert validate_result(voice) == []


@pytest.mark.parametrize("voice_id", ["VOICE-01", "VOICE-02", "VOICE-03", "VOICE-04", "VOICE-05"])
def test_analyze_voice_real_inference_all_five(voice_id: str):
    resp = client.post(
        "/api/analyze",
        json={"eeg_sample_id": "EEG-01", "voice_sample_id": voice_id},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["overall_status"] == "complete"
    assert body["eeg"]["status"] == "success"
    _assert_voice_success_contract(body["voice"])
    assert body["voice"]["sample_id"] == voice_id


def test_analyze_voice_not_ready_path_reported(monkeypatch):
    """Simulated missing voice resources: failed contract, EEG unaffected."""
    from backend.app import services

    monkeypatch.setattr(
        services,
        "voice_status",
        lambda: {"ready": False, "n_samples": 0, "message": "语音模块暂未就绪", "reasons": ["MODEL_MISSING"]},
    )
    body = client.post("/api/analyze", json={"eeg_sample_id": "EEG-01"}).json()
    voice = body["voice"]
    assert voice["status"] == "failed"
    assert voice["error"]["code"] == "MODEL_MISSING"
    assert voice["predicted_label"] is None
    assert voice["model_score"] is None
    assert body["eeg"]["status"] == "success"
    assert body["overall_status"] == "partial"


def test_analysis_block_is_bounded_and_additive():
    body = client.post(
        "/api/analyze", json={"eeg_sample_id": "EEG-01", "voice_sample_id": "VOICE-01"}
    ).json()
    analysis = body["analysis"]
    assert analysis["status"] == "complete"
    assert analysis["voice"]["available"] is True
    assert analysis["eeg"]["available"] is True
    assert analysis["cross_modal"]["hypothetical"] is True
    assert "不代表同一真实受试者" in analysis["cross_modal"]["warning"]
    assert analysis["cross_modal"]["cannot_infer"]
    assert analysis["observations"]
    assert analysis["limitations"]
    assert "不构成临床诊断" in analysis["disclaimer"]
    text = json.dumps(analysis, ensure_ascii=False)
    assert "可能患有" not in text
    assert "综合患病概率=" not in text
    assert "融合分数=" not in text
    _assert_no_leak(body)


def test_analyze_unknown_eeg_sample_fails_without_crashing():
    resp = client.post("/api/analyze", json={"eeg_sample_id": "EEG-99"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["eeg"]["status"] == "failed"
    assert body["eeg"]["error"]["code"] == "SAMPLE_NOT_FOUND"
    # voice still succeeds; the failed module does not overwrite the other one
    assert body["voice"]["status"] == "success"
    assert body["overall_status"] == "partial"


def test_analyze_rejects_missing_eeg_id():
    resp = client.post("/api/analyze", json={})
    assert resp.status_code == 422


# ------------------------------------------------- orchestration unit tests
def _success(module: str, sample_id: str, delay: float) -> dict:
    time.sleep(delay)
    base = {
        "module": module,
        "status": "success",
        "sample_id": sample_id,
        "predicted_label": "archive_MDD" if module == "eeg" else "PT",
        "model_score": 1.0,
        "score_description": "测试用模型分数，不是患病概率。",
        "quality": {"status": "ok"},
        "visualization": (
            {"waveform": {}, "band_powers": {}}
            if module == "eeg"
            else {"waveform": {}, "spectrogram": {}}
        ),
        "source_note": "unit-test stub",
    }
    return base


def _failure(module: str, sample_id: str) -> dict:
    return {
        "module": module,
        "status": "failed",
        "sample_id": sample_id,
        "predicted_label": None,
        "model_score": None,
        "score_description": "",
        "quality": {},
        "visualization": {},
        "source_note": "unit-test stub",
        "error": {"code": "MODEL_MISSING", "message": "stub failure"},
    }


def _force_voice_ready(monkeypatch, sample_ids=("VOICE-01",)):
    monkeypatch.setattr(services, "voice_status", lambda: {"ready": True, "n_samples": 1})
    monkeypatch.setattr(
        services,
        "voice_samples",
        lambda: [{"sample_id": s, "display_name": s, "description": ""} for s in sample_ids],
    )
    return sample_ids[0]


def test_both_modules_run_in_parallel(monkeypatch):
    _force_voice_ready(monkeypatch)
    started = time.perf_counter()
    result = services.analyze(
        "EEG-01",
        None,
        eeg_runner=lambda sid: _success("eeg", sid, 0.30),
        voice_runner=lambda sid: _success("voice", sid, 0.30),
    )
    elapsed = time.perf_counter() - started
    assert result["overall_status"] == "complete"
    assert result["eeg"]["status"] == "success"
    assert result["voice"]["status"] == "success"
    # serial would be >= 0.60s; parallel must stay clearly below that
    assert elapsed < 0.55, f"modules did not run concurrently ({elapsed:.3f}s)"


def test_failed_module_does_not_override_the_other(monkeypatch):
    _force_voice_ready(monkeypatch)
    result = services.analyze(
        "EEG-01",
        None,
        eeg_runner=lambda sid: _failure("eeg", sid),
        voice_runner=lambda sid: _success("voice", sid, 0.0),
    )
    assert result["overall_status"] == "partial"
    assert result["eeg"]["status"] == "failed"
    assert result["voice"]["status"] == "success"
    assert result["voice"]["predicted_label"] == "PT"


def test_public_filter_preserves_urls_and_strips_paths():
    result = _failure("voice", "VOICE-01")
    result["source_note"] = (
        "组员仓库 https://github.com/66lenomee66/- 与本地路径 "
        "C:\\Users\\demo\\model.pkl 以及 /home/demo/model.pkl"
    )
    public = services.to_public_result(result)
    note = public["source_note"]
    assert "https://github.com/66lenomee66/-" in note
    assert "\\Users\\demo" not in note
    assert "/home/demo" not in note
    assert services._ABS_PATH_RE.search(note) is None


def test_contract_guard_rejects_fabricated_result():
    bad = _failure("voice", "VOICE-01")
    bad["predicted_label"] = "PT"  # illegal on failure
    with pytest.raises(services.ContractViolation):
        services.to_public_result(bad)


def test_clean_text_url_and_path_matrix():
    """Explicit matrix for the P2-2 sanitizer (URLs preserved, paths removed)."""
    clean = services._clean_text
    github = "https://github.com/66lenomee66/-"
    with_port = "https://example.com:8443/path"
    loopback = "http://127.0.0.1:8000/api"
    assert github in clean(f"仓库 {github}")
    assert with_port in clean(f"地址 {with_port}")
    assert loopback in clean(f"服务 {loopback}")
    for bad in (
        "C:/example/model.pkl",
        "D:\\example\\model.pkl",
        "/home/demo/a.pkl",
        "/Users/demo/a.pkl",
        "/mnt/data/a.pkl",
    ):
        out = clean(f"路径 {bad} 结束")
        assert bad not in out
        assert "model.pkl" not in out and "a.pkl" not in out
    assert clean("中文：冒号不是路径") == "中文：冒号不是路径"


def test_public_filter_drops_internal_fields_and_paths():
    result = {
        "module": "eeg",
        "status": "failed",
        "sample_id": "EEG-01",
        "predicted_label": None,
        "model_score": None,
        "score_description": "",
        "quality": {},
        "visualization": {},
        "source_note": "模型路径 D:\\secret\\model.joblib 缺失",
        "internal_subject_id": "sub-EXAMPLE01",
        "archive_label_of_record": "archive_MDD",
        "error": {"code": "MODEL_MISSING", "message": "见 D:\\secret\\model.joblib"},
    }
    public = services.to_public_result(result)
    assert "internal_subject_id" not in public
    assert "archive_label_of_record" not in public
    assert "D:\\" not in json.dumps(public, ensure_ascii=False)
    assert public["error"]["code"] == "MODEL_MISSING"


# ------------------------------------------------- timeout / repeated-click
def _slow_success(module: str, sample_id: str, delay: float) -> dict:
    time.sleep(delay)
    return _success(module, sample_id, 0.0)


def test_module_timeout_is_isolated(monkeypatch):
    """A module exceeding its budget fails with TIMEOUT quickly; the other still succeeds."""
    _force_voice_ready(monkeypatch)
    started = time.perf_counter()
    result = services.analyze(
        "EEG-01",
        None,
        eeg_runner=lambda sid: _slow_success("eeg", sid, 2.0),
        voice_runner=lambda sid: _success("voice", sid, 0.0),
        module_timeouts={"eeg": 0.1, "voice": 5.0},
    )
    elapsed = time.perf_counter() - started
    assert result["overall_status"] == "partial"
    assert result["eeg"]["status"] == "failed"
    assert result["eeg"]["error"]["code"] == "TIMEOUT"
    assert result["eeg"]["predicted_label"] is None
    assert result["voice"]["status"] == "success"
    assert result["voice"]["predicted_label"] == "PT"
    # The response must NOT wait for the timed-out worker (2 s stub, 0.1 s budget).
    assert elapsed < 0.8, f"timeout did not return promptly ({elapsed:.3f}s)"


def test_both_modules_fail_gives_failed_overall(monkeypatch):
    """Simulated voice outage + invalid EEG sample -> both failed."""
    from backend.app import services

    monkeypatch.setattr(
        services,
        "voice_status",
        lambda: {"ready": False, "n_samples": 0, "message": "语音模块暂未就绪", "reasons": ["MODEL_MISSING"]},
    )
    body = client.post("/api/analyze", json={"eeg_sample_id": "EEG-99"}).json()
    assert body["eeg"]["status"] == "failed"
    assert body["voice"]["status"] == "failed"
    assert body["overall_status"] == "failed"
    assert body["eeg"]["error"]["code"] == "SAMPLE_NOT_FOUND"
    assert body["voice"]["error"]["code"] == "MODEL_MISSING"
