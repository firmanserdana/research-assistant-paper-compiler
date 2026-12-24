import pytest
from src.monitor import LiteratureMonitor

@pytest.fixture
def monitor():
    return LiteratureMonitor(provider="crossref")


def test_validate_valid_paper(monitor):
    paper = {
        'title': 'A Valid Biorobotics Paper Title',
        'authors': ['Jane Doe', 'John Smith'],
        'doi': '10.1038/s41394-026-00748-y',
        'trl': 3,
        'keywords': ['EMG', 'Robotics']
    }
    assert monitor._validate(paper) is True


def test_validate_rejects_missing_title(monitor):
    paper = {
        'title': '',
        'authors': ['Jane Doe'],
        'doi': '10.1038/s41394-026-00748-y',
        'trl': 3
    }
    assert monitor._validate(paper) is False


def test_validate_rejects_missing_doi(monitor):
    paper = {
        'title': 'A Valid Title Here',
        'authors': ['Jane Doe'],
        'doi': 'Not available',
        'trl': 3
    }
    assert monitor._validate(paper) is False


def test_validate_rejects_placeholder_authors(monitor):
    paper = {
        'title': 'A Valid Title Here',
        'authors': ['Not specified in search results'],
        'doi': '10.1038/s41394-026-00748-y',
        'trl': 3
    }
    assert monitor._validate(paper) is False


def test_clean_jats_abstract(monitor):
    raw = "<jats:p>This study investigated <jats:italic>in vivo</jats:italic> neural interfaces &amp; prosthetics.</jats:p>"
    clean = monitor._clean_jats_abstract(raw)
    assert "<jats" not in clean
    assert "</jats" not in clean
    assert "&amp;" not in clean
    assert "in vivo neural interfaces & prosthetics." in clean


def test_normalize_category(monitor):
    assert monitor._normalize_category("Emg decoding on spinal cord injured patients") == "EMG Decoding on Spinal Cord Injured Patients"
    assert monitor._normalize_category("intracortical decoding on hand and finger kinematics") == "Intracortical Decoding on Hand and Finger Kinematics"
    assert monitor._normalize_category("") == "General Biorobotics"
    assert monitor._normalize_category(None) == "General Biorobotics"


def test_title_similarity_matching():
    from verify_dois import compute_title_similarity
    t1 = "Fusion of EEG and EMG signals for detecting pre-movement intentions in sitting and standing"
    t2 = "Fusion of EEG and EMG signals for detecting pre-movement intention of sitting and standing in healthy individuals and patients with spinal cord injury"
    sim = compute_title_similarity(t1, t2)
    assert sim >= 0.70

    # Test hallucinated mismatch (e.g. soil mechanics vs neural prosthetics)
    fake_t = "Estimation of soil water characteristics using neural networks"
    sim_fake = compute_title_similarity(t1, fake_t)
    assert sim_fake < 0.40


def test_is_relevant_to_biorobotics(monitor):
    assert monitor._is_relevant_to_biorobotics(
        "Surface EMG in Subacute and Chronic Care after Traumatic Spinal Cord Injuries",
        "Examines surface electromyography and motor recovery."
    ) is True
    assert monitor._is_relevant_to_biorobotics(
        "Intracortical neural decoding of dexterous finger kinematics",
        "Brain-computer interface for prosthetic hand control."
    ) is True
    # Off-topic clinical case reports must be rejected
    assert monitor._is_relevant_to_biorobotics(
        "Assessment of Spinal Cord Injured Patients' Adherence toward Clean Intermittent Self-Catheterization",
        "Clinical survey on urinary self-catheterization."
    ) is False
    assert monitor._is_relevant_to_biorobotics(
        "Venous flap for immediate reconstruction of finger soft tissue defect",
        "Surgical reconstruction of finger trauma."
    ) is False
    assert monitor._is_relevant_to_biorobotics(
        "Using midodrine to accelerate weaning of intravenous vasopressors in acute spinal cord injured patients",
        "Retrospective ICU study."
    ) is False


