"""The script against two invented islands (small_islands.py), and against known facts of the real mod where the game is installed."""
import collections
import json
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


def test_a_politician_shows_the_big_portrait(islands):
    assert islands.things['tech:captainred']['picture']['file'] == 'data/wpfg/resources/red_big.png' and 'picture' not in islands.things['tech:captainblue']


# ---- maps ---------------------------------------------------------------------------------------------------------------
def test_the_facts_of_a_map(islands):
    isle = islands.things['map:isle']
    assert isle['facts'] == {'size': [89, 99], 'size_with_8': [126, 136], 'routes': ['dirt'], 'players_at_most': 4, 'rules': ['TwoTeams'], 'treaty': False, 'hunt': ['Deer'], 'herd': ['Goat'], 'mine': ['Gold Mine']}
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
def test_known_facts_of_the_real_mod(real):
    assert real.to('map:zplondon', 'has') == {'zpparliament', 'stuart', 'jewish', 'natpirates'}
    assert real.to('map:zpindependencewar', 'has') >= {'iroquois'} and real.things['civ:iroquois']['origin'] == 'original'
    assert real.to('tech:zpconsulatepiratesblackbeard', 'trains') == {'zpspcqueenanne'}
    assert any('Privateer' in x or 'privateer' in x for x in real.things['tech:zpconsulatepiratesblackbeard']['says'])
    assert real.things['map:zplondon']['facts']['size'][0] == 360
    json.loads(wiki_data.dump(real.doc))
