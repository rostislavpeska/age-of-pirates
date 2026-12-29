"""A game of a few records, written for the tests: nation Hill in the "original", nation River in a mod on top of it.

River is built on Hill the way a real add-on is: its start technology activates Hill's start and then changes things.
Hill's villagers may not hunt, so River inherits that ban until its own start lifts it.
"""
from pathlib import Path

GAME = {
    'data/civs.xml': '''<civs><civ><name>Hill</name><displaynameid>1</displaynameid><homecityfilename>homecityhill.xml</homecityfilename>
        <settlerprotoname>Peasant</settlerprotoname>
        <agetech><age>Age0</age><tech>Age0Hill</tech></agetech><agetech><age>Age1</age><tech>SecondAge</tech></agetech>
        <agetech><age>Age2</age><tech>ThirdAge</tech></agetech></civ></civs>''',
    'data/homecityhill.xml': '''<homecity><cards><card><name>CardBarns</name><maxcount>1</maxcount><age>1</age></card>
        <card><name>CardGuards</name><maxcount>2</maxcount><age>1</age></card></cards></homecity>''',
    'data/protoy.xml': '''<proto version="4">
        <unit id="1" name="Peasant"><displaynameid>10</displaynameid><maxhitpoints>100</maxhitpoints><trainpoints>20</trainpoints>
            <cost resourcetype="Food">50</cost><allowedage>0</allowedage><buildlimit>80</buildlimit><populationcount>1</populationcount>
            <unittype>AbstractVillager</unittype><tactics>peasant.tactics</tactics>
            <train row="0" page="0" column="0">Barn</train><train row="0" page="0" column="1">Camp</train>
            <protoaction><name>Gather</name><rate type="Huntable">0.8</rate><rate type="Tree">0.5</rate></protoaction></unit>
        <unit id="2" name="TownCenter"><displaynameid>11</displaynameid><maxhitpoints>5000</maxhitpoints><buildpoints>60</buildpoints>
            <cost resourcetype="Wood">600</cost><allowedage>0</allowedage><buildlimit>1</buildlimit><unittype>Building</unittype>
            <train row="0" page="0" column="0">Peasant</train></unit>
        <unit id="3" name="Barn"><displaynameid>12</displaynameid><maxhitpoints>1000</maxhitpoints><buildpoints>10</buildpoints>
            <cost resourcetype="Wood">100</cost><allowedage>0</allowedage><buildlimit>20</buildlimit><maxcontained>3</maxcontained>
            <contain>AbstractVillager</contain><unittype>Building</unittype><unittype>AbstractHouse</unittype>
            <tactics>barn.tactics</tactics><populationcapaddition>10</populationcapaddition>
            <protoaction><name>RangedAttack</name><damage>5</damage><maxrange>12</maxrange><rof>3</rof></protoaction></unit>
        <unit id="4" name="Camp"><displaynameid>13</displaynameid><maxhitpoints>2000</maxhitpoints><buildpoints>30</buildpoints>
            <cost resourcetype="Wood">200</cost><allowedage>1</allowedage><unittype>Building</unittype>
            <train row="0" page="0" column="0">Guard</train><tech row="1" page="0" column="0">BetterGuards</tech></unit>
        <unit id="5" name="Guard"><displaynameid>14</displaynameid><maxhitpoints>200</maxhitpoints><trainpoints>30</trainpoints>
            <cost resourcetype="Food">80</cost><allowedage>1</allowedage><unittype>LogicalTypeLandMilitary</unittype>
            <protoaction><name>HandAttack</name><damage>10</damage><maxrange>1</maxrange><rof>1.5</rof></protoaction></unit>
        </proto>''',
    'data/tactics/peasant.tactics': '''<tactics>
        <action><name stringid="0">Hunting</name><type>Hunting</type><rate type="Huntable">1</rate></action>
        <action><name stringid="0">Gather</name><type>Gather</type></action>
        <tactic>Normal<action priority="100">Hunting</action><action priority="90">Gather</action></tactic></tactics>''',
    'data/tactics/barn.tactics': '''<tactics><action><name stringid="0">RangedAttack</name><type>Attack</type><active>0</active><attackaction>1</attackaction>
        <rangedlogic>1</rangedlogic><activeifcontainsunits>1</activeifcontainsunits><scalebycontainedunits>1</scalebycontainedunits>
        <damagefactorcap>3</damagefactorcap><rate type="All">1</rate></action>
        <tactic>Volley<action priority="100">RangedAttack</action></tactic></tactics>''',
    'data/techtreey.xml': '''<techtree version="2">
        <tech name="Age0Hill" type="Normal"><status>UNOBTAINABLE</status><effects>
            <effect type="Data" amount="0" subtype="WorkRate" action="Gather" unittype="Huntable" relativity="Override"><target type="ProtoUnit">AbstractVillager</target></effect>
            <effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">Peasant</target></effect>
            <effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">TownCenter</target></effect>
            <effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">Barn</target></effect></effects></tech>
        <tech name="SecondAge" type="Normal"><status>UNOBTAINABLE</status><effects>
            <effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">Camp</target></effect>
            <effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">Guard</target></effect>
            <effect type="TechStatus" status="obtainable">BetterGuards</effect></effects></tech>
        <tech name="ThirdAge" type="Normal"><status>UNOBTAINABLE</status><effects>
            <effect type="Data" amount="1.25" subtype="Hitpoints" relativity="BasePercent"><target type="ProtoUnit">Guard</target></effect></effects></tech>
        <tech name="BetterGuards" type="Normal"><displaynameid>20</displaynameid><status>UNOBTAINABLE</status><researchpoints>30</researchpoints>
            <cost resourcetype="Wood">150</cost><effects>
            <effect type="Data" amount="1.20" subtype="Hitpoints" relativity="BasePercent"><target type="ProtoUnit">Guard</target></effect></effects></tech>
        <tech name="BarnArrows" type="Normal"><status>UNOBTAINABLE</status><researchpoints>0</researchpoints><flag>Shadow</flag>
            <prereqs><techstatus status="Active">SecondAge</techstatus></prereqs><effects>
            <effect type="Data" action="RangedAttack" amount="1" subtype="ActionEnable" relativity="Absolute"><target type="ProtoUnit">Barn</target></effect></effects></tech>
        <tech name="EitherWay" type="Normal"><status>OBTAINABLE</status><researchpoints>0</researchpoints><flag>Shadow</flag><flag>OrPrereqs</flag>
            <prereqs><techstatus status="Active">NobodyHasThis</techstatus></prereqs><effects>
            <effect type="Data" amount="2" subtype="BuildLimit" relativity="Absolute"><target type="ProtoUnit">TownCenter</target></effect></effects></tech>
        <tech name="CardBarns" type="Normal"><displaynameid>21</displaynameid><status>UNOBTAINABLE</status><flag>HomeCity</flag><effects>
            <effect type="Data" amount="5" subtype="BuildLimit" relativity="Absolute"><target type="ProtoUnit">Barn</target></effect></effects></tech>
        <tech name="CardGuards" type="Normal"><displaynameid>22</displaynameid><status>UNOBTAINABLE</status><flag>HomeCity</flag><effects>
            <effect type="Data" amount="4" subtype="FreeHomeCityUnit" unittype="Guard" relativity="Absolute"><target type="Player" /></effect></effects></tech>
        </techtree>''',
    'data/protounitcommands.xml': '<protounitcommands></protounitcommands>',
    'data/politiciandata.xml': '<politiciandata></politiciandata>',
    'data/strings/english/stringtabley.xml': '''<stringtable><language name="English">
        <string _locid="1">Hill People</string><string _locid="2">River People</string><string _locid="10">Peasant</string>
        <string _locid="11">Town Center</string><string _locid="12">Barn</string><string _locid="13">Camp</string><string _locid="14">Guard</string>
        <string _locid="20">Better Guards</string><string _locid="21">More Barns</string><string _locid="22">4 Guards</string></language></stringtable>''',
}

