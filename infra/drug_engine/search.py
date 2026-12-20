# Finds the medicine that the user wrote, in English or Arabic, even with a spelling mistake.
# find_medicine("بنادول اكسترا") -> {"status": "found", "name": "PANADOL EXTRA", "ingredients": [...], ...}
# When it is not sure it never guesses: the status is "choose" and the user picks from the options.

import math

import pandas as pd
from rapidfuzz import fuzz, process

SURE_SCORE = 95      # from here the name is taken
SAME_VOWELS_SCORE = 85   # for two Arabic names that differ only in the long vowels
OPTION_SCORE = 65    # from here to 95 we ask "did you mean ...?"; below it the name is not found
MAX_OPTIONS = 8
TRIGRAM_SCORE = 60   # from here the shared pieces alone are enough to show the name as an option
TRIGRAM_WEIGHT = 0.2  # the order of the options: 80% rapidfuzz + 20% trigrams

UNITS = ["mg", "gm", "g", "ml", "mcg", "iu", "مجم", "ملجم", "مج", "جم", "جرام", "مل"]
EXTRA_WORDS = ["دواء", "دوا", "علاج", "برشام"]


def read_table(path):
    return pd.read_csv(path, keep_default_na=False, dtype=str)


# ---------- Part 1: one shape for every name ----------

LETTERS = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي", "ـ": "",
           "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9"}
DIACRITICS = "ًٌٍَُِّْ"


def normalize(text):
    result = ""
    for letter in str(text).lower():
        letter = LETTERS.get(letter, letter)
        if letter in DIACRITICS:
            continue
        if letter.isalnum():
            result = result + letter
        else:
            result = result + " "      # a mark such as - or / becomes a space
    return " ".join(result.split())


def skeleton(name):
    # people write the Arabic long vowels differently: بنادول / بانادول -> both are بندل
    # ز and س are also mixed: the data itself has لوزيك and لوسيك for LOSEC
    result = ""
    for word in name.replace("ز", "س").split():
        result = result + word[0]
        for letter in word[1:]:
            if letter not in "اوي":
                result = result + letter
        result = result + " "
    return result.strip()


def is_arabic(text):
    for letter in text:
        if "ء" <= letter <= "ي":
            return True
    return False


# ---------- Part 2: load the names ----------

medicines = pd.read_parquet("data/egyptian_medicines.parquet").to_dict("records")
rows_of_name = {}           # normalized name -> the rows of its products
ingredient_of_name = {}     # normalized name -> the ingredient
names_of_skeleton = {}      # skeleton -> the Arabic names that have it


def add_name(name, row):
    name = normalize(name)
    if len(name) < 2:
        return
    if name not in rows_of_name:
        rows_of_name[name] = []
    if row not in rows_of_name[name]:
        rows_of_name[name].append(row)


def arabic_brand(medicine):
    # "بروفين 400مجم 30 قرص" for the brand BRUFEN -> "بروفين": as many words as the English brand, before any number
    count = len(medicine["brand_name"].split())
    words = []
    for word in normalize(medicine["name_ar"]).split():
        if word[0].isdigit() or len(words) == count:
            break
        words.append(word)
    return " ".join(words)


for row in range(len(medicines)):
    medicine = medicines[row]
    medicine["ingredients"] = []
    if medicine["active_ingredients"] != "":
        medicine["ingredients"] = medicine["active_ingredients"].split("; ")
    medicine["brand_ar"] = arabic_brand(medicine)
    add_name(medicine["product_name"], row)
    add_name(medicine["brand_name"], row)
    add_name(medicine["brand_ar"], row)

# the first word alone is how people ask: "panadol" -> all the PANADOL products.
# Only when no product has exactly this name: "concor" must stay CONCOR and not become CONCOR PLUS.
first_words = {}
for row in range(len(medicines)):
    for name in [normalize(medicines[row]["brand_name"]), medicines[row]["brand_ar"]]:
        if name == "" or len(name.split()[0]) < 4 or name.split()[0] in rows_of_name:
            continue
        word = name.split()[0]
        if word not in first_words:
            first_words[word] = []
        first_words[word].append(row)
rows_of_name.update(first_words)

table = read_table("data/ingredient_link.csv")
for i in range(len(table)):
    if table["ingredient"][i] != "":
        ingredient_of_name[normalize(table["ingredient"][i])] = table["ingredient"][i]
