import subprocess
import sys
import pytest

from playwright.sync_api import Error as PlaywrightError
from psych_defgen.apa_dictionary import launch_chromium
from unittest.mock import MagicMock
from psych_defgen.pubmed_search import fetch_pubmed_metadata
from psych_defgen.extract_definition_candidates import split_sentences
from unittest.mock import patch
from psych_defgen.select_definition_sentence import (
    select_best_definition_sentence,
)


def test_selects_explicit_definition():
    items = [
        {
            "text": (
                "Loneliness is defined as a distressing "
                "feeling resulting from unmet social needs."
            ),
            "score": 0.9,
        }
    ]

    definition, _, _, _ = select_best_definition_sentence(
        "loneliness", items
    )

    assert definition is not None
    assert definition.startswith("Loneliness is defined as")


def test_rejects_non_definition():
    items = [
        {
            "text": (
                "Loneliness was examined as a predictor "
                "of health outcomes."
            ),
            "score": 0.9,
        }
    ]

    with patch(
        "psych_defgen.select_definition_sentence.select_definition_with_llm",
        return_value=(None, None, None),
    ):
        definition, _, _, _ = select_best_definition_sentence(
            "loneliness", items
        )

    assert definition is None


def test_selects_definition_with_the_prefix():
    items = [
        {
            "text": (
                "The social environment refers to the relationships, "
                "culture, and society that individuals interact with."
            ),
            "score": 0.9,
        }
    ]

    definition, _, _, _ = select_best_definition_sentence(
        "social environment", items
    )

    assert definition is not None
    assert definition.startswith(
        "The social environment refers to"
    )


def test_rejects_noisy_non_definition():
    items = [
        {
            "text": (
                "Social environment support affecting loneliness "
                "in older adults and community involvement."
            ),
            "score": 0.9,
        }
    ]

    with patch(
        "psych_defgen.select_definition_sentence.select_definition_with_llm",
        return_value=(None, None, None),
    ):
        definition, _, _, _ = select_best_definition_sentence(
            "social environment", items
        )

    assert definition is None


def test_selects_was_defined_as_definition():
    items = [
        {
            "text": (
                "Living status was defined as either independent "
                "(home) or assisted (nursing home, assisted living "
                "facility, rehabilitation facility)."
            ),
            "score": 0.7053,
        }
    ]

    definition, _, _, _ = select_best_definition_sentence(
        "living status", items
    )

    assert definition is not None
    assert definition.startswith(
        "Living status was defined as"
    )


def test_selects_plural_definition_for_singular_term():
    items = [
        {
            "text": (
                "Psychosocial factors have been defined as "
                "characteristics or facets that influence an "
                "individual psychologically and/or socially."
            ),
            "score": 0.8446,
        }
    ]

    definition, _, _, _ = select_best_definition_sentence(
        "psychosocial factor", items
    )

    assert definition is not None
    assert definition.startswith(
        "Psychosocial factors have been defined as"
    )

def test_preserves_definition_source():
    items = [
        {
            "text": (
                "Loneliness is defined as a distressing "
                "feeling resulting from unmet social needs."
            ),
            "score": 0.9,
            "title": "Example article",
            "pmid": "12345678",
            "source": "PMC",
        }
    ]

    definition, method, source, usage = (
        select_best_definition_sentence("loneliness", items)
    )

    assert definition is not None
    assert method == "pattern"
    assert source == items[0]
    assert source["pmid"] == "12345678"
    assert source["title"] == "Example article"

def test_preserves_author_citation():
    text = (
        "Social isolation refers to a lack of social contact "
        "(Steptoe et al. 2013:5797). "
        "Loneliness is a distinct construct."
    )

    sentences = split_sentences(text)

    assert len(sentences) == 2
    assert sentences[0].endswith("(Steptoe et al. 2013:5797).")

def test_fetch_pubmed_metadata(monkeypatch):
    records = {
        "PubmedArticle": [
            {
                "MedlineCitation": {
                    "PMID": "12345678",
                    "Article": {
                        "AuthorList": [
                            {
                                "ForeName": "Jane",
                                "LastName": "Smith",
                            }
                        ],
                        "Journal": {
                            "Title": "Example Journal",
                            "JournalIssue": {
                                "PubDate": {"Year": "2025"}
                            },
                        },
                    },
                }
            }
        ]
    }

    monkeypatch.setattr(
        "psych_defgen.pubmed_search.configure_entrez",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.efetch",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.read",
        MagicMock(return_value=records),
    )

    result = fetch_pubmed_metadata(["12345678"])

    assert result["12345678"]["authors"] == ["Jane Smith"]
    assert result["12345678"]["journal"] == "Example Journal"
    assert result["12345678"]["year"] == "2025"

