"""The script against two invented islands (small_islands.py), and against known facts of the real mod where the game is installed."""
import collections
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scripts')]
import small_islands  # noqa: E402
import wiki_data  # noqa: E402
from map_script import MapScript  # noqa: E402
from nation_data import Data  # noqa: E402

REPO = HERE.parents[3]


@pytest.fixture(scope='module')
def folders(tmp_path_factory):
    folder = tmp_path_factory.mktemp('islands')
    return small_islands.write(folder / 'mod', small_islands.MOD), small_islands.write(folder / 'game', small_islands.GAME)


def look(folders, *nations, hand=None):
    return Seen(wiki_data.Wiki(Data([folders[0]], folders[1]), nations, hand).doc())


class Seen:
    def __init__(self, doc):
        self.doc, self.things = doc, {t['id']: t for t in doc['things']}

    def to(self, a, how, **more):
        return {x['to'].split(':')[1] for x in self.doc['links'] if x['from'] == a and x['how'] == how and all(x.get(k) == v for k, v in more.items())}


@pytest.fixture(scope='module')
def islands(folders):
    return look(folders, 'River')


# ---- how much room a thing gets ---------------------------------------------------------------------------------------
def test_a_page_for_what_the_mod_made_a_name_for_the_original_game(islands):
    show = {i: t['show'] for i, t in islands.things.items()}
    assert {show[i] for i in ('map:isle', 'civ:river', 'city:river', 'civ:corsairs', 'tech:captainred', 'unit:corsair', 'unit:frigate', 'unit:lamp')} == {'page'}
    assert {show[i] for i in ('unit:elkarcher', 'tech:elkdance', 'unit:barn', 'tech:cardbarns')} == {'name'}
    assert {show[i] for i in ('tech:rum', 'tech:buildlamp', 'tech:elkfeast')} == {'line'}


def test_a_line_has_one_owner(islands):
    owner = {i: t.get('owner') for i, t in islands.things.items() if t['show'] == 'line'}
    assert owner == {'tech:rum': 'civ:corsairs', 'tech:pickcaptain': 'civ:corsairs', 'tech:buildlamp': 'tech:captainred', 'tech:elkfeast': 'civ:elk', 'tech:elksong': 'civ:elk', 'unit:lampwagon': 'unit:lamp', 'tech:parade': 'tech:newfriends'}


def test_what_no_player_meets_is_not_there(islands):
    assert not {'unit:neverseen', 'unit:forgotten', 'tech:stranger', 'unit:frigateorder', 'unit:slooporder', 'tech:orderfrigate'} & set(islands.things)


def test_texts_and_pictures_of_the_original_game_are_marked(islands):
    assert 'help' not in islands.things['tech:elkdance'] and islands.things['tech:rum']['help'] == 'Corsairs fight lnoger.'
    assert islands.things['unit:corsair']['picture'] == {'file': 'data/wpfg/resources/corsair.png', 'ours': True}
    assert islands.things['unit:elkarcher']['picture']['ours'] is False


# ---- numbers ------------------------------------------------------------------------------------------------------------
def test_the_attacks_of_a_unit_are_numbers(islands):
    corsair = islands.things['unit:corsair']
    assert corsair['attacks'] == [{'kind': 'ranged', 'damage': 20, 'every': 3, 'range': 12, 'against': [[3, ['cavalry']], [0.5, ['outlaws']]], 'ages': [{'age': 3, 'damage': 22}]},
                                  {'kind': 'hand', 'damage': 10, 'every': 1.5, 'ages': [{'age': 3, 'damage': 11}]}]
    assert corsair['powers'] == [{'name': 'Mighty Roar', 'damage': 220, 'range': 16, 'area': 4, 'again': 60, 'picture': {'file': 'data/wpfg/resources/roar.png', 'ours': False}}]


