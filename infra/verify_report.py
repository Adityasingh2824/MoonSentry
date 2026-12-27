"""Check the file actually downloaded by the browser."""
from pathlib import Path
from pypdf import PdfReader

from packages.policy.demo import CASES


def verify(file):
    reader = PdfReader(file)
    pages = [" ".join(page.extract_text().split()) for page in reader.pages]
    assert all("DEMO ONLY" in page and "NO RELEASE APPROVAL" in page for page in pages)
    bh = next(page for page in pages if "BH-021" in page and "First affected turn" in page)
    assert "Turn 2 / First affected turn" in bh
    assert CASES["BH-021"]["rubric"] in bh
    for side in ("baseline", "candidate"):
        assert CASES["BH-021"]["turns"][1][side] in bh
    assert "exit_pressure" in bh and "confirmed" in bh
    assert "HOLD" in pages[0]
    return bh


if __name__ == "__main__":
    verify(Path(".local/browser-proof.pdf"))
    print("D2 passed on the downloaded report")