for i in range(len(table)):
    name = normalize(table["written_in_egypt"][i])
    if table["ingredient"][i] != "" and name not in ingredient_of_name:
        ingredient_of_name[name] = table["ingredient"][i]

brand_words = {}            # the everyday spelling of a brand: بنادول -> panadol
form_of_word = {"tab": "tablet", "tabs": "tablet", "cap": "capsule", "caps": "capsule", "amp": "ampoule", "inj": "injection"}
table = read_table("data/arabic_words.csv")
for i in range(len(table)):
    words = table["arabic_words"][i].split("; ")
    if table["english_words"][i] != "":
        words = words + table["english_words"][i].split("; ")
    for word in words:
        if table["kind"][i] == "ingredient":
            ingredient_of_name[normalize(word)] = table["english"][i]
        if table["kind"][i] == "form":
            form_of_word[normalize(word)] = table["english"][i]
        if table["kind"][i] == "brand":
            brand_words[normalize(word)] = normalize(table["english"][i])
    if table["kind"][i] == "form":
        form_of_word[table["english"][i]] = table["english"][i]
        form_of_word[table["english"][i] + "s"] = table["english"][i]

for word in brand_words:
    rows_of_name[word] = rows_of_name[brand_words[word]]

look_alike = {}             # name -> the names that are easy to confuse with it
table = read_table("data/look_alike_names.csv")
for i in range(len(table)):
    first = table["name_a"][i].lower()
    second = table["name_b"][i].lower()
    look_alike[first] = look_alike.get(first, []) + [second]
    look_alike[second] = look_alike.get(second, []) + [first]

all_names = list(rows_of_name)
for name in ingredient_of_name:
    if name not in rows_of_name:
        all_names.append(name)
for name in all_names:
    if is_arabic(name):
        key = skeleton(name)
        if key not in names_of_skeleton:
            names_of_skeleton[key] = []
        names_of_skeleton[key].append(name)


# ---------- Trigrams: the pieces of three letters ----------

def trigrams(name):
    # "panadol" -> " pa", "pan", "ana", "nad", "ado", "dol", "ol ". The spaces mark the start and the end of the name
    text = " " + name + " "
    pieces = []
    for i in range(len(text) - 2):
        piece = text[i:i + 3]
        if piece not in pieces:
            pieces.append(piece)
    return pieces


names_of_trigram = {}       # "pan" -> all the names that have it
for name in all_names:
    for piece in trigrams(name):
        if piece not in names_of_trigram:
            names_of_trigram[piece] = []
        names_of_trigram[piece].append(name)

trigram_value = {}          # a rare piece says more than a common one, so it has a higher value
for piece in names_of_trigram:
    trigram_value[piece] = math.log(len(all_names) / len(names_of_trigram[piece]))

name_value = {}             # name -> the value of all its pieces
for name in all_names:
    name_value[name] = 0
    for piece in trigrams(name):
        name_value[name] = name_value[name] + trigram_value[piece]


def trigram_scores(text):
    # name -> from 0 (no shared piece) to 100 (the same pieces)
    shared = {}
    text_value = 0
    for piece in trigrams(text):
        # a piece that no name has is a sign of a mistake: it gets the highest value
        value = trigram_value.get(piece, math.log(len(all_names)))
        text_value = text_value + value
        for name in names_of_trigram.get(piece, []):
            shared[name] = shared.get(name, 0) + value
    scores = {}
    for name in shared:
        scores[name] = 100 * 2 * shared[name] / (text_value + name_value[name])
    return scores


# ---------- Part 3: understand what the user wrote ----------

VITAMIN_LETTERS = {"ا": "a", "ب": "b", "ج": "c", "د": "d", "ه": "e", "ك": "k"}


def join_letter_number(words):
    # "vitamin b 12" -> "vitamin b12". Without it the 12 is dropped, and B12 becomes a vitamin B mix
    result = []
    for word in words:
        if result != [] and len(result[-1]) == 1 and result[-1].isalpha() and word.isdigit() and len(word) < 3:
            result[-1] = result[-1] + word
        else:
            result.append(word)
    return result


def english_vitamin(name):
    # "فيتامين ب12" -> "vitamin b12"
    words = name.split()
    if len(words) != 2 or words[0] != "فيتامين":
        return name
    letter = words[1][0]
    return "vitamin " + VITAMIN_LETTERS.get(letter, letter) + words[1][1:]