def test_a_unit_grows_with_the_ages_and_is_not_the_same_in_a_nation(islands):
    corsair = islands.things['unit:corsair']
    assert corsair['facts'] == {'hitpoints': 100} and corsair['ages'] == [{'age': 3, 'hitpoints': 150}]
    assert corsair['nations'] == {'civ:river': {'facts': {'hitpoints': 150}, 'ages': [{'age': 3, 'hitpoints': 200}]}}


def test_no_number_of_the_original_game(islands):
    assert not [i for i, t in islands.things.items() if t['show'] == 'name' and ({'attacks', 'powers', 'ages'} & set(t) or t['kind'] != 'native' and 'facts' in t)]


def test_a_button_and_its_unit_that_disagree_are_reported(tmp_path, folders):
    text = small_islands.MOD['data/protomods.xml'].replace(small_islands.unit('Frigate', 203, 'Ship', 'AbstractWarship'), small_islands.unit('Frigate', 203, 'Ship', 'AbstractWarship', more='<buildlimit>3</buildlimit>'))
    seen = look((small_islands.write(tmp_path / 'mod', {**small_islands.MOD, 'data/protomods.xml': text}), folders[1]))
    assert seen.things['unit:frigate']['facts']['limit'] == 1 and 'unit:frigate (Frigate): its button allows 1, the unit itself 3' in seen.doc['problems']


# ---- natives and the leaders they offer ---------------------------------------------------------------------------------
def test_the_name_of_natives_is_the_name_of_their_settlement(islands):
    assert (islands.things['civ:corsairs']['name'], islands.things['civ:corsairs']['origin']) == ('Corsair Cove', 'new')
    assert (islands.things['civ:elk']['name'], islands.things['civ:elk']['origin']) == ('Elk Village', 'extended')


def test_natives_whose_record_does_not_say_so(islands):
    """the oldest natives of the game have no `subcivtype`; a settlement alone makes no natives, and neither does a nation with a settlement"""
    assert islands.to('map:reef', 'has') == {'elk', 'corsairs', 'wolves'}
    wolves = islands.things['civ:wolves']
    assert (wolves['kind'], wolves['name'], wolves['origin'], wolves['show']) == ('native', 'Wolf Village', 'original', 'name')
    assert wolves['settlements'] == ['unit:socketwolf'] and islands.to('civ:wolves', 'trains', map='map:reef') == {'wolfrider'}
    assert not {'civ:salt', 'civ:hill'} & set(islands.things)


def test_each_map_offers_its_own_leaders(islands):
    """Isle asks after the choice, Reef in an effect of its own; a leader that a trigger gives at once is the choice of the computer player"""
    assert islands.to('civ:corsairs', 'offers', map='map:isle') == {'captainred'}
    assert islands.to('civ:corsairs', 'offers', map='map:reef') == {'captainblue'}


def test_an_upgrade_that_only_a_map_type_opens(islands):
    assert islands.to('civ:elk', 'researches', map='map:isle') == {'elkdance'}
    assert islands.to('civ:elk', 'researches', map='map:reef') == {'elkdance', 'elkfeast'}
    changes = {c['thing']: c for x in islands.doc['links'] if x['from'] == 'map:reef' for c in x.get('changes', ())}
    assert (changes['tech:elkfeast']['name'], changes['tech:elkfeast']['help']) == ('Great Elk Feast', 'Only on hero maps.')
    assert changes['tech:rum']['by'] == ['reefgift'] and 'hitpoints +30%' in ' '.join(changes['tech:rum']['says'])


def test_an_order_is_told_as_the_ship_it_brings(islands):
    assert islands.to('civ:corsairs', 'trains', map='map:isle') == {'corsair', 'sloop'}
    assert islands.things['unit:sloop']['facts']['cost'] == {'wood': 300}
    assert next(x['count'] for x in islands.doc['links'] if x['to'] == 'unit:sloop') == 2
    assert islands.to('tech:captainred', 'trains') == {'frigate'}
    assert (islands.things['unit:frigate']['facts']['cost'], islands.things['unit:frigate']['facts']['limit']) == ({'coin': 700}, 1)


