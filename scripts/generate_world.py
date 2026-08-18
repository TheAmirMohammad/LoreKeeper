"""Generate the invented game world 'Ashfall' into data/world (deterministic, seed 7).

Hand-written design docs and anchor items live here; filler items/drops/quests are generated.
All content is original. Re-running overwrites data/world.
"""

import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data" / "world"
rng = random.Random(7)

DOCS = {
    "combat-rules-1.0": (
        "Combat Rules",
        "combat",
        "design",
        "combat-rules",
        "1.0",
        "1.1",
        "2026-01-10",
        "public",
        """
## Overview
Combat in Ashfall is real-time with a stamina bar. Every attack costs stamina and a dodge costs 20 stamina.

## Critical hits
The critical hit chance is capped at 50 percent. Crit damage is 150 percent of normal damage.

## Stamina
Stamina regenerates at 10 points per second when no action is taken. The maximum stamina is 100.
""",
    ),
    "combat-rules-1.2": (
        "Combat Rules",
        "combat",
        "design",
        "combat-rules",
        "1.2",
        "",
        "2026-05-12",
        "public",
        """
## Overview
Combat in Ashfall is real-time with a stamina bar. Every attack costs stamina and a dodge costs 25 stamina.

## Critical hits
The critical hit chance is capped at 40 percent. Crit damage is 150 percent of normal damage.
Crit chance above the cap from gear is wasted, so balance gear sets accordingly.

## Stamina
Stamina regenerates at 12 points per second when no action is taken. The maximum stamina is 100.

## Parry
Version 1.2 adds the parry window: a block pressed within 0.2 seconds of impact negates damage and restores 15 stamina.
""",
    ),
    "crafting-1.0": (
        "Crafting Guide",
        "crafting",
        "wiki",
        "crafting-guide",
        "1.0",
        "1.0",
        "2026-01-12",
        "public",
        """
## Forge basics
Weapons and armor are made at a forge using ore and ember dust. A forge session takes 30 seconds.

## Salvage
Salvaging a rare item returns 50 percent of its crafting materials.
""",
    ),
    "crafting-1.1": (
        "Crafting Guide",
        "crafting",
        "wiki",
        "crafting-guide",
        "1.1",
        "",
        "2026-03-05",
        "public",
        """
## Forge basics
Weapons and armor are made at a forge using ore and ember dust. A forge session takes 20 seconds.

## Salvage
Salvaging a rare item returns 70 percent of its crafting materials.

## Enchanting
Version 1.1 introduces enchanting: spend one soul shard to add a fire resistance bonus to armor.
""",
    ),
    "economy-design": (
        "Economy Design",
        "economy",
        "design",
        "economy-design",
        "1.0",
        "",
        "2026-01-08",
        "public",
        """
## Gold sinks
The main gold sinks are repair fees, forge fees and the auction house tax. The auction house tax is 5 percent of the sale price.

## Gold sources
Gold enters the economy from monster drops, quest rewards and vendor sales. Vendors buy items at 40 percent of base price.

## Inflation guard
Daily gold from monsters is capped per player at 5000 gold to limit bot farming.
""",
    ),
    "world-lore": (
        "World of Ashfall",
        "world",
        "wiki",
        "world-lore",
        "1.0",
        "",
        "2026-01-05",
        "public",
        """
## The Ashfall
Seventy years ago the Ember Crown shattered and ash fell over the Emberlands. Cities now cluster around surviving forges.

## Regions
The Emberlands has four regions: Cinderport, the Slag Wastes, Hollowmere and the Ashen Peaks.
Cinderport is the starting city and trade hub. The Slag Wastes hold molten rivers and golem nests.

## Factions
Two factions compete for the forges: the Forgeguild, who value craft, and the Ash Wardens, who value order.
""",
    ),
    "quest-design": (
        "Quest Design Guidelines",
        "quests",
        "design",
        "quest-design",
        "1.0",
        "",
        "2026-01-09",
        "public",
        """
## Structure
A quest has between three and six steps. Each step has one objective and one reward trigger.

## Level bands
Quests are tuned for a level band of five levels. Players more than five levels above get 50 percent reduced experience.

## Reward rules
Every quest rewards gold and experience. Rare item rewards are only allowed for quests of level 20 or above.
""",
    ),
    "progression-design": (
        "Progression Design",
        "combat",
        "design",
        "progression-design",
        "1.0",
        "",
        "2026-01-07",
        "public",
        """
## Leveling
The level cap is 30 in version 1.0. Experience needed per level grows by 12 percent.

## Gear tiers
Gear rarities are common, uncommon, rare, epic and legendary. Legendary gear drops only from bosses.
""",
    ),
    "vendor-wiki": (
        "Vendors and Shops",
        "economy",
        "wiki",
        "vendor-wiki",
        "1.1",
        "",
        "2026-03-06",
        "public",
        """
## Vendors
Version 1.1 adds travelling vendors in Cinderport. They restock every 24 real hours and sell uncommon gear only.
""",
    ),
    "rift-expansion-internal": (
        "Void Rift Expansion Plan",
        "world",
        "design",
        "rift-expansion",
        "1.3",
        "",
        "2026-08-01",
        "internal",
        """
## Hollow Regent
The Hollow Regent is the boss of the Void Rift raid. It drops the Hollow Crown with a 0.5 percent chance.

## Level cap
The level cap rises from 30 to 35 in version 1.3. This is unannounced.

## Release plan
The Void Rift expansion ships in September. Do not discuss publicly.
""",
    ),
}