def test_fetch_pubmed_metadata_missing_fields(monkeypatch):
    records = {
        "PubmedArticle": [
            {
                "MedlineCitation": {
                    "PMID": "12345678",
                    "Article": {},
                }
            }
        ]
    }

    monkeypatch.setattr(
        "psych_defgen.pubmed_search.configure_entrez",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.efetch",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.read",
        MagicMock(return_value=records),
    )

    result = fetch_pubmed_metadata(["12345678"])

    assert result["12345678"]["authors"] == []
    assert result["12345678"]["journal"] is None
    assert result["12345678"]["year"] is None

def test_fetch_pubmed_metadata_medline_date(monkeypatch):
    records = {
        "PubmedArticle": [
            {
                "MedlineCitation": {
                    "PMID": "12345678",
                    "Article": {
                        "Journal": {
                            "Title": "Example Journal",
                            "JournalIssue": {
                                "PubDate": {
                                    "MedlineDate": "2024 Jan-Feb"
                                }
                            },
                        }
                    },
                }
            }
        ]
    }

    monkeypatch.setattr(
        "psych_defgen.pubmed_search.configure_entrez",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.efetch",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.read",
        MagicMock(return_value=records),
    )

    result = fetch_pubmed_metadata(["12345678"])

    assert result["12345678"]["year"] == "2024"

def test_fetch_pubmed_metadata_collective_author(monkeypatch):
    records = {
        "PubmedArticle": [
            {
                "MedlineCitation": {
                    "PMID": "12345678",
                    "Article": {
                        "AuthorList": [
                            {
                                "CollectiveName": "Example Research Group"
                            }
                        ]
                    },
                }
            }
        ]
    }

    monkeypatch.setattr(
        "psych_defgen.pubmed_search.configure_entrez",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.efetch",
        MagicMock(),
    )
    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.read",
        MagicMock(return_value=records),
    )

    result = fetch_pubmed_metadata(["12345678"])

    assert result["12345678"]["authors"] == [
        "Example Research Group"
    ]

def test_fetch_pubmed_metadata_empty_input(monkeypatch):
    mock_fetch = MagicMock()

    monkeypatch.setattr(
        "psych_defgen.pubmed_search.Entrez.efetch",
        mock_fetch,
    )

    assert fetch_pubmed_metadata([]) == {}

    mock_fetch.assert_not_called()

def test_chromium_already_installed():
    playwright = MagicMock()
    browser = MagicMock()
    playwright.chromium.launch.return_value = browser

    with patch(
        "psych_defgen.apa_dictionary.subprocess.run"
    ) as mock_install:
        result = launch_chromium(playwright)

    assert result is browser
    mock_install.assert_not_called()
    playwright.chromium.launch.assert_called_once_with(
        headless=True
    )

def test_chromium_automatic_installation():
    playwright = MagicMock()
    browser = MagicMock()

    playwright.chromium.launch.side_effect = [
        PlaywrightError("Executable doesn't exist"),
        browser,
    ]

    with patch(
        "psych_defgen.apa_dictionary.subprocess.run"
    ) as mock_install:
        result = launch_chromium(playwright)

    assert result is browser

    mock_install.assert_called_once_with(
        [
            sys.executable,
            "-m",
            "playwright",
            "install",
            "chromium",
        ],
        check=True,
        timeout=600,
    )

    assert playwright.chromium.launch.call_count == 2

def test_chromium_installation_failure():
    playwright = MagicMock()

    playwright.chromium.launch.side_effect = (
        PlaywrightError("Executable doesn't exist")
    )

    with patch(
        "psych_defgen.apa_dictionary.subprocess.run",
        side_effect=subprocess.CalledProcessError(
            1, "playwright install chromium"
        ),
    ) as mock_install:
        with pytest.raises(
            PlaywrightError,
            match="Automatic Chromium installation failed",
        ):
            launch_chromium(playwright)

    mock_install.assert_called_once()
    assert playwright.chromium.launch.call_count == 1

def test_chromium_unrelated_launch_error():
    playwright = MagicMock()

    playwright.chromium.launch.side_effect = (
        PlaywrightError("Browser launch failed")
    )

    with patch(
        "psych_defgen.apa_dictionary.subprocess.run"
    ) as mock_install:
        with pytest.raises(
            PlaywrightError,
            match="Browser launch failed",
        ):
            launch_chromium(playwright)

    mock_install.assert_not_called()
    assert playwright.chromium.launch.call_count == 1

