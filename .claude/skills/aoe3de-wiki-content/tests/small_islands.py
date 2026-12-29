"""Two islands for the tests, on top of the small game of the nation sheet: natives, captains to choose from, ships that a stand-in orders.

- Elk: natives of the "original" game. The mod adds one expansion, and only the map type `heromap` shows its button.
- Wolves: natives of the "original" game from its first years: their record has no `subcivtype`, only their settlement and their rider name them.
- Salt and Hill have a settlement too and are no natives: Salt is a place to trade without a unit of its own, Hill is a nation with a home city.
- Corsairs: natives of the mod. They train soldiers and a Sloop, and a player picks one captain: Red on Isle, Blue on Reef.
- The Frigate is ordered through a stand-in: a trigger of the map waits for it and sends the real ship.
- River has two allies to pick: Old Friends from the original game, and New Friends from the mod, who sell an Envoy through a stand-in, and Corsairs.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parents[1] / 'aoe3de-nation-sheet' / 'tests'))
import small_game  # noqa: E402

write = small_game.write
unit = lambda name, text, *types, more='': '<unit id="0" name="%s"><displaynameid>%s</displaynameid><maxhitpoints>100</maxhitpoints>%s%s</unit>' % (name, text, ''.join('<unittype>%s</unittype>' % t for t in types), more)
tech = lambda name, text='', effects='', more='': '<tech name="%s" type="Normal">%s<status>UNOBTAINABLE</status>%s<effects>%s</effects></tech>' % (name, '<displaynameid>%s</displaynameid>' % text if text else '', more, effects)
status = lambda how, name: '<effect type="TechStatus" status="%s">%s</effect>' % (how, name)
enable = lambda name: '<effect type="Data" amount="1" subtype="Enable" relativity="Absolute"><target type="ProtoUnit">%s</target></effect>' % name
button = lambda what, name, way='Add': '<effect type="Command%s" %s="%s"><target type="ProtoUnit">TradingPost</target></effect>' % (way, what, name)
send = lambda name: '<effect type="Data" amount="1" subtype="FreeHomeCityUnit" unittype="%s" relativity="Absolute"><target type="Player" /></effect>' % name
strings = lambda texts: ''.join('<string _locid="%s">%s</string>' % x for x in texts.items())
SHADOW = '<researchpoints>0</researchpoints><flag>Shadow</flag><prereqs>%s</prereqs>'
AFTER = lambda *names: SHADOW % ''.join('<techstatus status="Active">%s</techstatus>' % n for n in names)
captain = lambda name, text, more: tech(name, text, status('unobtainable', 'PickCaptain') + button('tech', 'PickCaptain', 'Remove') + more, '<cost resourcetype="Gold">250</cost><flag>YPConsulateTech</flag>')

GAME = dict(small_game.GAME)
GAME['data/civs.xml'] = GAME['data/civs.xml'].replace('</civs>', '''<civ><name>Elk</name><subcivtype>1</subcivtype><displaynameid>9999</displaynameid>
    <agetech><age>Age0</age><tech>NativeElk</tech></agetech></civ>
    <civ><name>Wolves</name><displaynameid>9999</displaynameid><agetech><age>Age0</age><tech>NativeWolves</tech></agetech></civ>
    <civ><name>Salt</name><displaynameid>9999</displaynameid><agetech><age>Age0</age><tech>NativeSalt</tech></agetech></civ></civs>''')
GAME['data/protoy.xml'] = GAME['data/protoy.xml'].replace('</proto>', ''.join((
    unit('TradingPost', 100, 'Building', more='<train row="0" page="0" column="0">ElkArcher</train><train row="0" page="0" column="1">WolfRider</train><tech row="1" page="0" column="0">ElkDance</tech>'),
    unit('ElkArcher', 101, 'LogicalTypeLandMilitary', more='<portraiticon>resources\\elk.png</portraiticon>'), unit('SocketElk', 102, 'Socket', more='<subciv>Elk</subciv>'),
    unit('SocketWolf', 113, 'Socket', more='<subciv>Wolves</subciv>'), unit('WolfRider', 114, 'LogicalTypeLandMilitary', more='<subciv>Wolves</subciv>'),
    unit('SocketSalt', 115, 'Socket', more='<subciv>Salt</subciv>'), unit('SocketHill', 116, 'Socket', more='<subciv>Hill</subciv>'), unit('HillGuide', 117, more='<subciv>Hill</subciv>'),
    unit('Deer', 103, 'Huntable'), unit('Trout', 104, 'AbstractFish'), unit('Zebra', 105, 'Huntable'), unit('GoldMine', 106, 'AbstractMine', more='<portraiticon>resources\\gold mine.png</portraiticon>'), unit('SunkenShip', 119, 'AbstractUnderwaterMine'), unit('Goat', 107, 'Herdable'))) + '</proto>')
GAME['data/techtreey.xml'] = GAME['data/techtreey.xml'].replace('</techtree>', tech('NativeElk', '', status('obtainable', 'ElkDance') + enable('ElkArcher'))
    + tech('NativeWolves', '', status('obtainable', 'WolfDance') + enable('WolfRider')) + tech('WolfDance', 118) + tech('NativeSalt', '', status('obtainable', 'WolfDance'))
    + tech('ElkDance', 110, small_game_effect := '<effect type="Data" amount="1.10" subtype="Hitpoints" relativity="BasePercent"><target type="ProtoUnit">ElkArcher</target></effect>', '<rollovertextid>111</rollovertextid>') + tech('OldFriends', 112, '', '<flag>YPConsulateTech</flag>') + '</techtree>')
GAME['data/strings/english/stringtabley.xml'] = GAME['data/strings/english/stringtabley.xml'].replace('</language>', strings({
    100: 'Trading Post', 101: 'Elk Archer', 102: 'Elk Village', 103: 'Deer', 104: 'Trout', 105: 'Zebra', 106: 'Gold Mine', 107: 'Goat', 110: 'Elk Dance', 111: 'A help text of the original game', 112: 'Old Friends',
    113: 'Wolf Village', 114: 'Wolf Rider', 115: 'Salt Pit', 116: 'Hill Camp', 117: 'Hill Guide', 118: 'Wolf Dance', 119: 'Sunken Ship', 9999: 'left over'}) + '</language>')

MOD = dict(small_game.MOD)
MOD['data/civmods.xml'] = MOD['data/civmods.xml'].replace('</civmods>', '''<civ><name>Corsairs</name><subcivtype>1</subcivtype><displaynameid>9999</displaynameid>
    <agetech><age>Age0</age><tech>NativeCorsairs</tech></agetech><multipleblocktrain><multipleblockunit>SloopOrder</multipleblockunit><units><unit>Sloop</unit></units>
    <unitcounts><count>2</count></unitcounts></multipleblocktrain></civ></civmods>''')
action = lambda name, damage, far, every, more='': '<protoaction><name>%s</name><damage>%s</damage><maxrange>%s</maxrange><rof>%s</rof>%s</protoaction>' % (name, damage, far, every, more)
FIGHTS = action('Shot', 20, 12, 3, '<damagebonus type="AbstractCavalry">3</damagebonus><damagebonus type="AbstractOutlaw">0.5</damagebonus>') + action('Blow', 10, 2, 1.5) + action('Roar', 200, 16, 0.05, '<damagearea>4</damagearea>')
MOD['data/protomods.xml'] = '<protomods>' + ''.join((
    '<unit name="TradingPost"><train row="0" page="1" column="0">Corsair</train><train row="0" page="1" column="1">SloopOrder</train><tech row="0" page="2" column="0">PickCaptain</tech><tech row="1" page="2" column="0">Rum</tech></unit>',
    unit('Corsair', 201, 'LogicalTypeLandMilitary', more='<portraiticon>resources\\corsair.png</portraiticon><tactics>corsair.tactics</tactics>' + FIGHTS), unit('SocketCorsair', 200, 'Socket', more='<subciv>Corsairs</subciv>'),
    unit('SloopOrder', 202, 'Ship', more='<cost resourcetype="Wood">300</cost>'), unit('Sloop', 202, 'Ship', 'AbstractWarship', more='<cost resourcetype="Wood">1</cost>'),
    unit('FrigateOrder', 203, 'Ship', more='<cost resourcetype="Gold">700</cost><buildlimit>1</buildlimit>'), unit('Frigate', 203, 'Ship', 'AbstractWarship'), unit('SeaFlag', 9999, more='<tactics>flag.tactics</tactics>'),
    unit('LampWagon', 204, 'AbstractWagon', more='<train row="0" page="0" column="0">Lamp</train>'),
    unit('Lamp', 205, 'Building', more='<train row="0" page="0" column="0">Keeper</train><train row="0" page="0" column="1">Forgotten</train>'),
    unit('Keeper', 206), unit('Forgotten', 9999), unit('RedHero', 207, 'Hero'), unit('RedHero2', 207, 'Hero'), unit('NeverSeen', 9999),
    unit('Envoy', 208, 'LogicalTypeLandMilitary'), unit('EnvoyOrder', 208, more='<cost resourcetype="Food">90</cost><buildlimit>4</buildlimit>'))) + '</protomods>'
MOD['data/tactics/corsair.tactics'] = ('<tactics>' + ''.join(small_game.ACTION % (name, logic, logic, 'All', '') for name, logic in (('Shot', 'ranged'), ('Blow', 'hand'), ('Roar', 'ranged')))
    + '<tactic>Volley<action priority="100">Shot</action><action priority="90">Blow</action></tactic></tactics>')
MOD['data/abilities/abilitymods.xml'] = '<abilities><Corsair><ability>CorsairRoar<rof>60</rof></ability></Corsair></abilities>'
MOD['data/abilities/powermods.xml'] = r'<powers><power name="CorsairRoar"><displaynameid>223</displaynameid><icon>resources\roar.png</icon><unitaction>Roar</unitaction></power></powers>'
MOD['data/tactics/flag.tactics'] = '<tactics><action><name stringid="0">SpawnFrigate</name><type>Maintain</type><rate type="Frigate">1</rate></action></tactics>'
MOD['data/techtreemods.xml'] = MOD['data/techtreemods.xml'].replace('<effects>', '<effects>' + status('obtainable', 'OldFriends') + status('obtainable', 'NewFriends') + '<effect type="Data" amount="50" subtype="Hitpoints" relativity="Absolute"><target type="ProtoUnit">Corsair</target></effect>', 1).replace('</techtreemods>', ''.join((
    tech('CorsairsGrow', '', small_game_effect.replace('ElkArcher', 'Corsair').replace('1.10', '1.50') + small_game_effect.replace('ElkArcher', 'Corsair').replace('Hitpoints"', 'Damage" allactions="1"'), AFTER('ThirdAge')).replace('UNOBTAINABLE', 'OBTAINABLE'),
    tech('NewFriends', 221, enable('Corsair') + button('proto', 'Corsair').replace('TradingPost', 'Camp') + enable('Envoy') + enable('EnvoyOrder') + button('proto', 'EnvoyOrder').replace('TradingPost', 'Camp') + status('obtainable', 'Parade'), '<cost resourcetype="Food">50</cost><flag>YPConsulateTech</flag>'),
    tech('Parade', 222, small_game_effect.replace('ElkArcher', 'Envoy')),
    tech('NativeCorsairs', '', status('obtainable', 'PickCaptain') + status('obtainable', 'Rum') + status('obtainable', 'SendRed') + enable('Corsair') + enable('SloopOrder')),
    tech('Rum', 210, small_game_effect.replace('ElkArcher', 'Corsair'), '<rollovertextid>211</rollovertextid><cost resourcetype="Food">75</cost>'),
    tech('PickCaptain', 212, '', '<rollovertextid>211</rollovertextid>'),
    captain('CaptainRed', 213, enable('FrigateOrder') + button('proto', 'FrigateOrder') + status('obtainable', 'BuildLamp') + button('tech', 'BuildLamp')),
    captain('CaptainBlue', 214, enable('Keeper') + button('proto', 'Keeper')),
    captain('Stranger', 219, '').replace('PickCaptain', 'SomethingElse'),
    tech('SendRed', '', send('RedHero'), AFTER('CaptainRed', 'Fortressize')),
    tech('BuildLamp', 215, send('LampWagon') + enable('Lamp') + enable('Keeper')),
    tech('OfferRed', '', status('obtainable', 'CaptainRed')), tech('OfferBlue', '', status('obtainable', 'CaptainBlue')),
    tech('OrderFrigate', '', '<effect type="Data" amount="1" action="SpawnFrigate" subtype="ActionAdd" unittype="SeaFlag" relativity="Absolute"><target type="Player" /></effect>'),
    tech('HeroMap', '', status('obtainable', 'ElkFeast') + button('tech', 'ElkFeast') + '<effect type="SetName" tech="ElkFeast" newname="217" newrollover="218"></effect>'),
    tech('ElkFeast', 216, small_game_effect.replace('1.10', '1.50') + button('tech', 'ElkSong'), '<cost resourcetype="Food">250</cost><flag>NativeDance</flag><flag>YPNativeImprovement</flag>'),
    tech('ElkSong', 220, small_game_effect.replace('Hitpoints', 'Armor')),
    tech('NativeElk', '', status('obtainable', 'ElkDance') + status('obtainable', 'ElkFeast') + enable('ElkArcher')).replace('<status>', '<status>'), tech('ReefGift', '', small_game_effect.replace('ElkArcher', 'Corsair').replace('1.10', '1.30')))) + '</techtreemods>')
MOD['data/mapspecifictechmods.xml'] = '<mods><map name="heromap"><forcetech>HeroMap</forcetech></map></mods>'
MOD['data/trigger/triggerdata.xml'] = '''<triggerdata><effects><effect name="Mod Reef Setup"><command>trTechSetStatus(%PlayerID%, cTechOfferBlue, cTechStatusActive);</command></effect></effects></triggerdata>'''
MOD['data/strings/english/stringmods.xml'] = '<stringtable><language name="English">' + strings({
    200: 'Corsair Cove', 201: 'Corsair', 202: 'Sloop', 203: 'Frigate', 204: 'Lamp Wagon', 205: 'Lighthouse', 206: 'Keeper', 207: 'Red the Bold', 210: 'Rum', 211: 'Corsairs fight lnoger.', 212: 'Pick a Captain',
    213: 'Captain Red', 214: 'Captain Blue', 215: 'Build a Lighthouse', 216: 'Elk Feast', 217: 'Great Elk Feast', 218: 'Only on hero maps.', 219: 'Stranger', 220: 'Elk Song', 208: 'Envoy', 221: 'New Friends', 222: 'Parade', 223: 'Mighty Roar',
    300: 'Isle', 301: r'Isle of 1700:\nTwo coves.\n\n&lt;color=1.0, 1.0, 0.0&gt;DEFENDERS:&lt;/color&gt; Hold the cove.\n\nMaximum recommended players: 4\n\nThis map does not support the treaty mode.', 302: 'Reef', 303: 'A reef.', 304: 'Keep the cove for eight minutes.'}) + '</language></stringtable>'

MOD['randmaps/isle.xs'] = r'''
int size(int a = 0) { return(a); }
void main(void)
{
    int playerTiles = 1000; // int playerTiles = 9;
    if (cNumberNonGaiaPlayers > 4) { playerTiles = 500; }
    else if (cNumberNonGaiaPlayers == 1) playerTiles = 7;
    int side = 2.0*sqrt(cNumberNonGaiaPlayers*playerTiles);
    string note = "http://not/a/comment";
    rmSetMapSize(side, side + 10);
    rmSetMapType("land");
    string first = "Corsairs";
    rmSetSubCiv(0, first);
    rmSetSubCiv(1, "Elk");
    /* rmSetSubCiv(2, "Ghosts"); */
    int route = rmCreateTradeRoute();
    rmBuildTradeRoute(route, "dirt");
    int deerID = rmCreateObjectDef("deer"); rmAddObjectDefItem(deerID, "Deer", 5, 4.0); rmPlaceObjectDefAtLoc(deerID, 0, 0.5, 0.5);
    int fishID = rmCreateObjectDef("left over"); rmAddObjectDefItem(fishID, "Trout", 5, 4.0);
    int villageID = rmCreateGrouping("village", "natives\village zoo " + rmRandInt(1, 2));
    rmPlaceGroupingAtLoc(villageID, 0, 0.5, 0.5);
    for (k = 1; <= cNumberNonGaiaPlayers) {
        rmCreateTrigger("Captains" + k);
        rmAddTriggerCondition("ZP Tech Researching (XS)");
        rmSetTriggerConditionParam("TechID", "cTechPickCaptain");
        rmSetTriggerConditionParamInt("PlayerID", k);
        rmAddTriggerEffect("ZP Set Tech Status (XS)");
        rmSetTriggerEffectParam("TechID", "cTechOfferRed");
        rmSetTriggerEffectParamInt("Status", 2);
        rmCreateTrigger("Computer" + k);
        rmAddTriggerEffect("Set Tech Status");
        rmSetTriggerEffectParamInt("TechID", rmGetTechID("CaptainBlue"), false);
        rmSetTriggerEffectParamInt("Status", 2);
        rmCreateTrigger("Order" + k);
        rmSwitchToTrigger(rmTriggerID("Order" + k));
        rmAddTriggerCondition("Units in Area");
        rmSetTriggerConditionParam("UnitType", "FrigateOrder");
        rmAddTriggerEffect("ZP Set Tech Status (XS)");
        rmSetTriggerEffectParam("TechID", "cTechOrderFrigate");
        rmSetTriggerEffectParamInt("Status", 2);
    }
}
'''
MOD['randmaps/isle.xml'] = r'''<mapinfo details="301" displayNameID="300" loadDetails="304" imagepath="ui\random_map\isle\isle_mini"><filter>Sea</filter>
    <enforcedSettings><setting type="TwoTeams" state="enforced"/><setting type="FFA" state="forbidden"/></enforcedSettings>
    <loadss>ui\random_map\isle\isle_01</loadss><loadss>ui\random_map\isle\isle_02</loadss><loadss>ui\random_map\isle\isle_03</loadss></mapinfo>'''
MOD['randmaps/reef.xs'] = r'''void main(void)
{
    rmSetMapSize(rmRandInt(300, 400), 300);
    rmSetMapType("heromap");
    rmSetSubCiv(0, "Elk"); rmSetSubCiv(1, "Corsairs"); rmSetSubCiv(2, "Wolves"); rmSetSubCiv(3, "Salt"); rmSetSubCiv(4, "Hill");
    rmCreateTrigger("Setup"); rmAddTriggerEffect("Mod Reef Setup");
    rmCreateTrigger("Gift");
    rmAddTriggerCondition("ZP Tech Status Equals (XS)"); rmSetTriggerConditionParam("TechID", "cTechRum"); rmSetTriggerConditionParamInt("Status", 2);
    rmAddTriggerEffect("ZP Set Tech Status (XS)"); rmSetTriggerEffectParam("TechID", "cTechReefGift"); rmSetTriggerEffectParamInt("Status", 2);
}
'''
MOD['randmaps/reef.xml'] = '<mapinfo details="303" displayNameID="302" loadDetails=""></mapinfo>'
MOD['randmaps/groupings/natives/village zoo 1.xml'] = '<grouping><unit>Goat</unit><unit>Zebra</unit></grouping>'
MOD['randmaps/groupings/natives/village zoo 2.xml'] = '<grouping><unit>GoldMine</unit><unit>SunkenShip</unit></grouping>'
MOD['data/wpfg/resources/corsair.png'] = 'only its name matters'
MOD.update({'data/wpfg/resources/images/icons/random_map/isle/isle_0%d.png' % n: 'a view of the cove' if n < 3 else 'another view' for n in (1, 2, 3)})
MOD['data/politicianmods.xml'] = r'<politiciandata><CaptainRed portraitfilenamewpf="resources\red_big.png"/></politiciandata>'
