"""What a resume says about dates and team: read only from the text, never guessed."""
import pytest

from talnex_ai.coding.claims_vs_github import claimed_from_text, parse_dates
from talnex_ai.resume.reader import RawProject, RawResume, validate


@pytest.mark.parametrize("text,want", [
    ("Built it Jan 2026 – Mar 2026 with React", ("2026-01", "2026-03")),
    ("(2025 - Present)", ("2025", "present")),
    ("03/2026 to 06/2026", ("2026-03", "2026-06")),
    ("2024-11 — 2025-02", ("2024-11", "2025-02")),
    ("September '25 until now", ("2025-09", "present")),
    ("Shipped in 2023.", ("2023", "2023")),
    ("A chat app with sockets", (None, None)),
    ("Supports 1000 users", (None, None)),          # a number that is not a year
])
def test_dates_in_many_formats(text, want):
    assert parse_dates(text) == want


def test_the_model_cannot_invent_dates_team_or_role():
    got = claimed_from_text("A todo app in Go.", {"claimed_start": "2024-01", "claimed_end": "2024-06",
                                                  "claimed_team": "team", "claimed_role": "lead engineer"})
    assert got == {"start": None, "end": None, "team": None, "team_size": None, "role": None}
    got = claimed_from_text("Solo project, 2024. I was the lead engineer.", {"claimed_role": "lead engineer"})
    assert (got["start"], got["team"], got["role"]) == ("2024", "solo", "lead engineer")
    assert claimed_from_text("Built with a team of 4", {})["team_size"] == 4


def test_the_reader_keeps_claims_from_the_project_text_only():
    text = "Projects\nShelfMate — Jan 2026 – Mar 2026, solo\nA book tracker.\nNoteBox\nA notes app built by a team of 3."
    raw = RawResume(projects=[RawProject(name="ShelfMate", bullets=["A book tracker."]),
                              RawProject(name="NoteBox", bullets=["A notes app built by a team of 3."], claimed_start="2020")])
    shelf, notes = validate(raw, text).projects
    assert shelf.claims == {"start": "2026-01", "end": "2026-03", "team": "solo"}
    assert notes.claims == {"team": "team", "team_size": 3}    # the model's 2020 is not in NoteBox's text
