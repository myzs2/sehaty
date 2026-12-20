# Lab ranges copied from MedlinePlus pages (data/knowledge/lab_ranges.csv, the link is in the last column).
# The code compares the numbers, never the model.

import csv

from infra import config

ranges = []


def load():
    if len(ranges) > 0:
        return
    file = open(config.LAB_RANGES_FILE, encoding="utf-8")
    for row in csv.DictReader(file):
        ranges.append(row)
    file.close()


# every number the user wrote: "التراكمي ٦.١ والصايم 130" -> [6.1, 130.0]
def numbers_in_text(text):
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    for place in range(10):
        text = text.replace(arabic_digits[place], str(place))
    text = text.replace("٫", ".")
    clean = ""
    for letter in text:
        if letter in "0123456789.":
            clean = clean + letter
        else:
            clean = clean + " "
    numbers = []
    for word in clean.split():
        try:
            numbers.append(float(word.strip(".")))
        except ValueError:
            pass
    return numbers


def groups_of(profile):
    if profile.age_years is not None and profile.age_years < 20:
        return ["all", "child"]
    groups = ["all", "adult"]
    if profile.sex == "male":
        groups.append("man")
    if profile.sex == "female":
        groups.append("woman")
    return groups


# returns the matching row of the file, or None when we have no range for this test
def find_row(test, value, profile):
    load()
    groups = groups_of(profile)
    for row in ranges:
        if row["test"].lower() != test.lower() or row["group"] not in groups:
            continue
        if row["from"] != "" and value < float(row["from"]):
            continue
        if row["below"] != "" and value >= float(row["below"]):
            continue
        return row
    return None


# lab = LabValue. Returns {"test", "value", "unit", "meaning", "url", "sure"}
def check_lab(lab, profile, message):
    result = {"test": lab.test, "value": lab.value, "unit": lab.unit, "meaning": "", "url": "", "sure": True}
    if lab.value not in numbers_in_text(message):          # the LLM may copy a number wrong: trust only what was written
        result["sure"] = False
        return result
    row = find_row(lab.test, lab.value, profile)
    if row is not None:
        if lab.unit is None or lab.unit.lower() == row["unit"].lower():
            result["meaning"] = row["meaning"]
            result["unit"] = row["unit"]
            result["url"] = row["url"]
    return result