MOD = {
    'data/civmods.xml': '''<civmods><civ><name>River</name><displaynameid>2</displaynameid><homecityfilename>homecityhill.xml</homecityfilename>
        <settlerprotoname>Peasant</settlerprotoname>
        <agetech><age>Age0</age><tech>Age0River</tech></agetech><agetech><age>Age1</age><tech>SecondAge</tech></agetech>
        <agetech><age>Age2</age><tech>ThirdAge</tech></agetech></civ></civmods>''',
    'data/techtreemods.xml': '''<techtreemods><tech name="Age0River" type="Normal"><status>UNOBTAINABLE</status><effects>
            <effect type="TechStatus" status="active">Age0Hill</effect>
            <effect type="Data" amount="-10" subtype="BuildLimit" relativity="Absolute"><target type="ProtoUnit">Barn</target></effect>
            <effect type="TechStatus" status="obtainable">BarnArrows</effect></effects></tech></techtreemods>''',
}


# ---- soldiers, for the comparison of nations: both train Horsemen and Sweepers, Hill Gunners, River Repeaters --------
GUNNER = '''<unit id="%d" name="%s"><displaynameid>%d</displaynameid><maxhitpoints>100</maxhitpoints><trainpoints>30</trainpoints><populationcount>1</populationcount>
            <cost resourcetype="Food">60</cost><cost resourcetype="Gold">40</cost><allowedage>1</allowedage><maxvelocity>4</maxvelocity><armor type="Hand" value="0.2" />
            <unittype>Military</unittype><unittype>AbstractInfantry</unittype><unittype>AbstractMusketeer</unittype><tactics>%s.tactics</tactics>
            <protoaction><name>DefendShot</name><damage>20</damage><damagetype>Ranged</damagetype><minrange>2</minrange><maxrange>12</maxrange><rof>3</rof></protoaction>
            <protoaction><name>GuardianBlow</name><damage>50</damage><damagetype>Hand</damagetype><maxrange>2</maxrange><rof>1.5</rof></protoaction>
            <protoaction><name>Salvo</name><damage>90</damage><damagetype>Ranged</damagetype><maxrange>30</maxrange><rof>0.05</rof></protoaction>
            <protoaction><name>Shot</name><damage>20</damage><damagetype>Ranged</damagetype><minrange>2</minrange><maxrange>12</maxrange><rof>3</rof></protoaction>
            <protoaction><name>Blow</name><damage>10</damage><damagetype>Hand</damagetype><maxrange>2</maxrange><rof>1.5</rof>
                <damagebonus type="AbstractCavalry">3</damagebonus></protoaction></unit>'''
