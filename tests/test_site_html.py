"""Static checks of the pages as served: what a search engine or a no-JavaScript reader gets."""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "index.html").read_text()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.text = [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


def parse(src):
    p = Page()
    p.feed(src)
    return p


def test_title_and_description_say_staff_software_engineer():
    assert re.search(r"<title>[^<]*Staff Software Engineer[^<]*</title>", INDEX)
    assert "Staff Backend Engineer" not in INDEX
    desc = re.search(r'<meta name="description" content="([^"]+)"', INDEX).group(1)
    assert 50 <= len(desc) <= 200 and "Staff Software Engineer" in desc


def test_one_h1_and_every_image_has_alt():
    p = parse(INDEX)
    # the print-only header has its own h1 (d-print-block); the screen page has exactly one
    assert sum(1 for t, a in p.tags if t == "h1") <= 2
    assert all("alt" in a for t, a in p.tags if t == "img")


def test_no_js_fallbacks_match_the_experience_timeline():
    assert 'id="statCloudExp">10+<' in INDEX and 'id="cloudExp">~10<' in INDEX
    assert "yearsFrom('2016-06-01')" in INDEX and 'id="statOverallExp">16+<' in INDEX


def test_gyaan_is_featured_with_public_links_and_no_unbuilt_claims():
    card = INDEX[INDEX.index("<!-- Project Gyaan"):INDEX.index("<!-- Trading Agent")]
    assert "https://github.com/sharmaabhineet/gyaan" in card and "#start-here" in card
    assert "early stage" in card and "not yet built" in card
    implemented = card[card.index("implemented today"):card.index("not yet built")]
    for planned in ("retrieval", "agents", "memory", "tool execution"):
        assert planned not in implemented.split("roadmap")[0].lower()


def test_crawlable_links_to_snapshot_pages_and_sitemap():
    assert 'href="writing.html"' in INDEX and "code.html" not in INDEX
    sm = (ROOT / "sitemap.xml").read_text()
    assert "/writing.html</loc>" in sm and "code.html" not in sm
    assert "Sitemap: https://portfolio.sharmaabhineet.com/sitemap.xml" in (ROOT / "robots.txt").read_text()


def test_internal_links_point_at_files_that_exist_or_are_generated():
    generated = {"writing.html", "posts.json"}
    for t, a in parse(INDEX).tags:
        href = a.get("href") or a.get("src")
        if not href or href.startswith(("http", "#", "mailto:", "data:", "/")) or t not in ("a", "link", "img", "script"):
            continue
        path = href.split("#")[0].split("?")[0]
        assert path in generated or (ROOT / path).exists() or path == "scripts/config.js", href


def test_feed_text_is_escaped_before_it_reaches_the_page():
    js = INDEX[INDEX.index("function esc(v)"):]
    for raw in ("+ p.title +", "+ p.summary +", "+ t +"):
        assert raw not in js, raw


def test_github_summary_is_hand_written_in_the_page():
    wrap = INDEX[INDEX.index('id="github-summary-wrap"'):INDEX.index("<!-- Repo cards -->")]
    assert "multi-agent research orchestration platform" in wrap and "Project Gyaan" in wrap
    assert "Claude" not in wrap and "Bedrock" not in wrap
    assert "ai_summary" not in INDEX and "repos.json" not in INDEX


def test_repo_cards_are_static_and_public_only():
    grid = INDEX[INDEX.index('id="repos-grid"'):INDEX.index("View all on GitHub")]
    assert "https://github.com/sharmaabhineet/gyaan" in grid and "resume-cloud-challenge" in grid
    assert "Loading" not in grid and "fa-lock" not in grid


def test_project_pages_have_canonical_and_previews():
    for slug in ("ask-my-docs", "trading-agent"):
        page = (ROOT / "projects" / f"{slug}.html").read_text()
        assert f'<link rel="canonical" href="https://portfolio.sharmaabhineet.com/projects/{slug}.html" />' in page
        assert 'property="og:title"' in page and 'property="og:description"' in page


def test_resume_pdf_is_served_as_pdf():
    tf = (ROOT / "infra" / "s3-object-upload.tf").read_text()
    assert '"application/pdf"' in tf