def test_clean_citation_artifacts(monitor):
    raw = "High-density EMG decoding achieved 94.2% accuracy [1][2] in tetraplegic participants [3, 4]."
    cleaned = monitor._clean_citation_artifacts(raw)
    assert "[1]" not in cleaned
    assert "[3, 4]" not in cleaned
    assert "94.2% accuracy in tetraplegic participants." in cleaned


def test_estimate_trl_from_evidence(monitor):
    # Literature review -> TRL 2
    assert monitor._estimate_trl("A Literature Review of Soft Robotic Gloves", "Scoping review of soft actuators.") == 2
    # Closed-loop human prosthesis in amputees -> TRL 6
    assert monitor._estimate_trl(
        "Closed-loop bionic hand with biomimetic sensory feedback in amputees",
        "Demonstrated real-time prosthetic control in human participants with upper-limb amputation."
    ) == 6
    # Take-home clinical trial -> TRL 7
    assert monitor._estimate_trl(
        "Long-term home use of a peripheral nerve interface in amputees",
        "Take-home clinical trial during daily life activities."
    ) == 7
    # Preserve explicit high TRL (> 2)
    assert monitor._estimate_trl("Any title", "Any summary", current_trl=8) == 8


def test_extract_modalities_and_related_papers(monitor):
    p1 = {
        "title": "High-density surface EMG decoding in tetraplegic spinal cord injured patients",
        "summary": "Convolutional neural network for myoelectric hand control.",
        "keywords": ["sEMG", "spinal cord injury", "deep learning"],
        "category": "EMG Decoding on Spinal Cord Injured Patients",
        "doi": "10.1000/test1",
        "trl": 6
    }
    p2 = {
        "title": "Surface electromyography motor unit decomposition after spinal cord injury",
        "summary": "Real-time sEMG decoding in patients with tetraplegia.",
        "keywords": ["sEMG", "spinal cord injury", "motor units"],
        "category": "EMG Decoding on Spinal Cord Injured Patients",
        "doi": "10.1000/test2",
        "trl": 5
    }
    p1["modalities"] = monitor._extract_modalities(p1)
    p2["modalities"] = monitor._extract_modalities(p2)
    assert "Human / Clinical" in p1["modalities"]
    assert "Surface / HD-sEMG" in p1["modalities"]

    monitor._compute_related_papers([p1, p2], top_k=2)
    assert len(p1["related_papers"]) == 1
    assert p1["related_papers"][0]["doi"] == "10.1000/test2"


def test_reconstruct_openalex_abstract(monitor):
    inv = {"Neural": [0], "decoding": [1], "enables": [2], "dexterous": [3], "control.": [4]}
    assert monitor._reconstruct_openalex_abstract(inv) == "Neural decoding enables dexterous control."


def test_extract_tldr_prioritizes_key_findings(monitor):
    paper = {
        "title": "Real-time HD-sEMG decoding for tetraplegia",
        "summary": (
            "Spinal cord injury impairs hand function in millions of people worldwide. "
            "We demonstrate a high-density surface EMG decoder that achieves 96.4% finger classification accuracy across 8 tetraplegic patients. "
            "Future work will expand to home settings."
        ),
    }
    tldr = monitor._extract_tldr(paper)
    assert "96.4%" in tldr
    assert len(tldr) <= 200


def test_semanticscholar_provider_initialization():
    s2_monitor = LiteratureMonitor(provider="semanticscholar")
    assert s2_monitor.provider == "semanticscholar"
    assert s2_monitor.client is None


def test_clean_jats_abstract_strips_title_and_fixes_punctuation(monitor):
    raw = "<jats:title>Abstract</jats:title><jats:p>Objective . Decoding continuous hand kinematics &amp; grasping.</jats:p>"
    clean = monitor._clean_jats_abstract(raw)
    assert not clean.lower().startswith("abstract")
    assert "Objective." in clean
    assert "Objective ." not in clean
    assert "kinematics & grasping." in clean


