import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTERNAL_CODE_RE = re.compile(r"\b(ML-05|NFR-\d+|FR-\d+|AT-\d+|CP-\d+|Cybernaut|SRS)\b")


def test_no_internal_codes_in_api_metadata_or_pdfs():
    targets = [
        ROOT / "backend" / "app" / "main.py",
        ROOT / "backend" / "app" / "api" / "reports.py",
        ROOT / "backend" / "app" / "services" / "csv_service.py",
        ROOT / "backend" / "app" / "ml" / "food_safety.py",
        ROOT / "backend" / "app" / "database" / "init_db.py",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        matches = INTERNAL_CODE_RE.findall(text)
        assert not matches, f"Internal codes {matches} found in {path.name}"


def test_no_internal_codes_or_jargon_in_frontend_pages():
    frontend_files = list((ROOT / "frontend" / "src").rglob("*.ts*")) + [ROOT / "frontend" / "index.html"]
    banned = re.compile(r"\b(ML-05|NFR-\d+|FR-\d+|AT-\d+|CP-\d+|Cybernaut|SRS|Newsvendor|Conformal|rolling-origin|zero-waste)\b", re.IGNORECASE)
    for path in frontend_files:
        if path.name in ("App.test.tsx", "acceptance.spec.ts"):
            continue
        text = path.read_text(encoding="utf-8")
        # Allow API path /ml/mentor-holdout or TS type MentorHoldoutResult only if internal; check visible UI strings:
        matches = banned.findall(text)
        assert not matches, f"Banned internal code/jargon {matches} found in {path.relative_to(ROOT)}"


def test_seo_metadata_sitemap_and_legal_drafts_present():
    index_html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '"USD"' not in index_html
    assert 'property="og:image"' in index_html
    assert 'name="twitter:image"' in index_html

    sitemap = (ROOT / "frontend" / "public" / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://" in sitemap
    assert "<loc>/" not in sitemap

    legal = ROOT / "frontend" / "src" / "pages" / "LegalPage.tsx"
    assert legal.exists()
    legal_text = legal.read_text(encoding="utf-8")
    assert "DRAFT" in legal_text.upper()
    assert "Privacy Policy" in legal_text
    assert "Terms" in legal_text
    assert "Food" in legal_text