def test_a_stand_in_is_trained_where_its_button_stands(islands):
    needs = {x['to']: x['needs'] for x in islands.doc['links'] if x['from'] == 'unit:tradingpost' and x['how'] == 'trains' and not x.get('nation')}
    assert needs['unit:sloop'] == ['civ:corsairs'] and needs['unit:frigate'] == ['tech:captainred']
    assert not {'unit:slooporder', 'unit:frigateorder'} & set(needs)
    assert islands.things['unit:tradingpost']['show'] == 'name' and 'facts' not in islands.things['unit:tradingpost']


def test_a_building_that_nobody_meets_trains_nothing(tmp_path, folders):
    mod = dict(small_islands.MOD)
    s = small_islands
    mod['data/protomods.xml'] = mod['data/protomods.xml'].replace('</protomods>', s.unit('LostDock', 9999, 'Building') + '</protomods>')
    mod['data/techtreemods.xml'] = mod['data/techtreemods.xml'].replace(s.button('proto', 'FrigateOrder'), '<effect type="CommandAdd" proto="FrigateOrder"><target type="ProtoUnit">LostDock</target></effect>')
    seen = look((s.write(tmp_path / 'mod', mod), folders[1]))
    assert 'unit:lostdock' not in seen.things and 'frigate' not in seen.to('unit:tradingpost', 'trains')
    assert seen.to('tech:captainred', 'trains') == {'frigate'}


def test_a_gift_that_comes_in_a_later_age(islands):
    assert [(x['to'], x['age']) for x in islands.doc['links'] if x['from'] == 'tech:captainred' and x['how'] == 'sends'] == [('unit:redhero', 3)]
    assert islands.things['tech:captainred']['later'][0]['age'] == 3


def test_a_button_names_who_allows_it(islands):
    x = next(x for x in islands.doc['links'] if x['from'] == 'unit:lamp' and x['to'] == 'unit:keeper')
    assert x['needs'] == ['tech:buildlamp', 'tech:captainblue'] or x['needs'] == ['tech:captainblue', 'tech:buildlamp']


def test_the_same_facts_for_all_natives(islands):
    facts = {i: islands.things[i]['facts'] for i in ('civ:corsairs', 'civ:elk')}
    assert facts['civ:corsairs'] == {'upgrades': 'politicians', 'maps': 2, 'politicians': 2, 'technologies': 2, 'differs': ['politicians', 'map bonus']}
    assert facts['civ:elk'] == {'upgrades': 'expansion', 'maps': 2, 'politicians': 0, 'technologies': 0, 'differs': ['expansion']}


def test_an_expansion_is_new_and_adds_a_button(islands):
    """the original dance has no new button, the song that the feast opens is an ordinary technology"""
    assert {i: islands.things[i]['kind'] for i in ('tech:elkfeast', 'tech:elkdance', 'tech:elksong')} == {'tech:elkfeast': 'expansion', 'tech:elkdance': 'technology', 'tech:elksong': 'technology'}


# ---- variations: what one settlement of natives shows ---------------------------------------------------------------------
STORM = r"""void main(void)
{
    rmSetMapSize(300, 300);
    rmSetSubCiv(0, "Elk");
    int side = rmRandInt(1, 2);
    if (side == 1) { rmCreateTrigger("North"); rmAddTriggerEffect("ZP Set Tech Status (XS)"); rmSetTriggerEffectParam("TechID", "cTechNorth"); rmSetTriggerEffectParamInt("Status", 2); }
    else { rmCreateTrigger("South"); rmAddTriggerEffect("ZP Set Tech Status (XS)"); rmSetTriggerEffectParam("TechID", "cTechSouth"); rmSetTriggerEffectParamInt("Status", 2); }
}
"""


