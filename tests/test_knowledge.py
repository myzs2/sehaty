# The library search with the real models (downloads them once, about 550 MB). Run alone with:  pytest tests/test_knowledge.py

from infra import knowledge


def test_finds_the_a1c_page():
    best = knowledge.search("What does an A1C of 6.1 percent mean?", "A1C result prediabetes")
    assert knowledge.has_answer(best)
    titles = []
    for chunk in best:
        titles.append(chunk["title"])
    assert "A1C" in titles


def test_no_answer_for_nonsense():
    best = knowledge.search("How do I repair the gearbox of a 1990 tractor?", "tractor gearbox repair")
    assert not knowledge.has_answer(best)
