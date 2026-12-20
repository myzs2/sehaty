# Reviewer: the last step. It checks every English quote against its source text (code, not a model), removes the
# citations it cannot prove, and applies the business rules (core/rules.py) to make the final decision.

from core import rules


def simple(text):
    clean = ""
    for letter in text.lower():
        if letter.isalnum():
            clean = clean + letter
        else:
            clean = clean + " "
    return " ".join(clean.split())


# quotes = [{"source": 1, "quote": "..."}] from the chair. Returns (checked citations, bad quotes)
def check_quotes(quotes, reports):
    sources = {}
    citations = {}
    for report in reports:
        if report.agent != "knowledge":
            continue
        for place in range(len(report.citations)):
            citation = report.citations[place]
            sources[citation.number] = simple(report.findings[place])
            citations[citation.number] = citation

    checked = []
    bad = []
    used = []
    for item in quotes:
        if not isinstance(item, dict):
            continue
        number = item.get("source")
        quote = str(item.get("quote", ""))
        if number in sources and len(simple(quote)) > 10 and simple(quote) in sources[number]:
            if number not in used:
                citation = citations[number].model_copy()
                citation.quote = quote
                checked.append(citation)
                used.append(number)
        else:
            bad.append(item)
    return checked, bad


# other citations (medicine warnings, lab ranges) are written by code, so they are kept as they are
def code_citations(reports):
    kept = []
    for report in reports:
        if report.agent in ["medicine", "lab"]:
            for citation in report.citations:
                kept.append(citation)
    return kept


# a library source named in the answer as [n] is shown too, even when its quote was not proven
def named_citations(answer, reports, checked):
    have = []
    for citation in checked:
        have.append(citation.number)
    named = []
    for report in reports:
        if report.agent != "knowledge":
            continue
        for citation in report.citations:
            if "[" + str(citation.number) + "]" in answer and citation.number not in have:
                named.append(citation)
    return named


def run(triage, plan, reports, quotes, answer):
    checked, bad = check_quotes(quotes, reports)
    decision = rules.decide(triage, plan, reports, bad)
    citations = checked + named_citations(answer, reports, checked)
    citations.sort(key=citation_number)
    return citations + code_citations(reports), bad, decision


def citation_number(citation):
    return citation.number
