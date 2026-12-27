"""AoP stays free of the Koreans civ.

The Koreans add-on is a separate mod and repository, ../age-of-pirates-koreans, and the single source of truth for
every Korean civ record, tool and test (owner 2026-10-08: "One source of truth", "NEVER TWO"). AoP keeps no copy,
no source folder and no export of it. TEMPORARY rule (owner 2026-10-09, AGENTS.md 15): ALL Korean content lives
there, the Korean building models, the shared Korean atlas, the 3D test benches, their sounds and test maps
included, until the owner orders the merge. Exceptions: zpKoreanBombard and the Korean soldier voices it uses, and the
Hongyipao cannon's art, which both mods show from here.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CIV_NAMES = ('zpKoreans', 'zpAge0Korean', 'zpKoreanVisuals', 'zpKoreanBuildings', 'zpKoreanHouseArrows',
             'zpHouseKorean', 'zpKoreanVillager', '_locid="60000')


def test_no_korean_civ_record_in_aop_data():
    for rel in ('data/civmods.xml', 'data/protomods.xml', 'data/techtreemods.xml',
                'data/strings/english/stringmods.xml', 'sound/soundsetsde.mods.xml'):
        text = (REPO / rel).read_text(encoding='utf-8')
        for word in CIV_NAMES:
            assert word not in text, (rel, word)


def test_no_second_copy_of_the_korean_add_on():
    for rel in ('koreans', 'data/homecityzpkoreans.xml', 'scripts/tools/export_koreans.py',
                'scripts/tools/korean_visuals.py',
                # the add-on's merged animfiles would replace every civ's buildings for AoP players
                'art/buildings/town_center/town_center.xml', 'art/buildings/asian_civs/bansho/bansho.xml',
                'art/buildings/asian_civs/stable/stable.xml'):
        assert not (REPO / rel).exists(), rel


KOREAN_ART = ('art/buildings/korean_tc', 'art/buildings/korean_shared', 'art/buildings/korean_tc_experiment',
              'art/zbench_korean_military')
KOREAN_BENCHES = ('zpKoreanTownCenterTest', 'zpChineseTownCenterControl', 'zzKoreanBarracksPhysics',
                  'zzJapaneseBarracksPhysics', 'zzKoreanStablePhysics', 'zzJapaneseStablePhysics', 'zzTESTKoreanBuilderWagon')


def test_no_korean_building_content_in_aop():
    """temporary rule (2026-10-09): the Korean models, atlas and benches live in ../age-of-pirates-koreans"""
    for rel in KOREAN_ART:
        assert not (REPO / rel).exists(), rel
    proto = (REPO / 'data/protomods.xml').read_text(encoding='utf-8')
    for name in KOREAN_BENCHES:
        assert f'name="{name}"' not in proto, name
    for rel in ('sound/zpkoreantowncentertest_snds.xml', 'sound/zpchinesetowncentercontrol_snds.xml',
                'sound/zztestkoreanbuilderwagon_snds.xml', 'data/tactics/test_korean_builder.tactics'):
        assert not (REPO / rel).exists(), rel


def test_the_castle_exception_stays_in_aop():
    """owner 2026-10-10: AoP's own castle override carries the Korean castle branch ("OR AoP can directly have Korean
    civ in that file. If civ doesn't exist nothing happens", "So only castle.xml edit"): inert without the add-on, its
    models live in the add-on, which ships no castle.xml of its own (its build guards that AoP's branch stays current)"""
    text = (REPO / 'art/buildings/asian_civs/castle/castle.xml').read_text(encoding='utf-8')
    assert text.count('<zpkoreanvisuals>') == 1 and '<submodel>korean_castle_built' in text
    assert 'buildings' + chr(92) + 'korean_castle' + chr(92) + 'korean_castle' in text
    assert not (REPO / 'art/buildings/korean_castle').exists()


def test_the_bombard_exception_stays_in_aop():
    """owner 2026-10-09: zpKoreanBombard is AoP gameplay, with the Korean soldier voices it uses"""
    assert 'name="zpKoreanBombard"' in (REPO / 'data/protomods.xml').read_text(encoding='utf-8')
    assert (REPO / 'sound/korean').is_dir()


HONGYIPAO = 'units/korean_hongyipao/korean_hongyipao'


def test_the_hongyipao_art_lives_here_for_both_mods():
    """One set of files for both mods: the native cannon shows it, and the add-on's own cannon names the same paths."""
    path = lambda text: text.strip().replace(chr(92), '/')
    unit = next(u for u in ET.parse(REPO / 'data/protomods.xml').getroot().findall('unit') if u.get('name') == 'zpKoreanBombard')
    assert path(unit.findtext('animfile')) == HONGYIPAO + '.xml'
    for tag, kind in (('icon', 'icon'), ('portraiticon', 'portrait')):
        assert path(unit.findtext(tag)) == 'resources/art/%s_%s.png' % (HONGYIPAO, kind)
        assert (REPO / 'data/wpfg' / path(unit.findtext(tag))).is_file()
    art = REPO / 'art'
    models = {path(f.text) for f in ET.parse(art / (HONGYIPAO + '.xml')).getroot().iter('file') if 'revolution' in f.text or 'korean' in f.text}
    assert models == {HONGYIPAO, 'units/revolution/cetbang/invisible_cetbang'}
    assert all((art / (m + '.gr2')).is_file() for m in models)
    own = [path(t.get('override')) for t in ET.parse(art / (HONGYIPAO + '.material')).getroot().iter('texture') if 'hongyipao' in t.get('override')]
    assert len(own) == 7 and all((art / (t + '.ddt')).is_file() for t in own)


def test_the_hongyipao_moves_and_shoots_as_the_cannon_before_it():
    """Clips, tags, click zone and ground decals are the earlier animation file's, line for line. The model differs, and the straw hat
    and match stick, which nothing attached, are gone. The earlier files stay: putting them back is one line in the unit."""
    def lines(rel, model):
        text = (REPO / 'art' / rel).read_text(encoding='utf-8')
        text = re.sub(r'<attachment>(hat|stick)\b.*?</attachment>', '', text, flags=re.S)
        assert text.count('<file>%s</file>' % model.replace('/', chr(92))) == 1
        text = text.replace(model.replace('/', chr(92)), 'MODEL')
        assert 'a="hat"' not in text and 'a="stick"' not in text
        return re.sub(r'\s+', '', text)
    old = 'units/revolution/cetbang/korean_bombard'
    assert lines(HONGYIPAO + '.xml', HONGYIPAO) == lines(old + '.xml', old)
    assert all((REPO / 'art' / (old + e)).is_file() for e in ('.gr2', '.material'))