def split_query(written):
    # "أقراص كونكور 5" -> the name "كونكور", the form "tablet", the number "5"
    name = []
    form = ""
    numbers = []
    for word in join_letter_number(normalize(written).split()):
        if word in form_of_word:
            form = form_of_word[word]
        elif word[0].isdigit():
            numbers.append(word)
        elif word not in UNITS and word not in EXTRA_WORDS:
            name.append(word)
    return " ".join(name), form, numbers


def same_form(product_form, form):
    if form == "injection":
        return product_form in ["injection", "ampoule", "vial"]
    return form in product_form


def keep_matching(rows, form, numbers):
    # use the form and the number only when they help: if nothing matches we keep all the products
    kept = []
    for row in rows:
        if form != "" and same_form(medicines[row]["dosage_form"], form):
            kept.append(row)
    if kept != []:
        rows = kept
    if numbers != []:
        kept = []
        for row in rows:
            words = normalize(medicines[row]["product_name"].replace("MG", " ").replace("GM", " ")).split()
            if numbers[0] in words:
                kept.append(row)
        if kept != []:
            rows = kept
    return rows


# ---------- Part 4: the answers ----------

def same_value(rows, column):
    # the value when all the products have the same one; empty = we do not know which one the user has
    value = medicines[rows[0]][column]
    for row in rows:
        if medicines[row][column] != value:
            return ""
    return value


def common_ingredients(rows):
    # the ingredients that are in every one of these products
    common = []
    for ingredient in medicines[rows[0]]["ingredients"]:
        in_all = True
        for row in rows:
            if ingredient not in medicines[row]["ingredients"]:
                in_all = False
        if in_all:
            common.append(ingredient)
    return common


def product_answer(written, rows):
    first = medicines[rows[0]]
    answer = {"status": "found", "written": written, "kind": "product", "name": first["brand_name"],
              "name_ar": first["brand_ar"], "ingredients": first["ingredients"], "options": []}
    if same_value(rows, "brand_name") == "":
        answer["name"] = first["brand_name"].split()[0]
        answer["name_ar"] = first["brand_ar"].split(" ")[0]
    answer["drug_family"] = first["drug_family"]
    answer["dosage_form"] = same_value(rows, "dosage_form")
    answer["strength"] = same_value(rows, "strength")
    answer["ingredients_as_written"] = same_value(rows, "ingredients_as_written")
    # local only when every product is local: the more careful choice
    answer["local_or_systemic"] = "systemic"
    if same_value(rows, "local_or_systemic") == "local":
        answer["local_or_systemic"] = "local"
    return answer


def ingredient_answer(written, ingredient, form):
    place = "systemic"
    if form in ["cream", "ointment", "gel", "lotion"]:
        place = "local"
    return {"status": "found", "written": written, "kind": "ingredient", "name": ingredient, "name_ar": "",
            "ingredients": [ingredient], "options": [], "drug_family": "", "dosage_form": form, "strength": "",
            "ingredients_as_written": "",
            "local_or_systemic": place}


def number_of_ingredients(row):
    return len(medicines[row]["ingredients"])


def add_options(options, names):
    # one option for every different medicine: the same first word with the same ingredients is shown once
    shown = []
    for option in options:
        shown.append([option["name"].split()[0].lower(), option["ingredients"]])
    for name in names:
        if name in ingredient_of_name:
            option = {"name": ingredient_of_name[name], "name_ar": "", "ingredients": [ingredient_of_name[name]]}
            key = [option["name"].split()[0].lower(), option["ingredients"]]
            if key not in shown:
                shown.append(key)
                options.append(option)
            continue
        for row in sorted(rows_of_name[name], key=number_of_ingredients):
            medicine = medicines[row]
            key = [medicine["brand_name"].split()[0].lower(), medicine["ingredients"]]
            if key in shown:
                continue
            shown.append(key)
            option = {"name": medicine["brand_name"], "name_ar": medicine["brand_ar"],
                      "ingredients": medicine["ingredients"]}
            # CONGESTAL tablets and CONGESTAL syrup have different ingredients: show the full name
            for other in options:
                if other["name"] == option["name"]:
                    option["name"] = medicine["product_name"]
            options.append(option)
    return options[:MAX_OPTIONS]


def choose_answer(written, options):
    return {"status": "choose", "written": written, "name": "", "name_ar": "", "ingredients": [], "options": options}


