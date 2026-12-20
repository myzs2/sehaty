# Checks medicines against each other and against one person: medicines, diseases, foods, allergies, age, pregnancy.
# check_medicines(["بروفين"], {"age_years": 70, "conditions": ["ضغط"], "medicines": ["ماريفان"]}, ["ثوم"])
# The answer also says what was NOT checked. An empty level means "recorded, severity unknown".

import pandas as pd
from search import find_medicine, normalize, read_table

# the most serious first
LEVEL_ORDER = ["CONTRAINDICATED", "Major", "Moderate", "CAUTION", "Minor", ""]
# a cream or eye drops reach the blood less: one step down, but the warning always stays
LOWER_LEVEL = {"CONTRAINDICATED": "Major", "Major": "Moderate", "Moderate": "Minor", "CAUTION": "Minor", "Minor": "Minor", "": ""}
RISK_LEVEL = {"HIGH": "Major", "MODERATE": "Moderate", "LOW": "Minor"}
STATE_NAMES = {"PREGNANCY": "pregnancy", "LACTATION": "breastfeeding", "PEDIATRIC": "age under 18",
               "GERIATRIC": "age 65 or more", "RENAL_IMPAIRMENT": "kidney problems", "HEPATIC_IMPAIRMENT": "liver problems",
               "G6PD": "G6PD deficiency", "QT_RISK": "QT prolongation"}


# ---------- Part 1: load the conflicts ----------

conflicts = pd.read_parquet("data/conflicts.parquet").to_dict("list")
pair_conflict = {}      # ("Aspirin", "Warfarin") -> its row
conflicts_of = {}       # ("Ibuprofen", "drug_condition") -> its rows
for row in range(len(conflicts["kind"])):
    ingredient = conflicts["ingredient"][row]
    if conflicts["kind"][row] == "drug_drug":
        pair_conflict[(ingredient, conflicts["other"][row])] = row
        # the file has every pair once, so we add the other direction
        pair_conflict[(conflicts["other"][row], ingredient)] = row
    else:
        key = (ingredient, conflicts["kind"][row])
        if key not in conflicts_of:
            conflicts_of[key] = []
        conflicts_of[key].append(row)

linked_ingredients = set(read_table("data/ingredient_link.csv")["ingredient"])

family_rules = read_table("data/family_rules.csv").to_dict("records")
for rule in family_rules:
    rule["members"] = rule["members"].split("; ")

allergy_members = {}
allergy_words = {}
table = read_table("data/allergy_groups.csv")
for i in range(len(table)):
    allergy_members[table["group"][i]] = table["members"][i].split("; ")
    for word in table["patient_words"][i].split("; "):
        allergy_words[normalize(word)] = [table["group"][i]]
    allergy_words[normalize(table["group"][i])] = [table["group"][i]]

cross_rule = {}
table = read_table("data/allergy_cross.csv")
for i in range(len(table)):
    rule = {"risk": table["risk"][i], "note": table["note"][i]}
    cross_rule[(table["group_a"][i], table["group_b"][i])] = rule
    cross_rule[(table["group_b"][i], table["group_a"][i])] = rule

disease_words = {}      # "ضغط" -> ["hypertensive disorder", ...]
food_words = {}
state_words = {}
# the names inside the conflicts file are also words that we understand
for row in range(len(conflicts["kind"])):
    name = conflicts["other"][row].lower()
    if conflicts["kind"][row] in ["drug_condition", "side_effect"]:
        disease_words[normalize(name)] = [name]
    if conflicts["kind"][row] == "drug_food":
        food_words[normalize(name)] = [name]
table = read_table("data/arabic_words.csv")
for i in range(len(table)):
    names = table["english"][i].split("; ")
    for word in (table["arabic_words"][i] + "; " + table["english_words"][i]).split("; "):
        word = normalize(word)
        if word == "":
            continue
        if table["kind"][i] == "disease":
            disease_words[word] = names
        if table["kind"][i] == "food":
            food_words[word] = names
        if table["kind"][i] == "state":
            state_words[word] = names


# ---------- Part 2: small helpers ----------

