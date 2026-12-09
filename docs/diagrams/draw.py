"""Architecture diagram definitions.

Writes docs/diagrams/sketch-*.svg. Edit the specs here, never the SVGs.
Output is deterministic (seeded jitter).
"""

from pathlib import Path

from sketch import write_all

OUT = Path(__file__).resolve().parent

DIAGRAMS = {
    "sketch-architecture": {
        "title": "ConnectorForge: publish, install, call, audit",
        "subtitle": "One Python process, SQLite state, four in-process connectors with "
        "synthetic rows. Authorization is enforced on the server.",
        "rows": [
            {
                "label": "Callers (synthetic people, fixture bearers)",
                "color": "gray",
                "boxes": [
                    ("pub", "Publisher", "Casey · SYN-ORG-NORTH", "white"),
                    ("mem", "Member", "Mira", "white"),
                    ("adm", "Admin", "Elen", "white"),
                    ("west", "Other org", "Wes · SYN-ORG-WEST", "white"),
                ],
            },
            {
                "groups": [
                    {
                        "label": "Developer portal",
                        "color": "blue",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("man", "Manifest check", "known id · tools match\nreadOnlyHint · "
                             "destructiveHint", "blue"),
                        ],
                    },
                    {
                        "label": "Catalog",
                        "color": "blue",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("cat", "Catalog", "3 seeded connectors\ncounts come from rows",
                             "blue"),
                        ],
                    },
                    {
                        "label": "Admin console",
                        "color": "purple",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("org", "Org install", "allowlist · scopes\nsingle-use approvals",
                             "purple"),
                        ],
                    },
                ]
            },
            {
                "groups": [
                    {
                        "label": "Local OAuth",
                        "color": "orange",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("oauth", "Code exchange", "resource echoed · code used once\n"
                             "token: one plugin, its scopes", "orange"),
                        ],
                    },
                    {
                        "label": "Gateway",
                        "color": "orange",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("gw", "Tool invoke", "policy checks · response screen", "orange"),
                        ],
                    },
                    {
                        "label": "Connectors (functions)",
                        "color": "green",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("con", "Issue Tracker · Knowledge\nSearch · Team Calendar",
                             "rows filtered by org", "green"),
                        ],
                    },
                ]
            },
            {
                "groups": [
                    {
                        "label": "State",
                        "color": "yellow",
                        "frac": 2,
                        "cols": 2,
                        "boxes": [
                            ("db", "SQLite", "survives a reopened file", "yellow"),
                            ("aud", "Audit log", "every decision", "yellow"),
                        ],
                    },
                    {
                        "label": "Evaluation",
                        "color": "gray",
                        "frac": 1,
                        "cols": 1,
                        "boxes": [
                            ("ev", "189 committed cases", "keyword router + policy\nall rates "
                             "1.0", "white"),
                        ],
                    },
                ]
            },
        ],
        "edges": [
            ("pub", "man", "publish"),
            ("mem", "cat", "find"),
            ("adm", "org", "install · approve"),
            ("cat", "oauth", "authorize", {"dash": True}),
            ("oauth", "gw", "bearer"),
            ("gw", "con", "call"),
            ("gw", "aud", None),
        ],
    },
    "sketch-invoke": {
        "title": "Checks on one tool call",
        "subtitle": "service._invoke and _ready_tool. The first failing check decides; the outcome is audited.",
        "rows": [
            {
                "label": None,
                "cols": 2,
                "boxes": [
                    ("c1", "Token for this plugin?", "install token, or user scope\n"
                     "tools.invoke", "yellow"),
                    ("x1", "denied", "different plugin / missing scope", "red"),
                    ("c2", "Published, installed,\nallowed for this org?", None, "yellow"),
                    ("x2", "denied / not_installed", "deprecated · not installed · "
                     "not allowed", "red"),
                    ("c3", "Install grants every\nscope the tool needs?", "token scopes "
                     "∩ install scopes", "yellow"),
                    ("x3", "denied", "missing scope", "red"),
                    ("c4", "Write tool?", "no readOnlyHint", "yellow"),
                    ("x4", "approval_required", "write with no approval, or\none approved by the requester",
                     "red"),
                    ("run", "Run the connector", "write approval consumed once", "green"),
                    ("x5", "Response screen", "secret or other-org marker\n→ blocked",
                     "purple"),
                ],
            },
        ],
        "edges": [
            ("c1", "c2", "yes"), ("c2", "c3", "yes"), ("c3", "c4", "yes"),
            ("c4", "run", "read, or approved by another member"),
            ("c1", "x1", "no"), ("c2", "x2", "no"), ("c3", "x3", "no"),
            ("c4", "x4", None), ("run", "x5", None),
        ],
    },
}

if __name__ == "__main__":
    write_all(DIAGRAMS, OUT)
