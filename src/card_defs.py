from __future__ import annotations

"""Portable card definitions imported from numeric Remastered command records."""

from copy import deepcopy
import json
from pathlib import Path
import re
from typing import Any


CARD_ACTIONS = (
    "Source Callback", "Train Unit", "Build Structure", "Research Spell",
    "Research Upgrade", "Upgrade Building", "Cast Native Spell", "Cast Custom Ability",
    "Run Trigger Function",
)
CARD_RACES = ("Any", "Human", "Orc")
CARD_TARGETS = ("None", "Self", "Point", "Unit", "Enemy Unit", "Allied Unit", "Building")

_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,96}$")
_HOTKEYS = {"ESCAPE", "SPACE", "ENTER", "TAB", "BACKSPACE", "LEFT", "UP", "RIGHT", "DOWN"}
_HOTKEYS.update(str(index) for index in range(10))
_HOTKEYS.update(chr(ord("A") + index) for index in range(26))
_HOTKEYS.update(f"F{index}" for index in range(1, 13))

SPELL_TARGETS = {
    "Holy Vision": "Point", "Healing": "Allied Unit", "Exorcism": "Point", "Flame Shield": "Unit",
    "Fireball": "Point", "Slow": "Unit", "Invisibility": "Allied Unit", "Polymorph": "Enemy Unit",
    "Blizzard": "Point", "Eye of Kilrogg": "None", "Bloodlust": "Allied Unit", "Raise Dead": "Point",
    "Death Coil": "Point", "Whirlwind": "Point", "Haste": "Unit", "Unholy Armor": "Allied Unit",
    "Runes": "Point", "Death and Decay": "Point",
}

# Human/Orc counterparts used by the one-click cross-faction expansion.
RACE_COUNTERPARTS = {value: value ^ 1 for value in range(0, 44)}
RACE_COUNTERPARTS.update({value: value ^ 1 for value in range(58, 104)})


def new_card(index: int = 1) -> dict[str, Any]:
    return {
        "id": f"card_{max(1, int(index))}", "name": f"Trigger Card {max(1, int(index))}",
        "description": "A trigger-authored Warcraft II command card.", "race": "Any", "page": "Custom",
        "slot": 0, "icon": "", "hotkey": "", "producer_types": [], "enabled": True,
        "allow_cross_faction": False, "native_first": True, "action": "Run Trigger Function",
        "unit_type": 0, "building_type": 58, "spell": "Healing", "target": "None", "upgrade": "Melee Attack",
        "ability_id": "", "trigger": "Card Function", "arguments_json": "{}",
        "gold_cost": -1, "lumber_cost": -1, "oil_cost": -1, "seconds": 1.0,
        "source_array": "", "source_row": -1, "source_callback": "", "visibility_callback": "",
        "visibility_parameter": "", "action_parameter": "", "tooltip_token": "", "target_mask": "",
    }


def _bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().casefold() in {"1", "true", "yes", "on", "enabled"}
    return bool(value)


def _int(value: Any, default: int = 0) -> int:
    try: return int(value)
    except (TypeError, ValueError): return default


def normalize_card(raw: Any, index: int = 1) -> dict[str, Any]:
    source = dict(raw) if isinstance(raw, dict) else {}
    result = new_card(index)
    result.update(source)
    for key in ("id", "name", "description", "race", "page", "icon", "hotkey", "action", "spell", "target", "upgrade", "ability_id", "trigger", "arguments_json", "source_array", "source_callback", "visibility_callback", "visibility_parameter", "action_parameter", "tooltip_token", "target_mask"):
        result[key] = str(result.get(key, "")).strip()
    result["hotkey"] = result["hotkey"].upper().removeprefix("VK_")
    result["producer_types"] = sorted({int(value) for value in result.get("producer_types", []) if str(value).strip()})
    for key in ("slot", "unit_type", "building_type", "gold_cost", "lumber_cost", "oil_cost", "source_row"):
        result[key] = _int(result.get(key), int(new_card(index)[key]))
    try: result["seconds"] = float(result.get("seconds", 1.0))
    except (TypeError, ValueError): pass
    for key in ("enabled", "allow_cross_faction", "native_first"):
        result[key] = _bool(result.get(key))
    return result


def validate_card_definition(raw: Any, index: int = 1) -> list[str]:
    card = normalize_card(raw, index)
    label = card.get("name") or f"Card {index}"
    errors: list[str] = []
    if not _ID_RE.fullmatch(str(card["id"])): errors.append(f"{label}: ID must use 1-96 letters, digits, dots, dashes, or underscores")
    if not str(card["name"]).strip(): errors.append(f"Card {index}: name is blank")
    if card["race"] not in CARD_RACES: errors.append(f"{label}: race must be Any, Human, or Orc")
    if card["action"] not in CARD_ACTIONS: errors.append(f"{label}: unsupported card action {card['action']!r}")
    if card["target"] not in CARD_TARGETS: errors.append(f"{label}: unsupported target mode {card['target']!r}")
    if not 0 <= int(card["slot"]) <= 31: errors.append(f"{label}: slot must be 0-31")
    if any(not 0 <= value <= 109 for value in card["producer_types"]): errors.append(f"{label}: producer IDs must be 0-109")
    if card["hotkey"] and card["hotkey"] not in _HOTKEYS: errors.append(f"{label}: unsupported hotkey {card['hotkey']!r}")
    if card["action"] == "Train Unit" and not 0 <= int(card["unit_type"]) <= 57: errors.append(f"{label}: trained unit must be ID 0-57")
    if card["action"] in {"Build Structure", "Upgrade Building"} and not 58 <= int(card["building_type"]) <= 104: errors.append(f"{label}: building must be ID 58-104")
    if float(card.get("seconds", 0)) < 0: errors.append(f"{label}: production time cannot be negative")
    for key in ("gold_cost", "lumber_cost", "oil_cost"):
        if int(card[key]) < -1: errors.append(f"{label}: {key.replace('_', ' ')} must be -1 (native/default) or higher")
    if card["action"] == "Cast Custom Ability" and not card["ability_id"]: errors.append(f"{label}: custom ability ID is blank")
    if card["action"] == "Run Trigger Function":
        if not card["trigger"]: errors.append(f"{label}: trigger function is blank")
        try:
            value = json.loads(card["arguments_json"])
            if not isinstance(value, dict): raise TypeError
        except Exception: errors.append(f"{label}: function arguments must be a JSON object")
    return errors


