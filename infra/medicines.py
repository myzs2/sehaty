# The medicine engine (Egyptian medicines, interactions, allergies, substitutes). It is a copy of the graduation
# project's engine in infra/drug_engine. Its files read "data/..." from their own folder, so we import them from there.

import os
import sys

from infra import config

engine = {}

# The engine's data (DrugBank-derived pairs, an Egyptian catalogue) may not be shared publicly, so it is not in GitHub or
# in the Docker image. Without it the medicine agent says the check is not available, and the rest of the board works.
DATA_FILE = os.path.join(config.DRUG_ENGINE_FOLDER, "data", "conflicts.parquet")


def available():
    return os.path.exists(DATA_FILE)


def load():
    if "check" in engine:
        return
    our_folder = os.getcwd()
    os.chdir(config.DRUG_ENGINE_FOLDER)
    sys.path.append(config.DRUG_ENGINE_FOLDER)
    try:
        import check
        import search
        import substitute
    finally:
        os.chdir(our_folder)
    engine["check"] = check
    engine["search"] = search
    engine["substitute"] = substitute


# the profile (Pydantic) -> the dictionary the engine reads
def person_dict(profile):
    return {
        "age_years": profile.age_years,
        "sex": profile.sex,
        "pregnant": profile.pregnant,
        "breastfeeding": None,
        "conditions": list(profile.conditions),
        "medicines": list(profile.medicines),
        "allergies": list(profile.allergies),
    }


def find(name):
    load()
    name = name.replace("ک", "ك").replace("ی", "ي")
    return engine["search"].find_medicine(name)


# names = the new medicines in the message. Returns the engine's result dictionary
def check_medicines(names, profile, foods):
    load()
    found = []
    for name in names:
        result = find(name)
        result["written"] = name
        found.append(result)
    return engine["check"].check_medicines(found, person_dict(profile), foods)


def compare_substitute(prescribed, other, profile):
    load()
    first = find(prescribed)
    first["written"] = prescribed
    second = find(other)
    second["written"] = other
    return engine["substitute"].compare_substitute(first, second, person_dict(profile))