@pytest.fixture(scope='module')
def storm(tmp_path_factory, folders):
    """one more map, where chance decides which Elk live there: in the north they feast, in the south they feast in another way, look different and have a power"""
    s = small_islands
    feast = lambda name, new, more='': s.tech(name, '', s.status('obtainable', 'ElkFeast') + s.button('tech', 'ElkFeast') + '<effect type="SetName" tech="ElkFeast" newname="%s"></effect>' % new + more)
    look_ = '<effect type="Data" subtype="CopyUnitPortraitAndIcon" unittype="ElkArcher"><target type="ProtoUnit">Corsair</target></effect><effect type="SetName" proto="ElkArcher" newname="402"></effect>'
    call = s.status('obtainable', 'ElkCall') + '<effect type="CommandAdd" command="CallCommand"><target type="ProtoUnit">TradingPost</target></effect>'
    techs = feast('North', 400) + feast('South', 401, look_ + call) + s.tech('ElkCall').replace('<effects>', '<prereqs><techstatus status="Active">ElkFeast</techstatus></prereqs><effects>')
    more = {'randmaps/storm.xs': STORM, 'randmaps/storm.xml': '<mapinfo details="303" displayNameID="302" loadDetails=""></mapinfo>',
            'data/techtreemods.xml': s.MOD['data/techtreemods.xml'].replace('</techtreemods>', techs + '</techtreemods>'),
            'data/protounitcommandmods.xml': '<protounitcommandmods><protounitcommand><name>CallCommand</name><associatedtech>ElkCall</associatedtech><castpower/><associatedpower>Call</associatedpower><subciv>Elk</subciv></protounitcommand></protounitcommandmods>',
            'data/abilities/powermods.xml': s.MOD['data/abilities/powermods.xml'].replace('</powers>', '<power name="Call"><displaynameid>403</displaynameid><rolloverid>404</rolloverid></power></powers>'),
            'data/strings/english/stringmods.xml': s.MOD['data/strings/english/stringmods.xml'].replace('</language>', s.strings({400: 'Northern Feast', 401: 'Southern Feast', 402: 'Southern Archer', 403: 'Call of the Elk', 404: 'All Elk come.'}) + '</language>')}
    return look((s.write(tmp_path_factory.mktemp('storm') / 'mod', {**s.MOD, **more}), folders[1]))


def test_a_unit_that_the_map_gives_to_the_natives(tmp_path, folders):
    """a technology of the map swaps the Sloop for a Mortar on the Trading Post; one that moves no button of any natives gives them nothing"""
    s = small_islands
    mod = dict(s.MOD)
    mod['data/protomods.xml'] = mod['data/protomods.xml'].replace('</protomods>', s.unit('Mortar', 205, 'LogicalTypeLandMilitary') + s.unit('Stray', 206, 'LogicalTypeLandMilitary') + '</protomods>')
    swap = s.tech('ColdCove', '', s.button('proto', 'SloopOrder', 'Remove') + s.enable('Mortar') + s.button('proto', 'Mortar') + s.enable('Keeper'))
    mod['data/techtreemods.xml'] = mod['data/techtreemods.xml'].replace('</techtreemods>', swap + s.tech('Fair', '', s.enable('Stray') + s.button('proto', 'Stray')) + '</techtreemods>')
    mod['data/mapspecifictechmods.xml'] = '<mods><map name="heromap"><forcetech>HeroMap</forcetech><forcetech>ColdCove</forcetech><forcetech>Fair</forcetech></map></mods>'
    seen = look((s.write(tmp_path / 'mod', mod), folders[1]))
    shown = {m: v['units'] for v in seen.things['civ:corsairs']['variations'] for m in v['maps']}
    assert shown == {'map:isle': ['unit:corsair', 'unit:sloop'], 'map:reef': ['unit:corsair', 'unit:mortar']}
    assert 'mortar' in seen.to('civ:corsairs', 'trains', map='map:reef') and 'mortar' not in seen.to('civ:corsairs', 'trains', map='map:isle')
    assert not [n['id'] for n in seen.things.values() if n['kind'] == 'native' and 'unit:stray' in str(n['variations'])] and 'mortar' not in seen.to('civ:elk', 'trains')