CHANGELOG = """# Ashfall Changelog

## 1.0 (2026-01-15)
- Launch of Ashfall with the Emberlands, four regions and 30 levels.
- Combat uses a stamina bar with dodge and block.

## 1.1 (2026-03-10)
- Added enchanting, soul shards and travelling vendors in Cinderport.
- Stormcaller Bow added to the Slag Wastes loot tables.
- Forge sessions are shorter and salvage returns more materials.

## 1.2 (2026-05-20)
- Added the parry window to combat.
- Critical hit chance cap lowered from 50 percent to 40 percent.
- Emberfang Blade attack reduced from 42 to 36.
- Magma Golem drop rate for Emberfang Blade reduced from 6.5 percent to 4.5 percent.
- Added the Wraithglass Dagger and the quest Whispers in the Glass.

## 1.3 (2026-09-01)
- Void Rift expansion with the Hollow Regent boss and the Hollow Crown.
- Level cap raised to 35.
"""

ANCHOR_ITEMS = [
    ("emberfang-blade", "Emberfang Blade", "rare", "weapon", 320, 42, 0, "1.0", "1.1", "public"),
    ("emberfang-blade", "Emberfang Blade", "rare", "weapon", 320, 36, 0, "1.2", "", "public"),
    ("ashen-aegis", "Ashen Aegis", "epic", "shield", 900, 0, 55, "1.0", "", "public"),
    ("cinder-ring", "Cinder Ring", "uncommon", "ring", 120, 0, 4, "1.0", "", "public"),
    ("stormcaller-bow", "Stormcaller Bow", "epic", "weapon", 1100, 61, 0, "1.1", "", "public"),
    ("wraithglass-dagger", "Wraithglass Dagger", "legendary", "weapon", 2500, 78, 0, "1.2", "", "public"),
    ("hollow-crown", "Hollow Crown", "legendary", "helm", 4000, 0, 90, "1.3", "", "internal"),
]
ADJ = [
    "Ashen",
    "Molten",
    "Gilded",
    "Ironbound",
    "Smoldering",
    "Hollow",
    "Cracked",
    "Sunken",
    "Brittle",
    "Obsidian",
    "Scorched",
    "Rusted",
    "Pale",
    "Crimson",
    "Frostbitten",
    "Ember",
    "Slag",
    "Thorned",
]
NOUN = {
    "weapon": ["Cleaver", "Spear", "Mace", "Saber", "Axe", "Hammer"],
    "shield": ["Buckler", "Bulwark", "Ward"],
    "helm": ["Helm", "Cowl", "Visor"],
    "chest": ["Plate", "Hauberk", "Vest"],
    "boots": ["Greaves", "Treads"],
    "ring": ["Band", "Signet"],
}
RARITY = ["common", "uncommon", "rare", "epic"]
PRICE = {"common": (20, 80), "uncommon": (90, 250), "rare": (260, 600), "epic": (700, 1400)}
MONSTERS = [
    ("cinder-wolf", "Cinder Wolf", "Cinderport", 4, 120),
    ("ash-wraith", "Ash Wraith", "Hollowmere", 12, 340),
    ("magma-golem", "Magma Golem", "Slag Wastes", 18, 900),
    ("slag-crawler", "Slag Crawler", "Slag Wastes", 14, 410),
    ("ember-bat", "Ember Bat", "Cinderport", 3, 60),
    ("peak-harpy", "Peak Harpy", "Ashen Peaks", 22, 520),
    ("bog-lurker", "Bog Lurker", "Hollowmere", 10, 300),
    ("ash-warden-scout", "Ash Warden Scout", "Cinderport", 8, 250),
    ("obsidian-sentinel", "Obsidian Sentinel", "Ashen Peaks", 26, 1300),
    ("flame-moth", "Flame Moth", "Cinderport", 2, 40),
    ("char-hound", "Char Hound", "Slag Wastes", 16, 380),
    ("hollow-stag", "Hollow Stag", "Hollowmere", 9, 280),
    ("peak-yeti", "Peak Yeti", "Ashen Peaks", 24, 980),
    ("tar-slime", "Tar Slime", "Slag Wastes", 6, 150),
    ("ember-drake", "Ember Drake", "Ashen Peaks", 29, 2600),
]
STEPS = [
    "Speak to {n} in {r}",
    "Collect {k} ash samples",
    "Defeat the {m}",
    "Return to {n}",
    "Escort the caravan through {r}",
    "Light the beacon at the old forge",
    "Recover the lost ledger",
    "Report to the Forgeguild",
]
NPC = ["Maren", "Old Tolk", "Sister Vey", "Brannoch", "Ilse", "Garrow", "Pell", "Dunmore"]