def find_words(text, known_words):
    # "عندي ضغط وسكر" -> the names of both. The longest words first, so "ضغط واطي" is not read as "ضغط"
    text = normalize(text)
    if text in known_words:
        return known_words[text]
    parts = text.split()
    found = []
    for size in range(len(parts), 0, -1):
        start = 0
        while start + size <= len(parts):
            piece = " ".join(parts[start:start + size])
            names = known_words.get(piece, [])
            if names == [] and piece.startswith("ال"):
                names = known_words.get(piece[2:], [])
            if names == [] and piece.startswith("و"):
                names = known_words.get(piece[1:], [])
            if names == []:
                start = start + 1
                continue
            for name in names:
                if name not in found:
                    found.append(name)
            parts = parts[:start] + ["|"] + parts[start + size:]     # used: a shorter word must not use it again
    return found


def warning_order(warning):
    return [LEVEL_ORDER.index(warning["level"]), warning["detail"] == "", warning["title"]]


def add_warning(warnings, level, kind, title, detail, source):
    # the same title from two records = one warning: the higher level, its explanation, and both sources
    for old in warnings:
        if old["title"].lower() != title.lower():
            continue
        higher = LEVEL_ORDER.index(level) < LEVEL_ORDER.index(old["level"])
        if higher:
            old["level"] = level
        if detail != "" and (higher or old["detail"] == ""):
            old["detail"] = detail
        for name in source.split("; "):
            if name not in old["source"].split("; "):
                old["source"] = old["source"] + "; " + name
        return
    warnings.append({"level": level, "kind": kind, "title": title, "detail": detail, "source": source})


def level_for(level, medicines):
    for medicine in medicines:
        if medicine["local_or_systemic"] == "local":
            return LOWER_LEVEL[level]
    return level


def add_note(notes, note):
    if note not in notes:
        notes.append(note)


# ---------- Part 3: medicine with medicine ----------

def check_same_ingredient(first, second, warnings):
    for ingredient in first["ingredients"]:
        if ingredient not in second["ingredients"]:
            continue
        level = "Major"
        if first["local_or_systemic"] == "local" and second["local_or_systemic"] == "local":
            level = "Moderate"
        add_warning(warnings, level, "same_ingredient", ingredient + " is in both " + first["name"] + " and " + second["name"],
                    "Two products with the same active ingredient can mean a double amount of it.", "Egyptian products data")


def check_same_family(first, second, warnings):
    for a in first["ingredients"]:
        for b in second["ingredients"]:
            if a == b:
                continue
            for rule in family_rules:
                if a in rule["members"] and b in rule["members"]:
                    # the rules go from the narrow family to the wide one, so only the first one counts
                    if rule["risk"] != "IGNORE":
                        level = level_for(RISK_LEVEL[rule["risk"]], [first, second])
                        add_warning(warnings, level, "same_family",
                                    " + ".join(sorted([a, b])) + ": same family (" + rule["family"] + ")", rule["note"], "family rules")
                    break


def check_pair(first, second, warnings):
    for a in first["ingredients"]:
        for b in second["ingredients"]:
            row = pair_conflict.get((a, b))
            if a == b or row is None:
                continue
            level = level_for(conflicts["level"][row], [first, second])
            add_warning(warnings, level, "drug_drug", " + ".join(sorted([a, b])), conflicts["text"][row], conflicts["source"][row])


# ---------- Part 4: medicine with the person ----------

def records_about(ingredient, kind, names):
    rows = []
    for row in conflicts_of.get((ingredient, kind), []):
        if conflicts["other"][row] in names or conflicts["other"][row].lower() in names:
            rows.append(row)
    return rows


def check_condition(medicine, condition, warnings, side_effects):
    diseases = find_words(condition, disease_words)
    for ingredient in medicine["ingredients"]:
        title = ingredient + " with " + condition
        names = []
        for row in records_about(ingredient, "drug_condition", diseases):
            names.append(conflicts["other"][row])
        for row in records_about(ingredient, "drug_condition", diseases):
            # "thyroid problems" can mean several diseases, so we say which one is in the data: hyperthyroidism
            detail = "Recorded for: " + ", ".join(names[:4]) + ". " + conflicts["text"][row]
            if records_about(ingredient, "treats", diseases) != []:
                detail = detail + " The medicine is also recorded as a treatment for this condition: ask the doctor."
            level = level_for(conflicts["level"][row], [medicine])
            add_warning(warnings, level, "condition", title, detail.strip(), conflicts["source"][row])

        for row in records_about(ingredient, "side_effect", diseases):
            effect = {"medicine": medicine["name"], "ingredient": ingredient, "effect": conflicts["other"][row],
                      "detail": "Recorded as a possible side effect, frequency unknown.", "source": conflicts["source"][row]}
            if effect not in side_effects:
                side_effects.append(effect)