def test_a_technology_of_the_independence_mode_stands_apart(tmp_path, folders):
    s = small_islands
    free = s.tech('DEIndependence') + s.tech('FreeRum', 222).replace('<effects>', '<prereqs><techstatus status="Active">DEIndependence</techstatus></prereqs><effects>')
    mod = {**s.MOD, 'data/techtreemods.xml': s.MOD['data/techtreemods.xml'].replace(s.status('obtainable', 'Rum'), s.status('obtainable', 'Rum') + s.status('obtainable', 'FreeRum')).replace('</techtreemods>', free + '</techtreemods>'),
           'data/protomods.xml': s.MOD['data/protomods.xml'].replace('<tech row="1" page="2" column="0">Rum</tech>', '<tech row="1" page="2" column="0">Rum</tech><tech row="1" page="2" column="5">FreeRum</tech>')}
    corsairs, = look((s.write(tmp_path / 'mod', mod), folders[1])).things['civ:corsairs']['variations']
    assert (corsairs['technologies'], corsairs['only_in_independence_mode']) == (['tech:rum'], ['tech:freerum'])


def test_every_native_has_variations_and_they_cover_its_maps(islands, storm):
    for seen in (islands, storm):
        for n in (t for t in seen.things.values() if t['kind'] == 'native'):
            assert all(v['units'] and (v.get('technologies') or n['id'] == 'civ:wolves') for v in n['variations']), n['id']         # the Trading Post of this game has no dance for the Wolves
            assert {m for v in n['variations'] for m in v['maps']} == {x['from'] for x in seen.doc['links'] if x['how'] == 'has' and x['to'] == n['id'] and x['from'].startswith('map:')}


def test_a_variation_holds_what_one_settlement_shows(islands):
    plain, feast = islands.things['civ:elk']['variations']
    assert plain == {'maps': ['map:isle'], 'units': ['unit:elkarcher'], 'technologies': ['tech:elkdance']}
    assert (feast['maps'], feast['expansion'], feast['technologies']) == (['map:reef'], ['tech:elkfeast'], ['tech:elkdance'])
    assert feast['looks'] == {'tech:elkfeast': {'name': 'Great Elk Feast', 'help': 'Only on hero maps.'}}


def test_the_button_that_opens_the_choice_is_no_technology_of_the_settlement(islands):
    corsairs, = islands.things['civ:corsairs']['variations']
    assert corsairs == {'maps': ['map:isle', 'map:reef'], 'units': ['unit:corsair', 'unit:sloop'], 'technologies': ['tech:rum']}


def test_a_map_that_rolls_dice_has_one_variation_for_each_result(storm):
    """and none for the case that nothing was rolled, because then these natives are not there"""
    north, south = [v for v in storm.things['civ:elk']['variations'] if v['maps'] == ['map:storm']]
    assert [v['looks']['tech:elkfeast']['name'] for v in (north, south)] == ['Northern Feast', 'Southern Feast'] and set(north['looks']) == {'tech:elkfeast'}
    assert south['looks']['unit:elkarcher'] == {'name': 'Southern Archer', 'picture': {'file': 'data/wpfg/resources/corsair.png', 'ours': True}}


def test_a_power_of_the_natives_is_an_ability(storm):
    """its technology has no name, the button takes name and text from the power"""
    north, south = [v for v in storm.things['civ:elk']['variations'] if v['maps'] == ['map:storm']]
    assert south['abilities'] == ['tech:elkcall'] and 'abilities' not in north and 'tech:elkcall' not in south['technologies']
    assert (storm.things['tech:elkcall']['name'], storm.things['tech:elkcall']['help']) == ('Call of the Elk', 'All Elk come.')