def answer_for(written, name, form, numbers, confirmed):
    # the name is known: one clear medicine, or several medicines with the same name
    if name in ingredient_of_name:
        return ingredient_answer(written, ingredient_of_name[name], form)

    rows = keep_matching(rows_of_name[name], form, numbers)
    answer = product_answer(written, rows)
    for row in rows:
        if sorted(medicines[row]["ingredients"]) != sorted(medicines[rows[0]]["ingredients"]):
            # "Panadol": we ask which kind, but paracetamol is in all of them, so it can be checked now
            answer["status"] = "choose"
            answer["ingredients"] = common_ingredients(rows)
            answer["options"] = add_options([], [name])
            break

    first_word = medicines[rows[0]]["brand_name"].split()[0].lower()
    if first_word in look_alike and not confirmed:
        options = [{"name": answer["name"], "name_ar": answer["name_ar"], "ingredients": answer["ingredients"]}]
        return choose_answer(written, add_options(options, look_alike[first_word]))
    return answer


# ---------- Part 5: the search ----------

def exact_name(texts):
    for text in texts:
        if text in ingredient_of_name or text in rows_of_name:
            return text
    return ""


def close_names(text):
    # [[name, rapidfuzz score, final score], ...] from the closest
    scores = {}
    for name, score, position in process.extract(text, all_names, scorer=fuzz.ratio, limit=30, score_cutoff=OPTION_SCORE):
        scores[name] = score
    # the start of a name: "zith" -> ZITHROMAX
    if len(text) >= 4:
        for name in all_names:
            if name.startswith(text) and scores.get(name, 0) < 85:
                scores[name] = 85
    result = []
    pieces = trigram_scores(text)
    # rapidfuzz reads the letters in order, so "extra panadol" is far from "panadol extra". The pieces are the same.
    # Below SURE_SCORE: the pieces can only add an option, they never choose a medicine alone
    for name in pieces:
        if pieces[name] >= TRIGRAM_SCORE and scores.get(name, 0) < pieces[name]:
            scores[name] = min(pieces[name], SURE_SCORE - 1)
    for name in scores:
        final = (1 - TRIGRAM_WEIGHT) * scores[name] + TRIGRAM_WEIGHT * pieces.get(name, 0)
        result.append([name, scores[name], final])
    result.sort(key=close_order)
    return result


def close_order(item):
    return [-item[2], len(item[0]), item[0]]


def find_medicine(written, confirmed=False):
    # confirmed=True: the user picked this name from our options, so we do not ask about look-alike names again
    full = normalize(written)
    name, form, numbers = split_query(written)
    texts = [full, name]
    if name.startswith("ال") and len(name) > 5:
        texts.append(name[2:])          # البروفين -> بروفين

    if english_vitamin(name) != name:
        texts.append(english_vitamin(name))

    # 1. exactly the same name
    known = exact_name(texts)
    if known != "":
        return answer_for(written, known, form, numbers, confirmed)
    not_found = {"status": "not_found", "written": written, "name": "", "name_ar": "", "ingredients": [], "options": []}
    if name == "":
        return not_found

    close = close_names(texts[-1])

    # 2. the same Arabic name with other long vowels, when only one name fits and it is the closest one.
    # Without "the closest" a mistake in Isotretinoin (اسوتريتيوين) became Acitretin.
    same_skeleton = []
    if is_arabic(name):
        same_skeleton = same_skeleton + names_of_skeleton.get(skeleton(texts[-1]), [])
        if len(same_skeleton) == 1 and close != [] and close[0][0] == same_skeleton[0]:
            # texts[-1] == name: we did not remove ال, so this is really what the user wrote
            if close[0][1] >= SAME_VOWELS_SCORE and len(skeleton(name)) >= 4 and texts[-1] == name:
                return answer_for(written, same_skeleton[0], form, numbers, confirmed)

    # 3. close names
    if close != [] and close[0][1] >= SURE_SCORE:
        if len(close) == 1 or close[1][1] < SURE_SCORE:
            return answer_for(written, close[0][0], form, numbers, confirmed)
    names = list(same_skeleton)
    for item in close:
        if item[0] not in names:
            names.append(item[0])
    if names == []:
        return not_found
    return choose_answer(written, add_options([], names))


if __name__ == "__main__":
    for text in ["بنادول اكسترا", "concor 5", "كونجستال", "Lasix", "باراسيتامول", "voltarin", "zzzzqx"]:
        answer = find_medicine(text)
        print(text, "->", answer["status"], answer["name"], answer["ingredients"])
        for option in answer["options"]:
            print("     ", option["name"], option["ingredients"])
