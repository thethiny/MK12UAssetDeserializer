from copy import deepcopy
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
DLC_KEY = "Roster"
INVASIONS_KEY = "Invasions"
COMMON_KEY = "Shared"

UNLOCK_CATEGORIES = set([
    "Fatality",
    "Brutality",
    # "DeepDish", # Animality - If commented it's counted as Fatality
    "Announcer",
    "Skin",
    "Gear",
    "Bundle",
    "Consumable",
    "Experience-Boost",
    "Environment",
    "EnvironmentArt",
    "Ladder-Ending",
    "PlayerModule",
    "Taunt",
    "Music",
    # "Progression",
    "MapMode-Movie",
    
    # "MKProfileTimelineTable" # Mastery & Achievements # No tag found!
    "Experience" # Unlockables DLC
])

MAPMODE_CATEGORIES = set([
    "Relic",
    "Augment-Aspect", # Unsure if this is fine or not
    # "Augment", # Only 1 item, probably not good!
    "Krafting-Ingredient",
    "Passive-Bonus", # or the individual tags
    "Single-Use", # Might mess up lots of stuff because other items may be Single-Use
    "Talisman",
    "MapMode-Usable", # Not all of them are here since this is pre-alpha
])

ALLOWED_CATEGORIES = UNLOCK_CATEGORIES | MAPMODE_CATEGORIES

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

KAMEOS = set([a + 'KAM' for a in BASE_KAMEOS] + [a + 'KAM' for a in DLC_KAMEOS])

RARITIES = {
    "None": "Default",
    "Rarity1": "Common",
    "Rarity2": "UnCommon",
    "Rarity3": "Rary",
    "Rarity4": "Very Rare",
    "Rarity5": "Ultra Rare"
}