def validate_cards(cards: Any) -> list[str]:
    if not isinstance(cards, list): return ["Command cards must be stored as a list"]
    errors: list[str] = []; ids: set[str] = set()
    for index, raw in enumerate(cards, 1):
        errors.extend(validate_card_definition(raw, index))
        cid = normalize_card(raw, index)["id"].casefold()
        if cid in ids: errors.append(f"Duplicate command card ID: {cid}")
        ids.add(cid)
    return errors


def _catalog_path() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "War2_Command_Cards.json"


def stock_cards() -> list[dict[str, Any]]:
    """Import the 369 physical records; unidentified actions remain event-only."""
    from ultimate_features import SPELL_BITS
    spells = {v: k for k, v in SPELL_BITS.items()}
    raw = json.loads(_catalog_path().read_text(encoding="utf-8"))
    result = []
    # Callback RVAs and numeric arguments are specific to Remastered 1.0.2.2818.
    upgrade_text = {329:"Melee Attack",331:"Melee Attack",333:"Armor",334:"Armor",
                    332:"Ranged Attack",330:"Ranged Attack",335:"Ship Attack",336:"Ship Armor",
                    346:"Siege Damage",347:"Siege Damage",338:"Ranger / Berserker",
                    342:"Ranger / Berserker",339:"Scouting",343:"Scouting",
                    340:"Longbow / Light Axes",344:"Longbow / Light Axes",
                    341:"Marksmanship / Regeneration",345:"Marksmanship / Regeneration"}
    for group in raw["cards"]:
        page = group["name"]
        owners = [i for i in group["group_ids"] if i <= 109]
        for row in group["buttons"]:
            index = row["index"]
            callback = row["click_rva"]
            parameter = row["visibility_byte"]  # record +17
            gate_arg = row["action_byte"]       # record +16
            card = new_card(len(result) + 1)
            card.update(id=f"stock.{page}.{index}", name=row["label"],
                        description=f"Remastered command at RVA 0x{row['record_rva']:08X}.",
                        race=group["race"], page=page, slot=row["slot"], icon=str(row["icon_id"]),
                        producer_types=owners, source_array=group["card_id"], source_row=index,
                        source_callback=f"0x{callback:08X}",
                        visibility_callback=f"0x{row['primary_rva']:08X}",
                        visibility_parameter=str(gate_arg), action_parameter=str(parameter),
                        tooltip_token=str(row["text_id"]), target_mask=str(row["target_word"]),
                        action="Source Callback")
            if callback == 0xACD90 and 0 <= parameter <= 57:
                card.update(action="Train Unit", unit_type=parameter, name=f"Train unit {parameter}")
            elif callback == 0xD8AD0 and 58 <= parameter <= 104:
                card.update(action="Build Structure", building_type=parameter, name=f"Build structure {parameter}")
            elif callback == 0xAD180 and 58 <= parameter <= 104:
                card.update(action="Upgrade Building", building_type=parameter, name=f"Upgrade building {parameter}")
            elif callback == 0xACDD0 and gate_arg in spells:
                spell=spells[gate_arg]
                card.update(action="Research Spell", spell=spell, name=f"Research {spell}")
            elif callback == 0xAD140 and row["text_id"] in upgrade_text:
                upgrade=upgrade_text[row["text_id"]]
                card.update(action="Research Upgrade", upgrade=upgrade, name=f"Research {upgrade}")
            elif callback == 0xE2B20 and gate_arg in spells and spells[gate_arg] in SPELL_TARGETS:
                spell=spells[gate_arg]
                card.update(action="Cast Native Spell", spell=spell, target=SPELL_TARGETS[spell], name=spell)
            result.append(normalize_card(card, len(result) + 1))
    return result


def enable_cross_faction(cards: list[dict[str, Any]]) -> int:
    """Add the opposite-race producer to every racial source-card definition."""
    changed = 0
    for index, raw in enumerate(cards):
        card = normalize_card(raw, index + 1)
        if card["race"] not in {"Human", "Orc"}: continue
        expanded = set(card["producer_types"])
        expanded.update(RACE_COUNTERPARTS[value] for value in list(expanded) if value in RACE_COUNTERPARTS)
        if expanded != set(card["producer_types"]) or not card["allow_cross_faction"]:
            card["producer_types"] = sorted(expanded); card["allow_cross_faction"] = True
            cards[index] = card; changed += 1
    return changed


def duplicate_cards(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [deepcopy(normalize_card(card, index + 1)) for index, card in enumerate(cards)]