HORSEMAN = '''<unit id="21" name="Horseman"><displaynameid>31</displaynameid><maxhitpoints>300</maxhitpoints><trainpoints>40</trainpoints><populationcount>2</populationcount>
            <cost resourcetype="Food">200</cost><allowedage>1</allowedage><maxvelocity>8</maxvelocity><armor type="Ranged" value="0.5" />
            <unittype>Military</unittype><unittype>AbstractCavalry</unittype><unittype>AbstractHandCavalry</unittype><unittype>AbstractHeavyCavalry</unittype>
            <tactics>horseman.tactics</tactics>
            <protoaction><name>Blow</name><damage>25</damage><damagetype>Hand</damagetype><maxrange>2</maxrange><rof>1</rof></protoaction></unit>
        <unit id="22" name="Champion"><displaynameid>32</displaynameid><maxhitpoints>900</maxhitpoints><cost resourcetype="Food">10</cost><allowedage>1</allowedage>
            <unittype>Military</unittype><unittype>Hero</unittype><unittype>AbstractMusketeer</unittype><tactics>horseman.tactics</tactics>
            <protoaction><name>Blow</name><damage>99</damage><damagetype>Hand</damagetype><maxrange>2</maxrange><rof>1</rof></protoaction></unit>'''
SWEEPER = '''<unit id="23" name="Sweeper"><displaynameid>35</displaynameid><maxhitpoints>100</maxhitpoints><rechargetime>30</rechargetime><maxvelocity>5</maxvelocity><cost resourcetype="Food">50</cost>
            <allowedage>1</allowedage><unittype>Military</unittype><unittype>AbstractInfantry</unittype><unittype>AbstractPikeman</unittype><tactics>sweeper.tactics</tactics>
            <protoaction><name>Blow</name><damage>9</damage><damagetype>Hand</damagetype><maxrange>2</maxrange><rof>1.5</rof></protoaction>
            <protoaction><name>Sweep</name><damage>18</damage><damagetype>Hand</damagetype><maxrange>2</maxrange><rof>1.5</rof><damagearea>2</damagearea>
                <damagecap>54</damagecap></protoaction></unit>'''
ACTION = '<action><name>%s</name><type>Attack</type><attackaction>1</attackaction><%slogic>1</%slogic><rate type="%s">1</rate>%s</action>'


def gunner_tactics(shots=1):
    """the first stance has a blow against treasure guardians and the salvo of a power beside the normal attacks"""
    return ('<tactics>' + ACTION % ('DefendShot', 'ranged', 'ranged', 'All', '') + ACTION % ('GuardianBlow', 'hand', 'hand', 'Guardian', '')
            + ACTION % ('Salvo', 'ranged', 'ranged', 'All', '') + ACTION % ('Shot', 'ranged', 'ranged', 'All', '<displayednumberprojectiles>%d</displayednumberprojectiles>' % shots)
            + ACTION % ('Blow', 'hand', 'hand', 'All', '')
            + '<tactic>Volley<action priority="100">GuardianBlow</action><action priority="99">Salvo</action><action priority="95">Shot</action><action priority="90">Blow</action></tactic>'
            '<tactic>Defend<action priority="100">DefendShot</action></tactic></tactics>')


