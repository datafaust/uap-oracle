"""Synthetic reporting checks; scorer and metric implementations stay unchanged."""
import runpy
from pathlib import Path

compare = runpy.run_path(str(Path(__file__).with_name("evaluate.py")))["compare"]


def test_false_negative_uses_measured_word_content_errors():
    reference = "ordinary records describe a light above the town. " * 4
    actual = "ordinary records describe a boat below the city. " * 4
    result = compare(actual, reference)
    assert result["quality"]["classification"] == "likely_usable"
    assert result["quality"]["reasons"] == []
    assert result["metrics"]["order_independent"]["error_rate"] == 3 / 8
    assert result["false_negative"] is True
    assert compare(reference, reference)["false_negative"] is False


def test_reading_order_errors_alone_do_not_trigger_report_false_negative():
    reference = "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima"
    actual = " ".join(reversed(reference.split()))
    result = compare(actual, reference)
    assert result["metrics"]["strict"]["wer"] > 0.2
    assert result["metrics"]["order_independent"]["error_rate"] == 0
    assert result["false_negative"] is False
