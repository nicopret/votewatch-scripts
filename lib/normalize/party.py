import re
import unicodedata
from typing import Any


PARTY_DEFINITIONS = {
    "labour": {
        "label": "Labour",
        "aliases": {
            "lab",
            "labour",
            "labour party",
            "labour and co operative party",
            "labour and cooperative party",
        },
    },
    "conservative": {
        "label": "Conservative",
        "aliases": {
            "con",
            "conservative",
            "conservatives",
            "conservative party",
            "conservative and unionist party",
            "tory",
            "tories",
        },
    },
    "libdem": {
        "label": "Liberal Democrat",
        "aliases": {
            "ld",
            "lib dem",
            "libdem",
            "liberal democrat",
            "liberal democrats",
        },
    },
    "snp": {
        "label": "SNP",
        "aliases": {
            "snp",
            "scottish national party",
        },
    },
    "green": {
        "label": "Green",
        "aliases": {
            "grn",
            "green",
            "green party",
            "green party of england and wales",
        },
    },
    "reform": {
        "label": "Reform UK",
        "aliases": {
            "ref",
            "reform",
            "reform uk",
            "ruk",
        },
    },
    "plaid": {
        "label": "Plaid Cymru",
        "aliases": {
            "pc",
            "plaid",
            "plaid cymru",
        },
    },
    "dup": {
        "label": "DUP",
        "aliases": {
            "dup",
            "democratic unionist party",
        },
    },
    "sinn_fein": {
        "label": "Sinn F\u00e9in",
        "aliases": {
            "sf",
            "sinn fein",
            "sinn fein the republican party",
        },
    },
    "sdlp": {
        "label": "SDLP",
        "aliases": {
            "sdlp",
            "social democratic and labour party",
        },
    },
    "uup": {
        "label": "UUP",
        "aliases": {
            "uup",
            "ulster unionist party",
        },
    },
    "alliance": {
        "label": "Alliance",
        "aliases": {
            "alliance",
            "alliance party",
            "alliance party of northern ireland",
            "apni",
        },
    },
    "independent": {
        "label": "Independent",
        "aliases": {
            "ind",
            "independent",
            "independents",
        },
    },
    "speaker": {
        "label": "Speaker",
        "aliases": {
            "speaker",
            "spk",
            "the speaker seeking re election",
            "speaker seeking re election",
        },
    },
    "other": {
        "label": "Other",
        "aliases": {
            "other",
            "unknown",
        },
    },
}

NORMALIZED_PARTY_LOOKUP = {
    alias: {"party": party, "partyLabel": definition["label"]}
    for party, definition in PARTY_DEFINITIONS.items()
    for alias in definition["aliases"]
}


def normalize_party_key(value: Any) -> str | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    if not text:
        return None
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    normalized = re.sub(r"[^\w\s]", " ", normalized.lower())
    normalized = re.sub(r"[_\s]+", " ", normalized).strip()
    return normalized or None


def normalize_party(raw_party: str | None, raw_abbreviation: str | None = None) -> dict[str, str | None]:
    raw_value = raw_party if raw_party not in (None, "") else raw_abbreviation
    for candidate in (raw_abbreviation, raw_party):
        normalized_key = normalize_party_key(candidate)
        if not normalized_key:
            continue
        if normalized_key in NORMALIZED_PARTY_LOOKUP:
            normalized = NORMALIZED_PARTY_LOOKUP[normalized_key]
            return {
                "party": normalized["party"],
                "partyLabel": normalized["partyLabel"],
                "rawParty": str(raw_value).strip() if raw_value not in (None, "") else None,
            }

    raw_display = str(raw_value).strip() if raw_value not in (None, "") else None
    return {
        "party": "other",
        "partyLabel": raw_display or PARTY_DEFINITIONS["other"]["label"],
        "rawParty": raw_display,
    }
