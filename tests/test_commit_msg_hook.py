"""The commit-message hook must never let a private link through."""
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / ".githooks" / "commit-msg"
LINK = "https://claude.ai/code/" + "session_example"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (f"Subject\n\nBody\nClaude-Session: {LINK}\n", "Subject\n\nBody\n"),
        (f"Subject\n\nSee {LINK}\n", "Subject\n\n"),
        (f"Claude-Session: {LINK}\n", ""),
        ("Subject\n\nBody\n", "Subject\n\nBody\n"),
    ],
)
def test_private_links_are_removed(tmp_path: Path, message: str, expected: str) -> None:
    path = tmp_path / "message"
    path.write_text(message, encoding="utf-8")
    subprocess.run(["sh", str(HOOK), str(path)], check=True, timeout=10)
    assert path.read_text(encoding="utf-8") == expected
