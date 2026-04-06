import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.utils import normalize_result, validate_raw_result
from app.models.enums import AssessmentFormat
from main import app

client = TestClient(app)


def test_numeric_mid_range():
    assert normalize_result({"score": 80}, AssessmentFormat.NUMERIC, {"min": 0, "max": 100}) == 0.8

def test_numeric_perfect_score():
    assert normalize_result({"score": 100}, AssessmentFormat.NUMERIC, {"min": 0, "max": 100}) == 1.0

def test_numeric_zero_score():
    assert normalize_result({"score": 0}, AssessmentFormat.NUMERIC, {"min": 0, "max": 100}) == 0.0

def test_numeric_non_standard_scale():
    # Schools can use any scale — max comes from metadata, not assumed 100
    assert normalize_result({"score": 7}, AssessmentFormat.NUMERIC, {"min": 0, "max": 10}) == 0.7

def test_numeric_fifty_point_scale():
    assert normalize_result({"score": 45}, AssessmentFormat.NUMERIC, {"min": 0, "max": 50}) == 0.9

def test_numeric_division_by_zero():
    assert normalize_result({"score": 50}, AssessmentFormat.NUMERIC, {"min": 0, "max": 0}) == 0.0


def test_pass_fail_passed():
    assert normalize_result({"passed": True}, AssessmentFormat.PASS_FAIL, None) == 1.0

def test_pass_fail_failed():
    assert normalize_result({"passed": False}, AssessmentFormat.PASS_FAIL, None) == 0.0


RUBRIC_META = {"criteria": ["Creativity", "Technique", "Presentation"], "max_points_per_criteria": 5}

def test_rubric_perfect():
    # 15 / 15 = 1.0
    result = normalize_result(
        {"scores": {"Creativity": 5, "Technique": 5, "Presentation": 5}},
        AssessmentFormat.RUBRIC, RUBRIC_META
    )
    assert result == 1.0

def test_rubric_zero():
    result = normalize_result(
        {"scores": {"Creativity": 0, "Technique": 0, "Presentation": 0}},
        AssessmentFormat.RUBRIC, RUBRIC_META
    )
    assert result == 0.0

def test_rubric_partial():
    # 4+5+3 = 12 / 15 = 0.8
    result = normalize_result(
        {"scores": {"Creativity": 4, "Technique": 5, "Presentation": 3}},
        AssessmentFormat.RUBRIC, RUBRIC_META
    )
    assert result == 0.8

def test_rubric_different_max_points():
    # 3+3 = 6 / (2*10) = 0.3
    meta = {"criteria": ["Knowledge", "Analysis"], "max_points_per_criteria": 10}
    result = normalize_result({"scores": {"Knowledge": 3, "Analysis": 3}}, AssessmentFormat.RUBRIC, meta)
    assert result == 0.3

def test_rubric_result_in_range():
    result = normalize_result(
        {"scores": {"Creativity": 2, "Technique": 3, "Presentation": 1}},
        AssessmentFormat.RUBRIC, RUBRIC_META
    )
    assert 0.0 <= result <= 1.0


def test_validate_numeric_valid():
    validate_raw_result({"score": 75}, AssessmentFormat.NUMERIC, {"min": 0, "max": 100})

def test_validate_numeric_missing_score():
    with pytest.raises(HTTPException) as exc:
        validate_raw_result({}, AssessmentFormat.NUMERIC, {"min": 0, "max": 100})
    assert exc.value.status_code == 422

def test_validate_numeric_out_of_range():
    with pytest.raises(HTTPException) as exc:
        validate_raw_result({"score": 150}, AssessmentFormat.NUMERIC, {"min": 0, "max": 100})
    assert exc.value.status_code == 422

def test_validate_pass_fail_valid():
    validate_raw_result({"passed": True}, AssessmentFormat.PASS_FAIL, None)

def test_validate_pass_fail_missing_field():
    with pytest.raises(HTTPException) as exc:
        validate_raw_result({}, AssessmentFormat.PASS_FAIL, None)
    assert exc.value.status_code == 422

def test_validate_pass_fail_wrong_type():
    with pytest.raises(HTTPException) as exc:
        validate_raw_result({"passed": "yes"}, AssessmentFormat.PASS_FAIL, None)
    assert exc.value.status_code == 422

def test_validate_rubric_valid():
    validate_raw_result(
        {"scores": {"Creativity": 4, "Technique": 3, "Presentation": 5}},
        AssessmentFormat.RUBRIC, RUBRIC_META
    )

def test_validate_rubric_missing_criterion():
    with pytest.raises(HTTPException) as exc:
        validate_raw_result(
            {"scores": {"Creativity": 4}},
            AssessmentFormat.RUBRIC, RUBRIC_META
        )
    assert exc.value.status_code == 422

def test_validate_rubric_score_out_of_range():
    with pytest.raises(HTTPException) as exc:
        validate_raw_result(
            {"scores": {"Creativity": 10, "Technique": 3, "Presentation": 5}},
            AssessmentFormat.RUBRIC, RUBRIC_META
        )
    assert exc.value.status_code == 422


def test_results_carry_format_and_version():
    schools = client.get("/api/v1/schools").json()
    students = client.get(f"/api/v1/schools/{schools[0]['id']}/students").json()
    results = client.get(f"/api/v1/assessments/student/{students[0]['id']}").json()

    for r in results:
        assert r["format"] in ("NUMERIC", "RUBRIC", "PASS_FAIL")
        assert r["version"] >= 1

def test_result_shape_matches_format():
    schools = client.get("/api/v1/schools").json()
    students = client.get(f"/api/v1/schools/{schools[0]['id']}/students").json()
    results = client.get(f"/api/v1/assessments/student/{students[0]['id']}").json()

    for r in results:
        if r["format"] == "NUMERIC":
            assert "score" in r["result"]
        elif r["format"] == "PASS_FAIL":
            assert "passed" in r["result"]
        elif r["format"] == "RUBRIC":
            assert "scores" in r["result"]

def test_normalized_scores_in_range():
    programs = client.get("/api/v1/programs").json()
    for program in programs:
        response = client.get(f"/api/v1/reports/district/summary?program_id={program['id']}")
        if response.status_code != 200:
            continue
        data = response.json()
        assert 0.0 <= data["district_average"] <= 1.0
        for school in data["schools_performance"]:
            assert 0.0 <= school["avg_performance"] <= 1.0

def test_format_warning_when_formats_differ():
    programs = client.get("/api/v1/programs").json()
    schools = client.get("/api/v1/schools").json()

    for program in programs:
        for i in range(len(schools)):
            for j in range(i + 1, len(schools)):
                r = client.get(
                    f"/api/v1/reports/district/compare"
                    f"?program_id={program['id']}&school_a={schools[i]['id']}&school_b={schools[j]['id']}"
                )
                if r.status_code != 200:
                    continue
                data = r.json()
                if data["school_a"]["format"] != data["school_b"]["format"]:
                    assert data["format_warning"] is not None
                    return