def test_a_copy_of_the_original_names_its_original(tmp_path, folders):
    text = small_islands.MOD['data/protomods.xml'].replace('</protomods>', small_islands.unit('zpElkArcherClone', 101) + '</protomods>')
    wiki = wiki_data.Wiki(Data([small_islands.write(tmp_path / 'mod', {**small_islands.MOD, 'data/protomods.xml': text})], folders[1]), (), None)
    assert wiki.copied('zpelkarcherclone', wiki.data.units) == 'elkarcher' and wiki.copied('corsair', wiki.data.units) is None and wiki.copied('elkarcher', wiki.data.units) is None


def test_what_stands_in_an_if_does_not_happen_in_every_match():
    given = lambda text: [(g['tech'], g.get('sometimes')) for g in MapScript('void main(void) { %s }' % text).gives()]
    give = lambda t: 'rmCreateTrigger("%s"); rmAddTriggerEffect("ZP Set Tech Status (XS)"); rmSetTriggerEffectParam("TechID", "cTech%s"); rmSetTriggerEffectParamInt("Status", 2);' % (t, t)
    assert given(give('A') + 'if (dice == 1) { ' + give('B') + ' } else { ' + give('C') + ' } for (k = 1; <= 2) { ' + give('D') + ' }') == [('a', None), ('b', ['dice == 1']), ('c', ['not dice == 1']), ('d', None)]


def test_a_politician_shows_the_big_portrait(islands):
    assert islands.things['tech:captainred']['picture']['file'] == 'data/wpfg/resources/red_big.png' and 'picture' not in islands.things['tech:captainblue']


# ---- maps ---------------------------------------------------------------------------------------------------------------
def test_the_facts_of_a_map(islands):
    isle = islands.things['map:isle']
    assert isle['facts'] == {'size': [89, 99], 'size_with_8': [126, 136], 'routes': ['dirt'], 'players_at_most': 4, 'rules': ['TwoTeams'], 'treaty': False, 'hunt': ['Deer'], 'herd': ['Goat'], 'mine': ['Gold Mine'], 'sunken': ['Sunken Ship']}
    lives = {x['name']: x for x in isle['lives']}
    assert list(lives) == ['Deer', 'Goat', 'Gold Mine', 'Sunken Ship'], 'the zebra of the decorated zoo does not live there'
    assert lives['Gold Mine']['picture']['file'].endswith('gold mine.png') and lives['Gold Mine']['unit'] == 'goldmine' and lives['Deer']['picture'] is None
    assert isle['texts']['about'][1] == {'head': 'DEFENDERS', 'text': ['Hold the cove.']} and isle['filters'] == ['Sea']
    assert isle['pictures']['icon']['file'] == 'data/wpfg/resources/images/icons/random_map/isle/isle_mini.png'
    assert islands.to('map:isle', 'has') == {'corsairs', 'elk'}


def test_the_same_picture_twice_is_one_picture(islands):
    assert [p['file'][-11:] for p in islands.things['map:isle']['pictures']['screens']] == ['isle_01.png', 'isle_03.png']


def test_a_size_that_chance_decides_is_left_out(islands):
    assert 'size' not in islands.things['map:reef'].get('facts', {})


def test_a_script_is_read_without_its_comments():
    m = MapScript('void main(void) { string a = "x//y"; rmSetSubCiv(0, a); // rmSetSubCiv(1, "No");\n rmSetMapSize(100, 100 /* 200 */); }')
    assert m.natives() == ['x//y'] and m.size(2) == (100, 100)


# ---- a nation -----------------------------------------------------------------------------------------------------------
def test_a_nation_brings_its_sheet_and_its_city(islands):
    river = islands.things['civ:river']
    assert river['kind'] == 'nation' and {'villagers', 'buildings', 'units', 'cards'} <= {s['id'] for s in river['sheet']['sections']}
    assert islands.to('civ:river', 'city') == {'river'} and islands.to('city:river', 'card') == {'cardbarns', 'cardguards'}
    assert islands.to('unit:camp', 'trains', nation='civ:river') == {'guard'} and islands.to('unit:camp', 'researches') == {'betterguards'}