XP_MAP_TABLE = {
    "Profile": {"max": 6263000, "level": 500, "key": "Profile"},
    "MapMode": {"max": 5800, "level": 30, "key": "Invasions"},
    "Default": {"max": 999999999, "key": "Experience"},
    "Character": {"max": 315000, "level": 35, "key": "Char"},
    "CharacterDLC": {"max": 105000, "level": 20, "key": "Char"},
    "Kameo": {"max": 60000, "level": 15, "key": "KAM"},
    "KameoDLC": {"max": 60000, "level": 15, "key": "KAM"},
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
                group = None
                type_dict = {}
                category = None
                tag_list = list(outer_tags) + list(internal_tags) if LOOKUP_PREFER_INTERNAL else tags # This allows internal tags to override external tags
                for tag in tag_list:
                    character_match = character_stuff_re.match(tag)
                    if character_match:
                        category = character_match.group(1)
                        type_dict = global_data.setdefault(category, {})
                        if not character:
                            print(f"Warning! Character Subtag {category} with no Character!")
                            character = "OtherCharacter"
                            # exit()

                        found_type = category
                        group = get_group_type(character, found_type)
                        categorized_dict = type_dict.setdefault(group, {}).setdefault(character, {})
                        break # One tag only
                    elif tag in ALLOWED_CATEGORIES:
                        type_dict = global_data.setdefault(tag, {})
                        if character: # Character stuff or seasonal
                            category = character
                        else:
                            category = COMMON_KEY
                        found_type = tag
                        group = get_group_type(character, found_type)
                        if group:
                            categorized_dict = type_dict.setdefault(group, {}).setdefault(category, {})
                        else:
                            categorized_dict = type_dict.setdefault(category, {})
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
                        group = get_group_type(character, found_type)
                        categorized_dict = type_dict.setdefault(group, {}).setdefault(character, {})

                elif found_type == "EnvironmentArt":
                    if small_icon == large_icon == "None":
                        large_icon = item_dict.get("Asset", "None")

                icons = {
                    "small": small_icon,
                    "large": large_icon,
                }

                color_swatch = item_dict.get("ColorPaletteSwatch", {}).get("Colors")

                object = {
                    "id": item_id,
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
                    "meta": {
                        "category": found_type,
                        "character": character or category,
                        "group": group,
                    }
                }

                if any([description_source, description_id, description_default]):
                    object["description"] = {
                        "localizationSource": description_source,
                        "localizationId": description_id,
                        "default": description_default
                    }

                if found_type == "Skin":
                    found = character_skin_re.match(item_id)
                    if not found:
                        raise ValueError(f"Couldn't parse skin {item_id}")
                    owner_char, skin_id, skin_pattern = found.groups()
                    categorized_dict.setdefault(skin_id, {})[item_id] = object
                    object["meta"]["index"] = skin_id
                else:
                    categorized_dict[item_id] = object

    del global_data["OtherCategories"]
    return adjust_item_groups(global_data)

def adjust_item_groups(global_data: dict):
    # First start with MAP MODE Items
    # All items will be nested under `Invasions` key
    map_mode_data = {}
    for category in MAPMODE_CATEGORIES:
        category_data = global_data[category]
        shared_data = category_data.pop(COMMON_KEY, {})

        if category_data: # Empty after removing shared
            raise ValueError(f"Unexpected structure in map mode data for {category}")
        del global_data[category]

        if not shared_data:
            continue

        for item in shared_data.values():
            item["meta"]["category"] = INVASIONS_KEY
            item["meta"]["group"] = category
            item["meta"]["character"] = None # Becomes shared

        map_mode_data[category] = {
            COMMON_KEY: shared_data
        }

    global_data[INVASIONS_KEY] = map_mode_data

    # Experience
    exp_data = global_data.pop("Experience", {})
    experience_data = exp_data.pop(COMMON_KEY, {}) # These are not supposed to be in DLC
    dlc_data = {}
    for char_type, char_type_obj in exp_data.items():
        for char_name, char_obj in char_type_obj.items():
            if len(char_obj) > 1:
                print(char_obj)
                raise ValueError(f"Unexpected structure in DLC data for {char_type}")
            items = char_obj[char_name]
            
            items["name"]["default"] = char_name

            items["meta"]["category"] = DLC_KEY
            items["meta"]["group"] = char_type
            items["meta"]["character"] = None

            dlc_data.setdefault(char_type, {}).setdefault(COMMON_KEY, {})[char_name] = items

    global_data[DLC_KEY] = dlc_data

    # Currency
    currency_dict = global_data["Consumable"]
    if len(currency_dict) > 1:
        raise ValueError(f"Unexpected structure in Consumable data")

    currency_data = currency_dict.pop(COMMON_KEY, {})
    experience_boost_dict = global_data.pop("Experience-Boost", {})
    if len(experience_boost_dict) > 1:
        raise ValueError(f"Unexpected structure in Experience-Boost data")
    experience_boost_data = experience_boost_dict.pop(COMMON_KEY, {})
    currency_data.update(experience_boost_data)
    for item_id, item in currency_data.items():
        currency_data[item_id] = item
        item["meta"]["group"] = None
        item["meta"]["character"] = None
        
    def sanitize_xp_dict(d):
        for key in ["description", "unlockRequirements", "rarity", "previewImages", "colors", "bundledItems"]:
            d.pop(key, None)

    # Profile XP
    for xp_id, xp_obj in experience_data.items():
        xp_obj["meta"]["category"] = "Progression"
        xp_obj["meta"]["character"] = xp_id
        xp_obj["meta"]["group"] = None
        xp_obj["max"] = XP_MAP_TABLE.get(xp_id, XP_MAP_TABLE["Default"])["max"]
        xp_obj["name"]["default"] = XP_MAP_TABLE.get(xp_id, XP_MAP_TABLE["Default"])["key"]

        sanitize_xp_dict(xp_obj)

    # Roster XP
    roster_xp_dict = {}
    for char_type, char_type_dict in dlc_data.items():
        for char_id, char_dict in char_type_dict[COMMON_KEY].items():
            if char_id in BASE_CHARACTERS:
                max_xp = XP_MAP_TABLE["Character"]["max"]
                max_level = XP_MAP_TABLE["Character"]["level"]
            elif char_id in DLC_CHARACTERS:
                max_xp = XP_MAP_TABLE["CharacterDLC"]["max"]
                max_level = XP_MAP_TABLE["CharacterDLC"]["level"]
            else:
                kam_id = char_id[:-3] if char_id.endswith("KAM") else None
                if kam_id in BASE_KAMEOS:
                    max_xp = XP_MAP_TABLE["Kameo"]["max"]
                    max_level = XP_MAP_TABLE["Kameo"]["level"]
                elif kam_id in DLC_KAMEOS:
                    max_xp = XP_MAP_TABLE["KameoDLC"]["max"]
                    max_level = XP_MAP_TABLE["KameoDLC"]["level"]
                else:
                    raise ValueError(f"Unexpected character ID: {char_id}")
            
            char_progress_dict = deepcopy(char_dict)
            sanitize_xp_dict(char_progress_dict)

            char_progress_dict["max"] = max_xp
            char_progress_dict["maxLevel"] = max_level
            char_progress_dict["name"]["default"] = char_id
            meta = char_progress_dict["meta"]
            meta["category"] = "Progression"
            meta["character"] = char_id
            meta["group"] = None

            roster_xp_dict.setdefault(XP_MAP_TABLE.get(char_type, XP_MAP_TABLE["Default"])["key"] + "Progression", {})[char_id] = char_progress_dict

    global_data["Consumable"] = { # TODO: Change later to remove shared
        "Currency": currency_data,
        "ProfileProgression": experience_data,
    }
    global_data["Consumable"].update(roster_xp_dict)
    
    global_data["CurrencyData"] = global_data.pop("Consumable")

    return global_data

def get_group_type(character, found_type):
    if isinstance(found_type, str) and character:
        if character[-3:] == "KAM":
            group = "Kameo"
        else:
            group = "Character"                        
    else:
        group = None
    return group

def postprocess_dict(dictionary):
    if isinstance(dictionary, dict):
        d = {}
        for k, v in dictionary.items():
            if v == "None":
                v = None
            d[k] = postprocess_dict(v)
            if d[k] == {}: # Empty dict
                d.pop(k) # No need
        return d
    else:
        return dictionary
