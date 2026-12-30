# Protected prefixes

Keep these positions even when the setting is absent. Seen means a reported failure
lower down, pattern means a shared setting only, unknown means no such setting.
A move alone does not establish a cause. No general engine limit is known.

The cathedral note in techtreemods and docs/neutral_shared_building.md records
index 1262 failing and index 0 working. d988165d reports all four Dry Docks.
Other moves can be compared with the parents of 1febbb3c, 2e9a27d3, 1e7248ba,
f9292e3c and b21c3d25. Existing extended natives stay pinned by convention.
The order test reads the tables below.

## protomods.xml

| Record | Setting | Evidence |
|---|---|---|
| zpNautilusTransport | containedspeedbonus | pattern |
| zpSubmarineTransport | containedspeedbonus | pattern |
| zpSulphurMine | gatherratemultiplier | pattern |
| zpNatColonialGuard | veterancybonus | pattern |
| zpNatConquistadorMusketeer | veterancybonus | pattern |
| zpNatMercConquistadorMusketeer | veterancybonus | pattern |
| zpNatEclaireur | veterancybonus | pattern |
| zpNatLord | veterancybonus | pattern |
| zpNatInuitHarpooner | veterancybonus | pattern |
| zpNatMercInuitHarpooner | veterancybonus | pattern |
| zpNatHanseaticLegion | veterancybonus | pattern |
| zpNatMercHanseaticLegion | veterancybonus | pattern |

## techtreemods.xml

| Record | Setting | Evidence |
|---|---|---|
| zpUnlockNavalKotH | SetUnitType | pattern |
| zpNeutralCathedralSelectableP2 | ProtoUnitFlag | pattern |
| zpNeutralCathedralSelectableP1 | ProtoUnitFlag | seen |
| zpNeutralCathedralUnselectableP1 | ProtoUnitFlag | pattern |
| zpVeteranKoreanBombardShadow | none | unknown |
| zpNatDryDock | TacticEnable | seen |
| zpTortugaDryDock | TacticEnable | seen |
| zpAlexandriaDryDock | TacticEnable | seen |
| zpConfederacyDryDock | TacticEnable | seen |
| zpPhanarAegeanDryDock | TacticEnable | pattern |
| zpSPCBosporBlockade | CreatePower, UIAlert | pattern |
| zpSpanishHabsburgs | none | unknown |
| zpAustrianHabsburgs | none | unknown |
| zpExtendedInuits | none | unknown |
| zpExtendedPhanar | none | unknown |
| zpExtendedStuart | none | unknown |
| zpExtendedStuartLondon | none | unknown |
| zpExtendedBourbons | none | unknown |
| zpExtendedBourbonsSPC | none | unknown |
| zpChateauRoyalShadow | none | unknown |
| zpSPCAztecAltarColonializeShadow | TacticEnable | pattern |
| zpSPCAztecAltarBasicShadow | TacticEnable | pattern |
| zpSPCAztecAltarLakeCeremonyShadow | TacticEnable | pattern |
| zpNatKorowaiStealth | TacticEnable | pattern |
| zpFrenchRevolutionShadow | none | unknown |
| zpCommonwealthRevolutionShadow | none | unknown |
| zpSPCPirateRandomShip1Shadow | RandomTech | pattern |
| zpSPCPirateRandomShip2Shadow | RandomTech | pattern |
| zpSPCPirateForeignAlliesShadow | RandomTech | pattern |
| zpRevolutionCSAShadow | PowerDataOverride | pattern |