def enable(*units):
    return ''.join('<effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">%s</target></effect>' % u for u in units)


def armed():
    """(MOD, GAME) with the soldiers. The upgrade of the Gunner, from the third age, is one of the kind that gives a unit its next level."""
    game, mod = dict(GAME), dict(MOD)

    def put(files, name, old, new):
        assert files[name].count(old) == 1, (name, old)
        files[name] = files[name].replace(old, new)
    units = 'data/protoy.xml'
    put(game, units, '</proto>', GUNNER % (20, 'Gunner', 30, 'gunner') + HORSEMAN + SWEEPER + '</proto>')
    put(game, units, '<train row="0" page="0" column="0">Guard</train>', ''.join(
        '<train row="0" page="0" column="%d">%s</train>' % x for x in enumerate(('Guard', 'Gunner', 'Horseman', 'Champion', 'Sweeper'))) + '<tech row="1" page="0" column="1">VeteranGunners</tech>')
    game['data/tactics/gunner.tactics'] = gunner_tactics()
    game['data/tactics/horseman.tactics'] = '<tactics>' + ACTION % ('Blow', 'hand', 'hand', 'All', '') + '<tactic>Normal<action priority="100">Blow</action></tactic></tactics>'
    game['data/tactics/sweeper.tactics'] = ('<tactics>' + ACTION % ('Blow', 'hand', 'hand', 'All', '')
        + (ACTION % ('Sweep', 'hand', 'hand', 'All', '<chargeaction>1</chargeaction><basedamagecap>1</basedamagecap>')).replace('<name>', '<name stringid="36">')
        + '<tactic>Normal<action priority="80">Sweep</action><action priority="75">Blow</action></tactic></tactics>')
    techs = 'data/techtreey.xml'
    put(game, techs, '<effect type="TechStatus" status="obtainable">BetterGuards</effect>', '<effect type="TechStatus" status="obtainable">BetterGuards</effect>' + enable('Gunner', 'Horseman', 'Champion', 'Sweeper'))
    put(game, techs, '<tech name="ThirdAge" type="Normal"><status>UNOBTAINABLE</status><effects>',
        '<tech name="ThirdAge" type="Normal"><status>UNOBTAINABLE</status><effects><effect type="TechStatus" status="obtainable">VeteranGunners</effect>'
        '<effect type="Data" amount="1.50" subtype="Damage" allactions="1" relativity="BasePercent"><target type="ProtoUnit">Sweeper</target></effect>')
    put(game, techs, '</techtree>', '''<tech name="VeteranGunners" type="Normal"><displaynameid>33</displaynameid><status>UNOBTAINABLE</status><researchpoints>30</researchpoints>
            <cost resourcetype="Wood">200</cost><flag>UpgradeTech</flag><effects><effect type="SetName" proto="Gunner" newname="33" />
            <effect type="Data" amount="1.50" subtype="Hitpoints" relativity="BasePercent"><target type="ProtoUnit">Gunner</target></effect></effects></tech></techtree>''')
    put(game, 'data/strings/english/stringtabley.xml', '</language>', '<string _locid="30">Gunner</string><string _locid="31">Horseman</string><string _locid="32">Champion</string>'
        '<string _locid="33">Veteran Gunner</string><string _locid="34">Repeater</string><string _locid="35">Sweeper</string><string _locid="36">Wide Sweep (Charged)</string></language>')
    mod['data/protomods.xml'] = '<protomods>' + GUNNER % (40, 'Repeater', 34, 'repeater') + '</protomods>'
    mod['data/tactics/repeater.tactics'] = gunner_tactics(shots=3)
    put(mod, 'data/techtreemods.xml', '<effect type="TechStatus" status="obtainable">BarnArrows</effect>', '<effect type="TechStatus" status="obtainable">BarnArrows</effect>' + enable('Repeater')
        + '<effect type="CommandAdd" proto="Repeater" page="0" column="5" row="0"><target type="ProtoUnit">Camp</target></effect>'
        '<effect type="CommandRemove" proto="Gunner"><target type="ProtoUnit">Camp</target></effect>')
    return mod, game


def write(folder, files):
    for name, text in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('<?xml version="1.0" encoding="utf-8"?>\n' + text, encoding='utf-8')
    return str(folder)
