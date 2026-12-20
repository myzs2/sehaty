# The pharmacist gave another medicine: is it the same as the one the doctor wrote?
# compare_substitute("Lipitor 20", "Ator 20", person) -> what is the same, what is different, and the warnings for this person.
# It never says that a substitute is fine: the best answer is "no known conflict found, confirm with the pharmacist".

from check import add_note, check_medicines, conflicts, conflicts_of
from search import find_medicine

# words that differ between products but mean the same form for the patient
SIMPLE_FORMS = ["tablet", "capsule", "syrup", "suspension", "drops", "cream", "ointment", "gel", "suppository", "sachet",
                "spray", "lotion", "injection", "ampoule", "vial"]
NOT_SURE = "على مستوى المادة الفعالة متشابهين، لكن على مستوى التركيز ما أقدرش أقرر. ارجع لدكتور أو صيدلي."


def simple_form(form):
    # "film-coated tablet" -> "tablet". But a slow release tablet is not the same as a normal one
    slow = ""
    for word in ["release", "retard", "prolonged", "extended", "sustained", "enteric", "gastro"]:
        if word in form.lower():
            slow = "special "
    for name in SIMPLE_FORMS:
        if name in form.lower():
            return slow + name
    return form.lower()


def compare_values(first, second):
    if first == "" or second == "":
        return "not recorded"
    if first == second:
        return "same"
    return "different"


def simple_strength(strength):
    return strength.lower().replace(" ", "")


def uses_of(ingredients):
    uses = []
    for ingredient in ingredients:
        for row in conflicts_of.get((ingredient, "treats"), []):
            if conflicts["other"][row] not in uses:
                uses.append(conflicts["other"][row])
    return uses


def without_prescribed(person, prescribed):
    # the substitute comes instead of the prescribed medicine, so we do not check them against each other
    new_person = dict(person)
    new_person["medicines"] = []
    for name in person.get("medicines") or []:
        own = name
        if not isinstance(name, dict):
            own = find_medicine(str(name))
        if own["status"] == "found" and sorted(own["ingredients"]) == sorted(prescribed["ingredients"]):
            continue
        new_person["medicines"].append(name)
    return new_person


def compare_substitute(prescribed, substitute, person=None):
    if person is None:
        person = {}
    answer = {"prescribed": prescribed, "substitute": substitute, "same_ingredients": None, "strength": "not recorded",
              "same_form": "not recorded", "same_use": [], "warnings": [], "not_checked": [], "message": ""}
    if not isinstance(prescribed, dict):
        answer["prescribed"] = find_medicine(prescribed)
    if not isinstance(substitute, dict):
        answer["substitute"] = find_medicine(substitute)
    first = answer["prescribed"]
    second = answer["substitute"]

    for medicine in [first, second]:
        if medicine["status"] != "found" or medicine["ingredients"] == []:
            add_note(answer["not_checked"], medicine["written"] + ": not clear or not found, so we could not compare")
    if answer["not_checked"] != []:
        answer["message"] = "مش متأكد من اسم الدوا، فما أقدرش أقارن. اكتب الاسم زي ما هو على العلبة أو اسأل الصيدلي."
        return answer

    checked = check_medicines([second], without_prescribed(person, first))
    answer["warnings"] = checked["warnings"]
    answer["not_checked"] = checked["not_checked"]
    answer["same_ingredients"] = sorted(first["ingredients"]) == sorted(second["ingredients"])
    answer["strength"] = compare_values(simple_strength(first["strength"]), simple_strength(second["strength"]))
    answer["same_form"] = compare_values(simple_form(first["dosage_form"]), simple_form(second["dosage_form"]))

    if not answer["same_ingredients"]:
        second_uses = uses_of(second["ingredients"])
        for use in uses_of(first["ingredients"]):
            if use in second_uses:
                answer["same_use"].append(use)
        answer["message"] = "ده مش نفس الدوا: المادة الفعالة مختلفة. "
        if answer["same_use"] != []:
            answer["message"] = answer["message"] + "الاتنين متسجلين لاستخدام مشترك، بس ده مش معناه إن واحد ينفع مكان التاني. "
        answer["message"] = answer["message"] + "ارجع للدكتور أو الصيدلي."
    elif answer["strength"] == "same" and answer["same_form"] == "same":
        answer["message"] = "المادة الفعالة والتركيز والشكل متطابقين في بياناتنا. قارن التركيز المكتوب على العلبتين."
    elif answer["strength"] == "different" or answer["same_form"] == "different":
        answer["message"] = NOT_SURE
    else:
        answer["message"] = NOT_SURE + " التركيز أو الشكل مش متسجل عندنا أو مش محدد."

    # Voltaren is diclofenac SODIUM and Cataflam is diclofenac POTASSIUM: the same ingredient, but another salt
    if answer["same_ingredients"] and first["ingredients_as_written"] != second["ingredients_as_written"]:
        answer["message"] = answer["message"] + " المادة الفعالة مكتوبة بشكل مختلف في الاتنين (ممكن يكون ملح مختلف)، اسأل الصيدلي."
        add_note(answer["not_checked"], "the ingredient is written differently (it may be another salt): " +
                 first["ingredients_as_written"] + " / " + second["ingredients_as_written"])

    if answer["warnings"] != []:
        answer["message"] = answer["message"] + " وفيه تحذيرات متسجلة لازم تتراجع مع الدكتور أو الصيدلي."
    else:
        answer["message"] = answer["message"] + " ما لقيناش تعارض معروف في اللي اتفحص. أكّد مع الصيدلي."
    return answer


if __name__ == "__main__":
    for names in [["Lipitor 20", "Ator 20"], ["Lipitor", "Crestor"], ["Concor 5", "Concor 10"], ["Lipitor 20", "qwrtplk"]]:
        result = compare_substitute(names[0], names[1], {"conditions": ["liver disease"], "medicines": ["Lipitor"]})
        print(names, "same ingredients:", result["same_ingredients"], "| strength:", result["strength"], "| form:", result["same_form"])
        print("   ", result["message"], len(result["warnings"]), "warnings")