def test_llm_selection_retains_ranked_evidence():
    candidates = [
        {
            "text": f"Study {i} examined loneliness in older adults.",
            "pmid": str(i),
        }
        for i in range(15)
    ]

    ranked = [
        {
            "text": f"Research {i} discussed experiences of loneliness.",
            "score": 0.9 - i * 0.01,
            "pmid": str(100 + i),
        }
        for i in range(10)
    ]

    with patch(
        "psych_defgen.select_definition_sentence.select_definition_with_llm",
        return_value=(None, None, None),
    ) as mock_llm:
        select_best_definition_sentence(
            "loneliness",
            candidates + ranked,
            ranked_items=ranked,
        )

    mock_llm.assert_called_once()

    supplied_evidence = mock_llm.call_args.args[1]

    assert supplied_evidence[:10] == ranked
    assert supplied_evidence[10:] == candidates[:10]
    assert len(supplied_evidence) == 20

def test_llm_selection_removes_duplicate_evidence():
    candidate = {
        "text": "The study examined loneliness in older adults.",
        "pmid": "100",
    }

    ranked = [
        {
            **candidate,
            "score": 0.95,
        }
    ]

    additional_candidate = {
        "text": "Researchers investigated experiences of loneliness.",
        "pmid": "200",
    }

    candidates = [
        candidate,
        additional_candidate,
        additional_candidate.copy(),
        {"text": "", "pmid": "300"},
    ]

    with patch(
        "psych_defgen.select_definition_sentence.select_definition_with_llm",
        return_value=(None, None, None),
    ) as mock_llm:
        select_best_definition_sentence(
            "loneliness",
            candidates + ranked,
            ranked_items=ranked,
        )

    mock_llm.assert_called_once()

    supplied_evidence = mock_llm.call_args.args[1]

    assert len(supplied_evidence) == 2
    assert supplied_evidence[0] == ranked[0]
    assert supplied_evidence[1] == additional_candidate

def test_llm_selection_without_ranked_evidence():
    candidates = [
        {
            "text": f"Study {i} examined experiences of loneliness.",
            "pmid": str(i),
        }
        for i in range(15)
    ]

    with patch(
        "psych_defgen.select_definition_sentence.select_definition_with_llm",
        return_value=(None, None, None),
    ) as mock_llm:
        select_best_definition_sentence(
            "loneliness",
            candidates,
            ranked_items=[],
        )

    mock_llm.assert_called_once()

    supplied_evidence = mock_llm.call_args.args[1]

    assert len(supplied_evidence) == 10
    assert supplied_evidence == candidates[:10]

def test_search_pmc_exact_phrase(monkeypatch):
    from psych_defgen.get_pmc_articles import search_pmc

    mock_handle = MagicMock()

    mock_search = MagicMock(
        return_value=mock_handle
    )

    monkeypatch.setattr(
        "psych_defgen.get_pmc_articles.configure_entrez",
        MagicMock(),
    )

    monkeypatch.setattr(
        "psych_defgen.get_pmc_articles.Entrez.esearch",
        mock_search,
    )

    monkeypatch.setattr(
        "psych_defgen.get_pmc_articles.Entrez.read",
        MagicMock(
            return_value={
                "IdList": ["10033781", "12798192"]
            }
        ),
    )

    result = search_pmc(
        "imposed solitude",
        max_results=100,
    )

    assert result == [
        "PMC10033781",
        "PMC12798192",
    ]

    mock_search.assert_called_once_with(
        db="pmc",
        term='"imposed solitude"',
        retmax=100,
        sort="relevance",
    )

    mock_handle.close.assert_called_once()

def test_get_pubmed_ids_with_missing_mapping(monkeypatch):
    from psych_defgen.get_pmc_articles import get_pubmed_ids

    mock_handle = MagicMock()
    mock_link = MagicMock(return_value=mock_handle)

    records = [
        [
            {
                "LinkSetDb": [
                    {
                        "LinkName": "pmc_pubmed",
                        "Link": [{"Id": "36968697"}],
                    }
                ]
            }
        ],
        [
            {
                "LinkSetDb": []
            }
        ],
    ]

    monkeypatch.setattr(
        "psych_defgen.get_pmc_articles.configure_entrez",
        MagicMock(),
    )

    monkeypatch.setattr(
        "psych_defgen.get_pmc_articles.Entrez.elink",
        mock_link,
    )

    monkeypatch.setattr(
        "psych_defgen.get_pmc_articles.Entrez.read",
        MagicMock(side_effect=records),
    )

    result = get_pubmed_ids([
        "PMC10033781",
        "PMC9996088",
    ])

    assert result == {
        "PMC10033781": "36968697"
    }

    assert "PMC9996088" not in result

    assert mock_link.call_count == 2

    mock_link.assert_any_call(
        dbfrom="pmc",
        db="pubmed",
        id="10033781",
        linkname="pmc_pubmed",
    )

    mock_link.assert_any_call(
        dbfrom="pmc",
        db="pubmed",
        id="9996088",
        linkname="pmc_pubmed",
    )

    assert mock_handle.close.call_count == 2