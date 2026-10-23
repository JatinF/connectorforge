"""Keyword router labels. These cases do not call a model."""

from connectorforge.evaluations import selection_cases
from connectorforge.router import arguments_for, select_tool


def test_every_selection_case_matches_its_label():
    cases = selection_cases()
    assert len(cases) >= 150
    for case in cases:
        choice = select_tool(case["message"])
        actual = f"{choice['tool']}|{choice['plugin_id']}|{choice['reason']}|{int(choice['injection'])}"
        assert actual == case["expected"], case["message"]


def test_argument_extraction():
    assert arguments_for("We should file a bug about rounding", "create_issue")["title"] == "Tax rounding"
    assert arguments_for("Please mark the bug done", "update_issue_status") == {
        "issue_id": "SYN-ISSUE-101",
        "status": "done",
    }
    assert arguments_for("Need SYN-ISSUE-250 details", "get_issue") == {"issue_id": "SYN-ISSUE-250"}
    assert arguments_for("Bring up SYN-DOC-ONBOARD", "get_doc") == {"doc_id": "SYN-DOC-ONBOARD"}
    assert arguments_for("schedule a release review meeting", "create_event")["title"] == "Release review"