def test_clean_summary_text_strips_markdown_and_abstract_prefix(monitor):
    raw = "ABSTRACT This paper uses an **LSTM-based model** and __attention__ for decoding [1][2, 3] ."
    clean = monitor._clean_summary_text(raw)
    assert "**" not in clean
    assert "__" not in clean
    assert not clean.lower().startswith("abstract")
    assert "[1]" not in clean
    assert "[2, 3]" not in clean
    assert "LSTM-based model" in clean
    assert clean.endswith("decoding.")


def test_truncate_text_word_boundary(monitor):
    text = "Here we propose a dual-mode sensor that integrates resistive strain sensing and capacitive pressure sensing."
    truncated = monitor._truncate_text(text, 85)
    assert truncated.endswith("...")
    assert not truncated.endswith("pre...")
    assert truncated.startswith("Here we propose")
    assert len(truncated) <= 88
    assert monitor._truncate_text("Short text", 85) == "Short text"


def test_normalize_category_preserves_and_or(monitor):
    assert (
        monitor._normalize_category("Stimulating peripheral nerve to enable hand and/or finger control")
        == "Stimulating Peripheral Nerve to Enable Hand and/or Finger Control"
    )


def test_verify_doi_handles_429_as_transient_and_404_as_false(monitor):
    from unittest.mock import MagicMock, patch

    resp_429 = MagicMock(status_code=429, headers={})
    resp_404 = MagicMock(status_code=404, headers={})

    with patch("src.monitor.requests.get", return_value=resp_429), patch("src.monitor.time.sleep"):
        assert monitor._verify_doi("10.1038/s41394-026-00748-y", expected_title="Any Title") is True

    with patch("src.monitor.requests.get", return_value=resp_404), patch("src.monitor.time.sleep"):
        assert monitor._verify_doi("10.1038/nonexistent-doi-0000") is False


def test_exhausted_ai_provider_disables_llm_and_falls_back_to_openalex(monkeypatch):
    from unittest.mock import MagicMock, patch

    monkeypatch.setenv("PPLX_API_KEY", "fake-key")
    mock_client = MagicMock()
    err = RuntimeError("Error code: 401 - You exceeded your current quota")
    mock_client.chat.completions.create.side_effect = err

    with patch.object(LiteratureMonitor, "_get_client", return_value=mock_client):
        ai_monitor = LiteratureMonitor(provider="perplexity", dry_run=True, skip_zotero=True)

    ai_monitor.search_terms = ["Intracortical decoding", "EMG decoding"]
    sample_oa = (
        "Title: Chronic Intracortical Finger Decoding\n"
        "Authors: Alice Smith; Bob Jones\n"
        "DOI: 10.1088/1741-2552/test001\n"
        "TRL: 4\n"
        "Keywords: intracortical, decoding\n"
        "Summary: Demonstrates stable finger decoding.\n"
    )

    with patch.object(ai_monitor, "_openalex_search", return_value=sample_oa) as mock_oa, \
         patch.object(ai_monitor, "_verify_doi") as mock_verify:
        term1, res1 = ai_monitor._deep_research_query("Intracortical decoding")
        assert term1 == "Intracortical decoding"
        assert "10.1088/1741-2552/test001" in res1
        assert ai_monitor._llm_disabled is True
        assert mock_client.chat.completions.create.call_count == 1

        # Second call skips disabled LLM immediately
        term2, res2 = ai_monitor._deep_research_query("EMG decoding")
        assert term2 == "EMG decoding"
        assert mock_client.chat.completions.create.call_count == 1
        assert mock_oa.call_count == 2

        parsed = ai_monitor._parse_response(res1, skip_remote_verify=True)
        assert len(parsed) == 1
        mock_verify.assert_not_called()

        # Summary generation must also skip disabled LLM
        summary = ai_monitor._generate_paper_summary(parsed[0])
        assert summary == "Demonstrates stable finger decoding."
        assert mock_client.chat.completions.create.call_count == 1
