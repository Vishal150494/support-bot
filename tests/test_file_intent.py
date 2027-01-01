import pytest

from src.documents.intent import requested_format


@pytest.mark.parametrize(("message", "expected"), [
    ("I want to know why my document was rejected", None),
    ("I need my contract note as a PDF", None),
    ("Can I get my P&L statement in Excel?", None),
    ("Can I have a demat account without a signed document?", None),
    ("I want to convert my physical shares, which document is needed?", None),
    ("I would like to know which file to submit for KYC", None),
    ("Send documents by courier or upload a file?", None),
    ("Okay, make it a PDF", "pdf"),
    ("Great, turn this into slides", "pptx"),
    ("Hello, please put this in Word", "docx"),
    ("I'd like this as a PDF", "pdf"),
    ("I’d like this as a PDF", "pdf"),
    ("Can we get this as a PDF?", "pdf"),
    ("Share this as a PDF", "pdf"),
    ("Download this as a PDF", "pdf"),
])
def test_distinguishes_file_requests_from_broker_questions(message, expected):
    assert requested_format(message) == expected