def test_an_ally_is_a_politician_of_the_nation(islands):
    assert islands.to('civ:river', 'offers') == {'oldfriends', 'newfriends'}
    assert [(islands.things[i]['kind'], islands.things[i]['show']) for i in ('tech:newfriends', 'tech:oldfriends')] == [('politician', 'page'), ('politician', 'name')]
    assert islands.to('tech:newfriends', 'trains') == {'envoy', 'corsair'} and islands.to('tech:newfriends', 'opens') == {'parade'}
    assert islands.things['unit:envoy']['facts'] == {'cost': {'food': 90}, 'limit': 4, 'hitpoints': 100} and 'unit:envoyorder' not in islands.things


def test_a_nation_that_nobody_asked_for_is_not_there(folders):
    seen = look(folders)
    assert not {i for i in seen.things if i in ('civ:river', 'city:river', 'tech:newfriends', 'unit:envoy')} and 'civ:corsairs' in seen.things


# ---- what a person decides ------------------------------------------------------------------------------------------------
def test_the_part_written_by_hand(folders):
    hand = {'same': {'unit:corsair': ['unit:keeper'], 'unit:gone': ['unit:sloop']}, 'texts': {'map:isle': {'history': 'Long ago.'}, 'map:sunk': {}}, 'right': [['lnoger', 'longer'], ['no such mistake', 'x']]}
    seen = look(folders, hand=hand)
    assert 'unit:keeper' not in seen.things and [x['id'] for x in seen.things['unit:corsair']['also']] == ['unit:keeper']
    assert 'corsair' in seen.to('unit:lamp', 'trains') and 'unit:sloop' in seen.things
    assert seen.things['map:isle']['by_hand'] == {'history': 'Long ago.'} and seen.things['tech:rum']['help'] == 'Corsairs fight longer.'
    old = [p for p in seen.doc['problems'] if p.startswith('by hand')]
    assert len(old) == 3 and all(any(w in p for p in old) for w in ('unit:gone', 'map:sunk', 'no such mistake'))


def test_two_records_with_one_name_are_reported(tmp_path, folders):
    text = small_islands.MOD['data/techtreemods.xml'].replace('unittype="RedHero" ', 'unittype="RedHero" unittype2="" ').replace(small_islands.send('LampWagon'), small_islands.send('LampWagon') + small_islands.send('RedHero2'))
    mod = small_islands.write(tmp_path / 'mod', {**small_islands.MOD, 'data/techtreemods.xml': text})
    assert any('red the bold' in p and 'unit:redhero2' in p for p in look((mod, folders[1])).doc['problems'])


def test_check_says_what_changed(tmp_path, folders, capsys):
    out = tmp_path / 'facts.json'
    assert wiki_data.main(['--mod', folders[0], '--game', folders[1], '--out', str(out)]) == 0
    assert wiki_data.main(['--mod', folders[0], '--game', folders[1], '--check', str(out)]) == 0
    mod = small_islands.write(tmp_path / 'mod', {**small_islands.MOD, 'data/protomods.xml': small_islands.MOD['data/protomods.xml'].replace('>300<', '>350<')})
    capsys.readouterr()
    assert wiki_data.main(['--mod', mod, '--game', folders[1], '--check', str(out)]) == 1
    said = capsys.readouterr().out
    assert 'changed: unit:sloop (Sloop): facts' in said and 'gone' not in said


# ---- the real mod ---------------------------------------------------------------------------------------------------------
@pytest.fixture(scope='module')
def real():
    return Seen(wiki_data.Wiki(Data([REPO])).doc())


