from pob2_workbench.xmlparse import extract_xml_data, parse_item_text, parse_xml_tolerant


def test_extract_synthetic_build(synthetic_xml):
    data = extract_xml_data(synthetic_xml)
    assert data["warnings"] == []
    assert data["character"]["class"] == "Witch"
    assert data["character"]["level"] == "80"
    assert data["stats"]["Life"] == "1000"
    assert data["tree"]["allocated_node_count"] == 5
    (group,) = data["skills"]
    assert group["is_main"] and group["active_skill"] == "Fireball"
    assert [g["is_support"] for g in group["gems"]] == [False, True]


def test_grouped_equipment(synthetic_xml):
    data = extract_xml_data(synthetic_xml)
    grouped = data["equipment_grouped"]
    assert [i["display_slot"] for i in grouped["Armour"]] == ["Body Armour"]
    assert [i["display_slot"] for i in grouped["Jewellery & Belt"]] == ["Ring 1"]
    ring = grouped["Jewellery & Belt"][0]
    assert ring["rarity"] == "RARE" and ring["base"] == "Sapphire Ring"
    assert ring["implicits"] == ["+25% to Cold Resistance"]
    assert ring["mods"] == ["+20 to maximum Life", "+15% to Fire Resistance"]


def test_unequipped_and_jewel_items_are_grouped():
    xml = """<PathOfBuilding2>
      <Items activeItemSet="1">
        <Item id="1">Rarity: RARE
Spare
Ruby Ring
Item Level: 70
+10 to maximum Life</Item>
        <Item id="2">Rarity: UNIQUE
Some Jewel
Ruby
Radius: Large</Item>
        <ItemSet id="1"/>
      </Items>
      <Tree activeSpec="1"><Spec treeVersion="0_5"><Sockets><Socket nodeId="26725" itemId="2"/></Sockets></Spec></Tree>
    </PathOfBuilding2>"""
    grouped = extract_xml_data(xml)["equipment_grouped"]
    assert grouped["Unequipped / Other"][0]["name"] == "Spare"
    assert grouped["Socketed Jewels"][0]["display_slot"] == "Jewel Socket 26725"


def test_item_text_parsing_strips_pob_tags():
    item = parse_item_text(
        "Rarity: UNIQUE\nKaom's Heart\nConqueror Plate\nArmour: 595\nQuality: 20\nLevelReq: 68\n"
        "Implicits: 1\n{range:0.5}(30-40)% increased Stun Threshold\n{crafted}+1500 to maximum Life\nCorrupted"
    )
    assert item["name"] == "Kaom's Heart" and item["base"] == "Conqueror Plate"
    assert item["defences"] == ["Armour: 595"]
    assert item["implicits"] == ["(30-40)% increased Stun Threshold"]
    assert item["mods"] == ["+1500 to maximum Life"]
    assert item["corrupted"] is True and item["level_req"] == "68"


def test_truncated_xml_recovers_complete_sections(synthetic_xml):
    cut = synthetic_xml.index("</Item>", synthetic_xml.index('<Item id="1">')) + len("</Item>")
    truncated = synthetic_xml[:cut] + "\n<Item id=\"2\">Rarity: RARE\nHalf an ite"
    root, warning = parse_xml_tolerant(truncated)
    assert warning and "truncated" in warning.lower()
    assert root.find("Build").attrib["className"] == "Witch"
    assert root.find("Skills") is not None and len(root.find("Skills").findall("SkillSet/Skill")) == 1
    items = root.find("Items").findall("Item")
    assert [i.attrib["id"] for i in items] == ["1"]
    assert root.find("Tree").find("Spec").attrib["nodes"].startswith("4739")


def test_truncated_xml_end_to_end_extract(synthetic_xml):
    data = extract_xml_data(synthetic_xml[: synthetic_xml.index("<Config")])
    assert data["warnings"], "truncation must be surfaced"
    assert data["character"]["class"] == "Witch"
    assert data["skills"] and data["items"]


def test_config_quest_rewards_are_separated():
    xml = """<PathOfBuilding2><Config activeConfigSet="1"><ConfigSet id="1">
        <Input name="questActTwoSpirit" string="Spirit"/>
        <Input name="conditionEnemyChilled" boolean="true"/>
        <Input name="multiplierPowerCharges" number="3"/>
    </ConfigSet></Config></PathOfBuilding2>"""
    cfg = extract_xml_data(xml)["config"]
    assert cfg["quest_rewards"][0]["reward"] == "Spirit"
    assert cfg["combat_conditions"][0]["name"] == "conditionEnemyChilled"
    assert cfg["multipliers"][0]["value"] == "3"
