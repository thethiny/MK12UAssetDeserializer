import json
import os
import re
from sys import argv

character_stuff_re = re.compile(r"(?:Character|Kameo)-?(.+\b)")
gear_parse_re = re.compile(r"(.+)_Gear(\d+)(?:_(.+))?")
player_module_re = re.compile(r"(F|B)G_([A-Za-z]+|T1000)(_.+)+")
character_skin_re = re.compile(r"([A-Za-z]+|T1000)_Skin(\d+)(.*)")
taunt_re = re.compile(r"([A-Za-z]+|T1000)_([A-Za-z]+)(\d+)")

LOOKUP_PREFER_INTERNAL = True
COMMON_KEY = "Shared"

ITEM_CATEGORIES = set([
    "Fatality",
    "Brutality",
    # "DeepDish", # Animality - If commented it's counted as Fatality
    "Announcer",
    "Skin",
    "Gear",
    "Bundle",
    "Consumable",
    "Environment",
    "EnvironmentArt",
    "Ladder-Ending",
    "PlayerModule",
    "Taunt",
    "Music",
    "Progression",
    "MapMode-Movie",
])

MAPMODE_CATEGORIES = set([
    "Relic",
    "Augment-Aspect",
    # "Augment", # Only 1 item, probably not good!
    "Krafting-Ingredient",
    "Passive-Bonus",
    "Single-Use",
    "Talisman",
    "MapMode-Usable",
])

ALLOWED_CATEGORIES = ITEM_CATEGORIES | MAPMODE_CATEGORIES

BASE_CHARACTERS = set([
    "Ashrah",
    "Baraka",
    "Geras",
    "Havik",
    "JohnnyCage",
    "Kenshi",
    "Kitana",
    "KungLao",
    "LiMei",
    "LiuKang",
    "Mileena",
    "Nitara",
    "Raiden",
    "RainMage",
    "Rain",
    "Reiko",
    "Reptile",
    "Scorpion",
    "ShangTsung",
    "ShaoKahn",
    "GeneralShao",
    "GShao",
    "Sindel",
    "Smoke",
    "SubZero",
    "Tanya",
])

DLC_CHARACTERS = set([
    # DLC
    "OmniMan",
    "QuanChi",
    "Peacemaker",
    "Ermac",
    "Homelander",
    "Takeda",
    # Story DLC
    "Cyrax",
    "Sektor",
    "NoobSaibot",
    # Guest DLC
    "Ghostface",
    "T1000",
    "Conan",
    # Extra
    "Floyd",
    # Leaked DLC
    "Jade",
    "CassieCage",
    "KungJin",
    "JacquiBriggs",
])

CHARACTERS = BASE_CHARACTERS | DLC_CHARACTERS

BASE_KAMEOS = set([
    "Darrius",
    "Sareena",
    "Cyrax",
    "Kano",
    "Sonya",
    "Sektor",
    "Frost",
    "Jax",
    "Stryker",
    "Scorpion",
    "SubZero",
    "KungLao",
    "Shujinko",
    "Motaro",
    "Goro",
])

DLC_KAMEOS = set([
    # DLC
    "Tremor",
    "Khameleon",
    "JohnnyCage",
    "JanetCage",
    "Mavado",
    "Ferra",
    "MadamBo",
    # Extra
    "Floyd",
    "Onyx",
    # Leaked DLC
    "KungJin",
])

KAMEOS = set([a + "KAM" for a in BASE_KAMEOS] + [a + "KAM" for a in DLC_KAMEOS])

RARITIES = {
    "None": "Default",
    "Rarity1": "Common",
    "Rarity2": "UnCommon",
    "Rarity3": "Rary",
    "Rarity4": "Very Rare",
    "Rarity5": "Ultra Rare"
}

def parse_rarity(rarity):
    return RARITIES.get(rarity, "Other")

if len(argv) > 1:
    in_folder = argv[1]
else:
    in_folder = os.path.join("processed", "parsed")