def check_state(medicine, state, words, warnings, not_checked):
    # words = what the person wrote ("kidney disease"), so the warning has the same title as the disease warning
    for ingredient in medicine["ingredients"]:
        rows = records_about(ingredient, "patient_state", [state])
        if state == "LACTATION":
            # DrugCentral writes breastfeeding as a disease, so its 241 records are in another place
            rows = rows + records_about(ingredient, "drug_condition", ["breastfeeding (mother)"])
        if rows == []:
            add_note(not_checked, ingredient + ": no recorded information about " + STATE_NAMES[state])
        for row in rows:
            level = level_for(conflicts["level"][row], [medicine])
            add_warning(warnings, level, "patient_state", ingredient + " with " + words, conflicts["text"][row], conflicts["source"][row])


def check_food(medicine, food, warnings):
    for ingredient in medicine["ingredients"]:
        for row in records_about(ingredient, "drug_food", find_words(food, food_words)):
            level = level_for(conflicts["level"][row], [medicine])
            add_warning(warnings, level, "food", ingredient + " with " + food, conflicts["text"][row], conflicts["source"][row])


# ---------- Part 5: allergies ----------

def find_allergy(text):
    # "بنسلين" -> the group Penicillins; "Augmentin" -> its ingredients and their groups
    groups = list(find_words(text, allergy_words))
    ingredients = []
    medicine = find_medicine(text, True)
    if medicine["status"] == "found":
        ingredients = medicine["ingredients"]
        # only a single ingredient tells us the group: in Augmentin we do not know which one caused the allergy
        if groups == [] and len(ingredients) == 1:
            groups = groups_of(ingredients[0])
    return groups, ingredients


def number_of_members(group):
    return len(allergy_members[group])


def groups_of(ingredient):
    groups = []
    for group in allergy_members:
        if ingredient in allergy_members[group]:
            groups.append(group)
    # the smallest group says the most about the ingredient: celecoxib is a COX-2 inhibitor before it is an NSAID
    groups.sort(key=number_of_members)
    return groups


def check_allergy(medicine, allergy, groups, ingredients, warnings):
    for ingredient in medicine["ingredients"]:
        title = ingredient + " with a recorded allergy to " + allergy
        if ingredient in ingredients:
            add_warning(warnings, "CONTRAINDICATED", "allergy", title,
                        "The person has a recorded allergy to a medicine with this same ingredient.", "the person's record")
            continue
        for patient_group in groups:
            for group in groups_of(ingredient):
                rule = cross_rule.get((patient_group, group))
                if rule is None:
                    continue
                if rule["risk"] != "NONE":
                    add_warning(warnings, RISK_LEVEL[rule["risk"]], "allergy", title,
                                "It may cause the same allergy. " + rule["note"], "allergy rules")
                break


# ---------- Part 6: the whole check ----------

def find_all(names):
    # names can also have an answer of find_medicine, for example the option that the user picked
    answers = []
    for name in names:
        if isinstance(name, dict):
            answers.append(name)
        elif str(name).strip() != "":
            answers.append(find_medicine(str(name)))
    return answers


def kind_note(answer):
    if answer["ingredients"] == []:
        return answer["written"] + ": we do not know which product it is, so it was not checked"
    return (answer["written"] + ": we checked only " + ", ".join(answer["ingredients"]) +
            ", which is in all its kinds. The other ingredients depend on the kind")


def find_states(person):
    # [state, the words for the title]
    states = []
    if person.get("pregnant") is True:
        states.append(["PREGNANCY", "pregnancy"])
    if person.get("breastfeeding") is True:
        states.append(["LACTATION", "breastfeeding"])
    age = person.get("age_years")
    if age is not None and age < 18:
        states.append(["PEDIATRIC", "age under 18"])
    if age is not None and age >= 65:
        states.append(["GERIATRIC", "age 65 or more"])
    return states