@pytest.mark.local('steam')
def test_the_real_mod(real):
    kinds = collections.Counter(t['kind'] for t in real.things.values() if t['show'] == 'page')
    scripts = {p.stem.lower() for f in wiki_data.MAPS for p in (REPO / f).glob('*.xs') if p.with_suffix('.xml').is_file()}
    assert kinds['map'] == len(scripts) >= 50 and kinds['native'] >= 34 and kinds['politician'] >= 73
    assert all(real.to(m, 'has') for m in real.things if m.startswith('map:'))
    assert not [p for p in real.doc['problems'] if 'no page tells it' in p or 'no name' in p]
    sold = {x['to'] for x in real.doc['links'] if x['how'] == 'offers'}
    assert not [i for i, t in real.things.items() if t['kind'] == 'politician' and i not in sold]


@pytest.mark.local('steam')
def test_every_settlement_of_the_real_mod_has_units_and_technologies(real):
    natives = [t for t in real.things.values() if t['kind'] == 'native']
    assert not [n['id'] for n in natives if not all(v.get('units') and v.get('technologies') for v in n.get('variations', [{}]))]
    assert not [n['id'] for n in natives if {m for v in n['variations'] for m in v['maps']} != {x['from'] for x in real.doc['links'] if x['how'] == 'has' and x['to'] == n['id'] and x['from'].startswith('map:')}]
    several = {n['id'].split(':')[1]: len(n['variations']) for n in natives if len(n['variations']) > 1}
    assert several['habsburg'] >= 2 and several['zpscientists'] >= 4


@pytest.mark.local('steam')
def test_known_facts_of_the_real_mod(real):
    assert real.to('map:zplondon', 'has') == {'zpparliament', 'stuart', 'jewish', 'natpirates'}
    assert real.to('map:zpindependencewar', 'has') >= {'iroquois'} and real.things['civ:iroquois']['origin'] == 'original'
    assert real.to('tech:zpconsulatepiratesblackbeard', 'trains') == {'zpspcqueenanne'}
    assert any('Privateer' in x or 'privateer' in x for x in real.things['tech:zpconsulatepiratesblackbeard']['says'])
    assert real.things['map:zplondon']['facts']['size'][0] == 360
    apart = {n['id']: {t for v in n['variations'] for t in v.get('only_in_independence_mode', [])} for n in real.things.values() if n['kind'] == 'native'}
    assert {n: ts for n, ts in apart.items() if ts} == {'civ:habsburg': {'tech:denathabsburghajduks', 'tech:denathabsburgmagyarhussars'}, 'civ:bourbon': {'tech:denatbourbonfencingschool'}}
    inventors = {m: v['units'] for v in real.things['civ:zpscientists']['variations'] for m in v['maps']}
    assert all('unit:zpsiegerifle' in inventors[m] and 'unit:zpwokousteamer' not in inventors[m] for m in ('map:zpbluemountains', 'map:zpwildwest', 'map:zpiceland'))
    json.loads(wiki_data.dump(real.doc))


@pytest.mark.local('steam')
def test_ships_of_natives_are_trained_at_the_trading_post(real):
    """the button sells `<name>Proxy`; the ship that comes has the same name without the ending"""
    ships = {u for u in real.to('unit:tradingpost', 'trains') if 'abstractwarship' in real.things['unit:' + u].get('types', ())}
    assert ships >= {'zpsubmarine', 'zpnautilus', 'zpwokousteamer', 'zpvenicegalley', 'zpgalleass', 'zphanseaticfluyt', 'zphanseaticwarship', 'zpspcqueenanne', 'zpwokoufuchuan', 'privateer', 'ypwokoujunk'}
    assert not [u for u in ships if u.endswith('proxy')]
    text = (REPO / 'data' / 'protomods.xml').read_text(encoding='utf-8', errors='replace').lower()
    core = lambda name: re.sub(r'^(zp|yp|de)', '', name)
    sold = {core(n) for n in re.findall(r'<unit\b[^>]*\bname="(\w+)proxy"', text)}
    assert not [u for u in ships if core(u) not in sold]