def vf_ok(csvrows, path, header):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(csvrows)


def main() -> None:
    for d in (ROOT / "docs", ROOT / "tables", ROOT / "quests"):
        d.mkdir(parents=True, exist_ok=True)
        for p in d.glob("*"):
            p.unlink()
    for did, (title, system, dt, topic, vf, vt, date, access, body) in DOCS.items():
        fm = (
            f"---\nid: {did}\ntitle: {title}\nsystem: {system}\ndoc_type: {dt}\ntopic: {topic}\n"
            f'version_from: "{vf}"\nversion_to: "{vt}"\ndate: {date}\naccess: {access}\n---\n'
        )
        (ROOT / "docs" / f"{did}.md").write_text(f"{fm}# {title}\n{body.lstrip(chr(10))}")
    (ROOT / "changelog.md").write_text(CHANGELOG)

    items = list(ANCHOR_ITEMS)
    used = {i[1] for i in items}
    while len({i[0] for i in items}) < 60:
        slot = rng.choice(list(NOUN))
        name = f"{rng.choice(ADJ)} {rng.choice(NOUN[slot])}"
        if name in used:
            continue
        used.add(name)
        r = rng.choice(RARITY)
        price = rng.randrange(*PRICE[r])
        atk = rng.randrange(8, 60) if slot == "weapon" else 0
        dfn = (
            rng.randrange(3, 50)
            if slot != "weapon" and slot != "ring"
            else (rng.randrange(1, 8) if slot == "ring" else 0)
        )
        vf = rng.choice(["1.0", "1.0", "1.0", "1.1", "1.2"])
        items.append((name.lower().replace(" ", "-"), name, r, slot, price, atk, dfn, vf, "", "public"))
    hdr = ["id", "name", "rarity", "slot", "base_price", "attack", "defense", "version_from", "version_to", "access"]
    vf_ok(items, ROOT / "tables" / "items.csv", hdr)

    mons = [(m[0], m[1], m[2], m[3], m[4], "1.0", "", "public") for m in MONSTERS]
    mons.append(("hollow-regent", "Hollow Regent", "Void Rift", 35, 9000, "1.3", "", "internal"))
    vf_ok(
        mons,
        ROOT / "tables" / "monsters.csv",
        ["id", "name", "region", "level", "hp", "version_from", "version_to", "access"],
    )

    drops = [
        ("emberfang-blade", "Cinder Wolf", 4.0, "1.0", "", "public"),
        ("emberfang-blade", "Ash Wraith", 2.5, "1.0", "", "public"),
        ("emberfang-blade", "Magma Golem", 6.5, "1.0", "1.1", "public"),
        ("emberfang-blade", "Magma Golem", 4.5, "1.2", "", "public"),
        ("stormcaller-bow", "Slag Crawler", 1.5, "1.1", "", "public"),
        ("ashen-aegis", "Obsidian Sentinel", 2.0, "1.0", "", "public"),
        ("wraithglass-dagger", "Ember Drake", 0.8, "1.2", "", "public"),
        ("hollow-crown", "Hollow Regent", 0.5, "1.3", "", "internal"),
    ]
    anchored = {d[0] for d in drops}
    for it in items:
        if it[0] in anchored or it[9] != "public":
            continue
        anchored.add(it[0])
        for m in rng.sample(MONSTERS, rng.choice([1, 2])):
            drops.append((it[0], m[1], round(rng.uniform(0.5, 12.0), 1), it[7], "", "public"))
    names = {i[0]: i[1] for i in items}
    drops = [(d[0], names[d[0]], *d[1:]) for d in drops]
    hdr_d = ["item_id", "item_name", "monster", "drop_rate_pct", "version_from", "version_to", "access"]
    vf_ok(drops, ROOT / "tables" / "drops.csv", hdr_d)

    quests = [
        {
            "id": "whispers-in-the-glass",
            "title": "Whispers in the Glass",
            "region": "Hollowmere",
            "level": 20,
            "steps": [
                "Speak to Sister Vey in Hollowmere",
                "Collect 5 glass shards from Ash Wraiths",
                "Return the shards to Sister Vey",
                "Defeat the Glass Echo",
            ],
            "reward": "Wraithglass Dagger",
            "version_from": "1.2",
            "version_to": "",
            "access": "public",
        },
        {
            "id": "the-last-forge",
            "title": "The Last Forge",
            "region": "Cinderport",
            "level": 5,
            "steps": ["Speak to Maren in Cinderport", "Light the beacon at the old forge", "Report to the Forgeguild"],
            "reward": "Cinder Ring",
            "version_from": "1.0",
            "version_to": "",
            "access": "public",
        },
        {
            "id": "into-the-rift",
            "title": "Into the Rift",
            "region": "Void Rift",
            "level": 35,
            "steps": ["Enter the Void Rift", "Defeat the Hollow Regent", "Claim the Hollow Crown"],
            "reward": "Hollow Crown",
            "version_from": "1.3",
            "version_to": "",
            "access": "internal",
        },
    ]
    regions = ["Cinderport", "Slag Wastes", "Hollowmere", "Ashen Peaks"]
    n = 0
    while len(quests) < 25:
        n += 1
        reg = rng.choice(regions)
        lvl = rng.randrange(2, 30)
        mon = (
            rng.choice([m for m in MONSTERS if m[2] == reg])[1] if any(m[2] == reg for m in MONSTERS) else "Cinder Wolf"
        )
        npc = rng.choice(NPC)
        steps = [s.format(n=npc, r=reg, k=rng.randrange(3, 9), m=mon) for s in rng.sample(STEPS, rng.randrange(3, 6))]
        title = f"{rng.choice(ADJ)} {rng.choice(['Errand', 'Hunt', 'Vigil', 'Debt', 'Passage'])} {n}"
        rew = (
            rng.choice(["gold and experience", "gold and a Cinder Ring"])
            if lvl < 20
            else f"gold and {rng.choice(items)[1]}"
        )
        quests.append(
            {
                "id": title.lower().replace(" ", "-"),
                "title": title,
                "region": reg,
                "level": lvl,
                "steps": steps,
                "reward": rew,
                "version_from": rng.choice(["1.0", "1.0", "1.1"]),
                "version_to": "",
                "access": "public",
            }
        )
    (ROOT / "quests" / "quests.json").write_text(json.dumps(quests, indent=2) + "\n")
    print(f"items={len(items)} drops={len(drops)} monsters={len(mons)} quests={len(quests)} docs={len(DOCS)}")


if __name__ == "__main__":
    main()
