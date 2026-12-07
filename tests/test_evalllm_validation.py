from unittest.mock import MagicMock, patch
import polars as pl
import pytest

from uptrain.framework.base import Settings
from uptrain.framework.evals import Evals
from uptrain.framework.evalllm import EvalLLM


def _make_eval_llm() -> EvalLLM:
    settings = Settings(openai_api_key="sk-test-dummy-key", evaluate_locally=True)
    with patch("uptrain.framework.evalllm.check_openai_api_key", return_value=True):
        return EvalLLM(settings=settings)


def test_evaluate_invalid_data_type_raises_type_error():
    eval_llm = _make_eval_llm()
    with pytest.raises(TypeError, match="data must be a list of dicts"):
        eval_llm.evaluate(data="not-a-list", checks=[Evals.RESPONSE_RELEVANCE])  # type: ignore[arg-type]


def test_evaluate_non_dict_row_raises_type_error():
    eval_llm = _make_eval_llm()
    with pytest.raises(TypeError, match="Row 0 must be a dict"):
        eval_llm.evaluate(data=["bad-row"], checks=[Evals.RESPONSE_RELEVANCE])  # type: ignore[list-item]


def test_evaluate_empty_checks_raises_value_error():
    eval_llm = _make_eval_llm()
    with pytest.raises(ValueError, match="checks must be a non-empty list"):
        eval_llm.evaluate(data=[{"question": "q", "response": "r"}], checks=[])


def test_evaluate_invalid_check_type_raises_type_error():
    eval_llm = _make_eval_llm()
    with pytest.raises(TypeError, match="Each check must be"):
        eval_llm.evaluate(
            data=[{"question": "q", "response": "r"}],
            checks=[123],  # type: ignore[list-item]
        )


def test_evaluate_mismatched_scenario_description_length_raises_value_error():
    eval_llm = _make_eval_llm()
    with pytest.raises(ValueError, match="scenario_description length"):
        eval_llm.evaluate(
            data=[{"question": "q", "response": "r"}],
            checks=[Evals.RESPONSE_RELEVANCE],
            scenario_description=["desc1", "desc2"],  # type: ignore[arg-type]
        )


def test_evaluate_missing_required_attributes_raises_value_error():
    eval_llm = _make_eval_llm()
    with pytest.raises(ValueError, match="Row 0 is missing required"):
        eval_llm.evaluate(
            data=[{"question": "q"}],
            checks=[Evals.RESPONSE_RELEVANCE],
        )


def test_evaluate_empty_data_returns_empty_list():
    eval_llm = _make_eval_llm()
    assert eval_llm.evaluate(data=[], checks=[Evals.RESPONSE_RELEVANCE]) == []


def test_evaluate_mocked_local_operator_happy_path():
    eval_llm = _make_eval_llm()
    fake_op = MagicMock()
    fake_op.setup.return_value.run.return_value = {
        "output": pl.DataFrame({"score_response_relevance": [0.95]})
    }
    with patch.dict(
        "uptrain.framework.evalllm.EVAL_TO_OPERATOR_MAPPING",
        {Evals.RESPONSE_RELEVANCE: fake_op},
    ), patch("uptrain.framework.evalllm.httpx.Client") as mock_client:
        mock_client.return_value.post.return_value = MagicMock(status_code=200)
        results = eval_llm.evaluate(
            data=[{"question": "What is 2+2?", "response": "4"}],
            checks=[Evals.RESPONSE_RELEVANCE],
        )

    assert len(results) == 1
    assert results[0]["score_response_relevance"] == pytest.approx(0.95)