def missing_information(person, foods):
    notes = []
    if not person.get("conditions"):
        notes.append("diseases: none recorded, so they were not checked")
    if not person.get("medicines"):
        notes.append("other medicines of the person: none recorded, so they were not checked")
    if not person.get("allergies"):
        notes.append("allergies: none recorded, so they were not checked")
    if person.get("age_years") is None:
        notes.append("age: not known, so it was not checked")
    if person.get("sex") != "male":
        if person.get("pregnant") is None:
            notes.append("pregnancy: not known, so it was not checked")
        if person.get("breastfeeding") is None:
            notes.append("breastfeeding: not known, so it was not checked")
    if not foods:
        notes.append("foods: none named, so they were not checked")
    return notes


def check_medicines(medicines, person=None, foods=None):
    if person is None:
        person = {}
    if foods is None:
        foods = []
    products = []
    checked = []          # the products, and the medicines that we know only in part ("Panadol")
    choose = []
    not_found = []
    warnings = []
    side_effects = []
    not_checked = missing_information(person, foods)

    for answer in find_all(medicines):
        if answer["status"] == "found":
            products.append(answer)
            checked.append(answer)
        elif answer["status"] == "choose":
            choose.append(answer)
            add_note(not_checked, kind_note(answer))
            if answer["ingredients"] != []:
                checked.append(answer)
        else:
            not_found.append(answer["written"])
            add_note(not_checked, answer["written"] + ": not found in our data, so it was not checked")

    record_products = []
    for answer in find_all(person.get("medicines") or []):
        if answer["status"] == "choose":
            add_note(not_checked, kind_note(answer))
        if answer["status"] == "not_found":
            add_note(not_checked, answer["written"] + " (the person's medicine): not found in our data, so it was not checked")
        if answer["status"] != "found" and answer["ingredients"] == []:
            continue
        # "can I take Concor?" from a person who already takes Concor: it is the same box, not a second one
        already = False
        for product in checked:
            if product["name"] == answer["name"]:
                already = True
        if not already:
            record_products.append(answer)

    for product in checked + record_products:
        if product["ingredients"] == []:
            add_note(not_checked, product["name"] + ": its ingredients are not recorded")
        for ingredient in product["ingredients"]:
            if ingredient not in linked_ingredients:
                add_note(not_checked, ingredient + " (in " + product["name"] + "): not linked to the conflicts data")

    # every asked medicine with the asked ones after it, and with the person's own medicines
    for i in range(len(checked)):
        for other in checked[i + 1:] + record_products:
            check_same_ingredient(checked[i], other, warnings)
            check_same_family(checked[i], other, warnings)
            check_pair(checked[i], other, warnings)

    for condition in person.get("conditions") or []:
        states = find_words(condition, state_words)
        if find_words(condition, disease_words) == [] and states == []:
            add_note(not_checked, condition + ": we do not know this condition, so it was not checked")
        for product in checked:
            check_condition(product, condition, warnings, side_effects)
            for state in states:
                check_state(product, state, condition, warnings, not_checked)

    for state in find_states(person):
        for product in checked:
            check_state(product, state[0], state[1], warnings, not_checked)

    for food in foods:
        if find_words(food, food_words) == []:
            add_note(not_checked, food + ": we have no data about this food, so it was not checked")
        for product in checked:
            check_food(product, food, warnings)

    for allergy in person.get("allergies") or []:
        groups, ingredients = find_allergy(allergy)
        if groups == [] and ingredients == []:
            add_note(not_checked, "allergy to " + allergy + ": we do not know it, so it was not checked")
        for product in checked:
            check_allergy(product, allergy, groups, ingredients, warnings)

    warnings.sort(key=warning_order)
    for warning in warnings:
        if warning["detail"] == "":
            warning["detail"] = "The source records it without an explanation."
    return {"products": products, "record_products": record_products, "choose": choose, "not_found": not_found,
            "warnings": warnings, "side_effects": side_effects, "not_checked": not_checked}


def show(result):
    for warning in result["warnings"]:
        print("[" + (warning["level"] or "not rated") + "]", warning["title"], "-", warning["detail"][:110], "(" + warning["source"] + ")")
    for effect in result["side_effects"]:
        print("side effect:", effect["ingredient"], "->", effect["effect"])
    for note in result["not_checked"]:
        print("not checked:", note)


if __name__ == "__main__":
    person = {"age_years": 70, "sex": "male", "conditions": ["ضغط", "مرض الكلى"], "medicines": ["ماريفان"], "allergies": ["أسبرين"]}
    show(check_medicines(["بروفين"], person, ["ثوم"]))
