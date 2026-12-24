import os
import json
import pytest
from src.monitor import LiteratureMonitor

@pytest.fixture
def monitor():
    return LiteratureMonitor(provider="crossref")


def test_site_generation(monitor, tmp_path):
    dummy_papers = [
        {
            'title': 'Test Paper Alpha',
            'authors': ['Author One', 'Author Two'],
            'doi': '10.1038/s41394-026-00748-y',
            'trl': 5,
            'keywords': ['EMG', 'prosthetics'],
            'summary': 'Summary for test paper alpha.',
            'category': 'EMG Decoding on Spinal Cord Injured Patients'
        },
        {
            'title': 'Test Paper Beta',
            'authors': ['Author Three'],
            'doi': '10.3390/cells10081886',
            'trl': 2,
            'keywords': ['intracortical'],
            'summary': 'Summary for test paper beta.',
            'category': 'Intracortical Decoding on Hand and Finger Kinematics'
        }
    ]

    out_dir = str(tmp_path)
    total_count = monitor.generate_site(new_papers=dummy_papers, output_dir=out_dir)
    assert total_count >= 2

    index_file = os.path.join(out_dir, 'index.html')
    update_file = os.path.join(out_dir, 'update.json')
    rss_file = os.path.join(out_dir, 'feed.xml')

    assert os.path.exists(index_file)
    assert os.path.exists(update_file)
    assert os.path.exists(rss_file)

    with open(index_file, 'r', encoding='utf-8') as f:
        html = f.read()

    assert "Test Paper Alpha" in html
    assert "Test Paper Beta" in html
    assert 'data-title-raw="Test Paper Alpha"' in html
    assert "analytics-drawer" in html
    assert "modality-pill" in html
    assert "related-paper-link" in html
    assert "data-bs-theme" in html
    assert "copy-bibtex-btn" in html
    assert "btn-filter" in html
    assert "export-bibtex-btn" in html
    assert "saved-filter-btn" in html
    assert "oa-filter-btn" in html
    assert "card-stat-oa" in html
    assert "star-btn" in html
    assert "feed.xml" in html
    assert "evidence-matrix-table" in html
    assert "view-table-btn" in html
    assert "velocity-desc" in html
    assert "rec-desc" in html
    assert "tldr-box" in html
    assert "connectedpapers.com" in html

    with open(update_file, 'r', encoding='utf-8') as f:
        update_data = json.load(f)

    assert update_data['total_count'] >= 2
    assert "categories" in update_data
    assert "trl_buckets" in update_data
    assert "total_citations" in update_data


def test_create_archive_file_merges_same_day_runs(monitor, tmp_path):
    arch_dir = str(tmp_path)
    p1 = [{
        'title': 'First Run Paper',
        'authors': ['Alice Smith'],
        'doi': '10.1000/first.1',
        'trl': 4,
        'keywords': ['EMG'],
        'summary': 'First run summary.',
        'pdf_url': 'https://example.org/first.pdf'
    }]
    p2 = [{
        'title': 'Second Run Paper',
        'authors': ['Bob Jones'],
        'doi': '10.1000/second.2',
        'trl': 6,
        'keywords': ['BCI'],
        'summary': 'Second run summary.'
    }]

    f1 = monitor._create_archive_file(p1, archive_dir=arch_dir)
    f2 = monitor._create_archive_file(p2, archive_dir=arch_dir)
    assert f1 == f2

    with open(f2, 'r', encoding='utf-8') as f:
        content = f.read()

    parsed = monitor._parse_archive_markdown(content)
    dois = {p['doi'] for p in parsed}
    assert '10.1000/first.1' in dois
    assert '10.1000/second.2' in dois


def test_site_autoescaping_security_and_preserve_new_count(monitor, tmp_path):
    from datetime import datetime

    out_dir = str(tmp_path)
    today_iso = datetime.now().isoformat()
    with open(os.path.join(out_dir, 'update.json'), 'w', encoding='utf-8') as f:
        json.dump({"timestamp": today_iso, "new_count": 7, "total_count": 1}, f)

    evil_paper = [{
        'title': 'Paper "Quoted" <script>alert(1)</script>',
        'authors': ['Alice <One>', 'Bob Two'],
        'doi': '10.1000/xss.test',
        'trl': 4,
        'keywords': ['EMG', '<b>bold</b>'],
        'summary': 'ABSTRACT Uses **neural decoding** and <img src=x onerror=alert(2)> [1].',
        'category': 'Stimulating peripheral nerve to enable hand and/or finger control'
    }]

    monitor.generate_site(new_papers=evil_paper, output_dir=out_dir)
    with open(os.path.join(out_dir, 'index.html'), 'r', encoding='utf-8') as f:
        html = f.read()

    # Inline SVG favicon present
    assert 'rel="icon" type="image/svg+xml"' in html
    # Jinja2 autoescaping active without double-escaping quotes
    assert "<script>alert(1)</script>" not in html
    assert "<img src=x onerror=alert(2)>" not in html
    assert "&amp;quot;" not in html
    assert "**neural decoding**" not in html
    assert "Hand and/or Finger Control" in html
    assert 'data-category-raw="Stimulating Peripheral Nerve to Enable Hand and/or Finger Control"' in html
    assert "And/or" not in "".join(
        line for line in html.splitlines() if "data-category-raw=" in line or "data-category=" in line
    )
    # <=2017 filter logic and safe DOM indicator construction present
    assert "selectedPubYear === '≤2017'" in html
    assert "activeModalityIndicator.innerHTML" not in html
    assert "activeYearIndicator.innerHTML" not in html
    assert "createTextNode" in html

    # preserve_new_count preserves same-day new_count when regenerating with new_papers=[]
    with open(os.path.join(out_dir, 'update.json'), 'w', encoding='utf-8') as f:
        json.dump({"timestamp": today_iso, "new_count": 5, "total_count": 10}, f)
    monitor.generate_site(new_papers=[], output_dir=out_dir, preserve_new_count=True)
    with open(os.path.join(out_dir, 'update.json'), 'r', encoding='utf-8') as f:
        preserved = json.load(f)
    assert preserved['new_count'] == 5