def combine(in_folder, global_data):
    for root, folders, files in os.walk(in_folder):
        for file in files:
            if file.rsplit(".", 1)[-1].lower() != "json": continue
            print("Parsing file", file, "") # "" for space at the end
            file_path = os.path.join(root, file)
            with open(file_path, encoding="utf-8") as f:
                data = json.load(f)
                data = data.get("RowStruct", None) or data.get("LootTable", None)
                if not data:
                    print("Not an Inventory File! Skipping...")
                    continue
                if data is None:
                    raise Exception(f"Couldn't determine data type!")

            for item_id, item_dict in data.items():
                if not isinstance(item_dict.get("Character", {}), dict):
                    print(f"Warning: {item_id} in {file} is not an inventory item! Skipping...")
                    continue
                translation_source, translation_id, translation_default = item_dict.get("Title") or [None, None, None]
                description_source, description_id, description_default = item_dict.get("Description") or [None, None, None]
                requirement_trans_source, requirement_trans_id, requirement_trans_default = item_dict.get("UnlockRequirement") or [None, None, None]
                alt_requirements = item_dict.get("ReferencerContexts", [])
                rarity = item_dict.get("Rarity", {}).get("value", "")
                rarity = rarity.rsplit("::", 1)[-1]
                rarity = parse_rarity(rarity)

                max_allowed = item_dict.get("MaxCount", 1)

                bundled_items = item_dict.get("BundledItems", [])
                bundled_items = [item["RowName"] for item in bundled_items]

                categorized_dict = global_data["OtherCategories"] # Fallback
                outer_tags = set(item_dict.get("Tags", []))
                internal_tags = set(item_dict.get("InternalTags", []))
                tags = outer_tags | internal_tags
                character = item_dict.get("Character", {}).get("RowName")

                if item_id in CHARACTERS | KAMEOS:
                    # character = item_id
                    tags.add(item_id)

                if not character:
                    characters = CHARACTERS & tags
                    if len(characters) > 1:
                        print(f"Found more than character in item {item_id}!")
                        exit()
                    if characters:
                        character = characters.pop()

                if not character:
                    characters = KAMEOS & tags
                    if len(characters) > 1:
                        print(f"Found more than kameo in item {item_id}!")
                        exit()
                    if characters:
                        character = characters.pop()

                if character not in tags and character:
                    print(f"Warning! Character {character} is not in tags. Undefined behavior!")
                    print(f"item id {item_id} in file {file}")
                    exit()

                found_type = None
                type_dict = {}
                category = None
                tag_list = list(outer_tags) + list(internal_tags) if LOOKUP_PREFER_INTERNAL else tags # This allows internal tags to override external tags
                for tag in tag_list:
                    character_match = character_stuff_re.match(tag) # Prevent set re-ordering
                    if character_match:
                        category = character_match.group(1)
                        type_dict = global_data.setdefault(category, {})
                        if not character:
                            print(f"Warning! Character Subtag {category} with no Character!")
                            character = "OtherCharacter"
                            # exit()
                        categorized_dict = type_dict.setdefault(character, {})
                        found_type = category
                        break # One tag only
                    elif tag in ALLOWED_CATEGORIES:
                        type_dict = global_data.setdefault(tag, {})
                        if character: # Character stuff or seasonal
                            category = character
                        else:
                            category = COMMON_KEY
                        categorized_dict = type_dict.setdefault(category, {})
                        found_type = tag
                        # break # Allow to be overridden by character tag
                if found_type is None:
                    print(f"Item {item_id} has no allowed tags!", tags)
                    # Replace later with `Other` category

                small_icon = item_dict.get("PreviewIcon", "None")
                large_icon = item_dict.get("LargePreviewIcon", "None")

                asset = item_dict.get("Asset", "None")

                if found_type == "PlayerModule":
                    if small_icon == large_icon == "None":
                        large_icon = item_dict.get("Asset", "None")
                    found = player_module_re.match(item_id)
                    if found:
                        character = found.groups()[1]
                        categorized_dict = type_dict.setdefault(character, {})
                elif found_type == "EnvironmentArt":
                    if small_icon == large_icon == "None":
                        large_icon = item_dict.get("Asset", "None")

                icons = {
                    "small": small_icon,
                    "large": large_icon,
                }

                color_swatch = item_dict.get("ColorPaletteSwatch", {}).get("Colors")

                # itemSlug = item_id
                # if len(itemSlug.rsplit(".", 1)) > 1: # Deprecated
                #     print(itemSlug)
                #     slug, _id = itemSlug.rsplit(".", 1)
                #     itemSlug = f"{slug}_{int(_id)-1}"
                #     # Some Items end with 0.1 to indicate a float so this doesn't work

                object = {
                    "id": item_id, #{
                        #"itemSlug": itemSlug,
                        #"itemId": item_id,
                    #},
                    "name": {
                        "localizationSource": translation_source,
                        "localizationId": translation_id,
                        "default": translation_default
                    },
                    "unlockRequirements": {
                        "localizationSource": requirement_trans_source,
                        "localizationId": requirement_trans_id,
                        "default": requirement_trans_default,
                        "altUnlockRequirements": alt_requirements,
                    },
                    "rarity": rarity,
                    "previewImages": icons,
                    "colors": color_swatch,
                    "bundledItems": bundled_items,
                    "max": max_allowed,
                    "origin": file.split("_", 1)[-1].rsplit("_", 1)[0],
                    "asset": asset,
                }

                if any([description_source, description_id, description_default]):
                    object["description"] = {
                        "localizationSource": description_source,
                        "localizationId": description_id,
                        "default": description_default
                    }

                if found_type == "Gear":
                    found = gear_parse_re.match(item_id)
                    if not found:
                        raise ValueError(f"Couldn't parse gear {item_id}!")
                    owner_char, gear_id, gear_pattern = found.groups()
                    categorized_dict.setdefault(gear_id, {})[item_id] = object
                elif found_type == "Skin":
                    found = character_skin_re.match(item_id)
                    if not found:
                        raise ValueError(f"Couldn't parse skin {item_id}")
                    owner_char, skin_id, skin_pattern = found.groups()
                    categorized_dict.setdefault(skin_id, {})[item_id] = object
                elif found_type == "Taunt":
                    found = taunt_re.match(item_id)
                    if found:
                        owner_char, taunt_type, taunt_id = found.groups()
                    else:
                        if "Passive-Bonus" in tags:
                            taunt_type = "Passive"
                        else:
                            raise ValueError(f"Couldn't parse Taunt {item_id}")
                    categorized_dict.setdefault(taunt_type.title(), {})[item_id] = object
                else:
                    categorized_dict[item_id] = object
    return global_data

def postprocess_dict(dictionary):
    if isinstance(dictionary, dict):
        d = {}
        for k, v in sorted(dictionary.items()):
            if v == "None":
                v = None
            d[k] = postprocess_dict(v)
            if d[k] == {}: # Empty dict
                d.pop(k) # No need
        return d
    else:
        return dictionary
