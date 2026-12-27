# Measured scaffolds and buildings

Read from the game's own files on 27 December 2026 (audit record `2026-12-27-claude-opus-5.6-scaffold-01`). Metres; X = left to right, Z = front to
back. Numbers only: no file of the game lies here. The check repeats every row: `scaffold_check.py --game <animfile>`.

## Asian scaffold models

The size includes loose piles. Bamboo is the material `mata`, piles are `matb`.

| model | X x Z (whole, piles included) | top | lowest | triangles |
|---|---|---|---|---|
| asi_2x2_frame | 5.1 x 4.7 | 3.0 | -0.0 | 268 |
| asi_2x2_stage1 | 6.6 x 6.4 | 2.2 | -0.7 | 380 |
| asi_2x2_stage2 | 6.5 x 6.6 | 3.4 | -0.7 | 396 |
| asi_3x3_frame | 6.4 x 6.6 | 4.5 | -0.0 | 468 |
| asi_3x3_stage1 | 8.3 x 8.7 | 2.6 | -0.7 | 569 |
| asi_3x3_stage2 | 8.6 x 8.8 | 3.7 | -0.7 | 583 |
| asi_4x4_frame | 8.1 x 7.9 | 4.5 | -0.0 | 480 |
| asi_4x4_stage1 | 11.2 x 10.9 | 2.6 | -0.7 | 673 |
| asi_4x4_stage2 | 11.4 x 11.1 | 3.7 | -0.7 | 507 |
| asi_5x5_stage1 | 13.1 x 13.0 | 2.6 | -0.7 | 673 |
| asi_5x5_stage2 | 13.2 x 13.1 | 3.7 | -0.7 | 507 |
| asi_5x7_frame | 14.8 x 10.2 | 4.5 | -0.0 | 612 |
| asi_5x7_stage1 | 17.5 x 13.0 | 2.6 | -0.7 | 813 |
| asi_5x7_stage2 | 17.6 x 13.1 | 3.7 | -0.7 | 529 |
| asi_7x7_agra_frame | 14.0 x 14.0 | 4.5 | -0.2 | 626 |
| asi_7x7_agra_stage1 | 17.2 x 16.9 | 2.6 | -0.7 | 952 |
| asi_7x7_frame | 12.8 x 12.5 | 4.5 | -0.0 | 624 |
| asi_7x7_stage1 | 17.2 x 16.9 | 2.6 | -0.7 | 962 |
| asi_7x7_stage2 | 17.4 x 17.0 | 4.2 | -0.7 | 996 |

## What the game's buildings use

R = obstruction radius X x Z.

| building | R | scaffold | decals |
|---|---|---|---|
| Japanese shrine, Indian house | 2x2 | 2x2 | 7x7 (house 6.5); shrine p66 none |
| rice paddy | 2x2 | 2x2 | field 16x16; p66 also attaches `paddy_con` ROOT -> ROOT |
| sacred field | 3x3 | 2x2 | own |
| Chinese village | 4x4 | 3x3 | village_decal 9x9 |
| orchard / grove | 3x3 | 3x3 / 4x4, no frame | own |
| monastery | 4x4 | 3x3; Indian Colonial 4x4; Indian Industrial 4x4, 4x4, then 3x3 at p66 | 2x2_construction_decal 8x8, footprint_japan_monastery 8x8; Japanese p66 none |
| barracks (bansho), war academy | 4x4 | 4x4 | 2x2_construction_decal 10x10; Japanese p66 none |
| dojo | 4x5 | 4x4 | med_factory_grnd 9x9 |
| stable | 4x5 | 4x4 | 12x12, then japan_stable_decal 10x13.5 |
| caravanserai | 3x5 | 4x4 | own |
| consulate | 4x4 | 4x4 | 2x2_construction_decal 10x10, consulate_ground 10x10 at z -0.25 |
| market | 5x5 | 4x4 | 12x12, market_ground_generic 12x12 |
| castle | 4x4 | 4x4; p66 of Chinese upgrades and Japanese Fortified 3x3 | castle_ground 12.5; with 3x3: 9.5 |
| regicide castle | 6x6 | 3x3 (9.8 tower swallows it) | own |
| Town Center, Japanese | 4x4 | 4x4 | castle_ground 11x11; p66 asian_age1_ground 10x10 |
| Town Center, Chinese / Indian | 4x4 | 4x4 | china_footprint 12x12, p66 none / asian_age1_ground 10x10 all stages |
| dock | 4x3 | `constructions\dock_stage1`, `dock_stage2`; p66 own body + `dock_stage2` | none (1x1), p66 11x8 without texture |
| Charminar, Porcelain, Victory, White Pagoda | 4-5 x 4-4.5 | 4x4 | 11-11.5 |
| Confucian, Golden Pavilion, Karni Mata | 5x6, 6x5, 6x5 | 5x5 + 4x4 frame | 14 / 11.5 |
| Great Buddha, Torii, Toshogu, Taj, Temple of Heaven | 6x4, 6x4, 6x5, 7x4.5, 7x5 | 5x7 | 17.5x9.5 (Torii 15x10) |
| Imperial Palace, Summer Palace, Agra Fort | 8x8, 7x8, 9x7 | 7x7 (Agra: own stage1 and frame) | own |

## Walls against the fence

Free space from the wall to the bamboo on each side at `p66`; negative = the wall passes the fence.

| construction model | scaffold | walls X x Z (0.3-3.6 m) | height | free gap -X +X -Z +Z | bamboo inside |
|---|---|---|---|---|---|
| india_house_age1_01_con_stage3 | asi_2x2_stage2 | 3.3 x 3.9 | 4.3 | +1.2 +1.7 +1.0 +1.4 | 0.04 |
| india_house_age1_02_con_stage3 | asi_2x2_stage2 | 3.5 x 3.7 | 4.4 | +1.3 +1.5 +1.1 +1.5 | 0.11 |
| india_house_age1_03_con_stage3 | asi_2x2_stage2 | 3.4 x 3.0 | 4.4 | +1.4 +1.3 +1.2 +2.1 | 0.04 |
| india_house_age4_01_con_stage3 | asi_2x2_stage2 | 3.7 x 4.5 | 4.3 | +1.0 +1.6 +0.8 +1.0 | 0.08 |
| india_house_age4_02_con_stage3 | asi_2x2_stage2 | 4.2 x 4.2 | 4.6 | +1.1 +1.0 +1.1 +1.0 | 0.16 |
| india_house_age4_03_con_stage3 | asi_2x2_stage2 | 4.2 x 3.7 | 4.8 | +1.0 +1.0 +1.3 +1.4 | 0.08 |
| india_ricepaddy_age1_con_stage3 | asi_2x2_stage2 | 2.8 x 2.8 | 4.5 | +1.9 +1.6 +1.3 +2.1 | 0.00 |
| india_ricepaddy_age2_con_stage3 | asi_2x2_stage2 | 2.8 x 2.9 | 4.5 | +1.8 +1.5 +1.3 +2.1 | 0.00 |
| india_ricepaddy_age4_con_stage3 | asi_2x2_stage2 | 2.8 x 2.9 | 7.4 | +1.8 +1.6 +1.3 +2.1 | 0.00 |
| japan_ricepaddy_age1_con_stage3 | asi_2x2_stage2 | 2.8 x 3.0 | 4.3 | +1.8 +1.6 +1.2 +2.0 | 0.00 |
| india_sacredfield_age1_con_stage3 | asi_2x2_stage2 | 7.7 x 5.7 | 2.0 | -0.8 -0.7 +0.4 +0.2 | 0.15 |
| india_sacredfield_age2_con_stage3 | asi_2x2_stage2 | 7.5 x 5.6 | 3.2 | -0.7 -0.6 +0.2 +0.5 | 0.15 |
| india_sacredfield_age4_con_stage3 | asi_2x2_stage2 | 7.4 x 5.4 | 2.3 | -0.6 -0.7 +0.4 +0.5 | 0.18 |
| japan_shrine_age1_01_con_stage3 | asi_2x2_stage2 | 3.8 x 4.0 | 4.4 | +1.3 +1.0 +1.2 +1.0 | 0.03 |
| japan_shrine_age1_02_con_stage3 | asi_2x2_stage2 | 4.1 x 3.9 | 4.9 | +1.1 +1.0 +1.2 +1.1 | 0.01 |
| japan_shrine_age1_03_con_stage3 | asi_2x2_stage2 | 3.9 x 4.1 | 4.8 | +1.2 +0.9 +0.9 +1.2 | 0.05 |
| japan_shrine_age2_01_con_stage3 | asi_2x2_stage2 | 3.6 x 3.8 | 4.7 | +1.4 +1.2 +1.3 +1.2 | 0.01 |
| japan_shrine_age2_02_con_stage3 | asi_2x2_stage2 | 4.1 x 4.0 | 5.0 | +1.1 +0.9 +1.1 +1.1 | 0.04 |
| japan_shrine_age2_03_con_stage3 | asi_2x2_stage2 | 3.7 x 4.1 | 5.0 | +1.3 +1.1 +1.1 +1.0 | 0.07 |
| japan_shrine_age4_01_con_stage3 | asi_2x2_stage2 | 3.7 x 3.4 | 4.7 | +1.4 +1.2 +1.6 +1.3 | 0.03 |
| japan_shrine_age4_02_con_stage3 | asi_2x2_stage2 | 4.5 x 4.0 | 5.0 | +0.9 +0.7 +1.2 +0.9 | 0.05 |
| japan_shrine_age4_03_con_stage3 | asi_2x2_stage2 | 3.9 x 3.6 | 5.3 | +1.2 +1.2 +1.1 +1.6 | 0.05 |
| china_castle_age2_con_stage3 | asi_3x3_stage2 | 7.1 x 7.0 | 10.5 | +0.7 +0.5 +0.8 +0.5 | 0.51 |
| china_castle_age4_con_stage3 | asi_3x3_stage2 | 7.1 x 7.0 | 10.5 | +0.7 +0.6 +0.8 +0.5 | 0.51 |
| japanese_castle_age4_construction | asi_3x3_stage2 | 7.4 x 7.8 | 10.1 | +0.5 +0.4 +0.3 +0.2 | 0.70 |
| castle_regicide_construction | asi_3x3_stage2 | 9.8 x 9.8 | 11.8 | -0.5 -0.9 -0.8 -0.7 | 0.95 |
| china_monastery_age1_con_stage3 | asi_3x3_stage2 | 5.5 x 6.7 | 7.6 | +1.5 +1.3 +1.4 +0.2 | 0.05 |
| china_monastery_age2_con_stage3 | asi_3x3_stage2 | 5.7 x 6.6 | 9.9 | +1.3 +1.2 +1.3 +0.3 | 0.05 |
| china_monastery_age4_con_stage3 | asi_3x3_stage2 | 5.4 x 6.5 | 11.4 | +1.5 +1.4 +1.3 +0.4 | 0.04 |
| india_monastery_age1_con_stage3 | asi_3x3_stage2 | 6.5 x 6.5 | 6.8 | +1.0 +0.9 +0.9 +0.9 | 0.13 |
| india_monastery_age4_con_stage3 | asi_3x3_stage2 | 8.2 x 8.1 | 10.8 | +0.0 +0.1 +0.1 +0.0 | 0.69 |
| japan_monastery_age1_con_stage3 | asi_3x3_stage2 | 6.0 x 5.9 | 6.6 | +1.1 +1.2 +1.2 +1.2 | 0.03 |
| japan_monastery_age2_con_stage3 | asi_3x3_stage2 | 6.0 x 5.9 | 9.4 | +1.2 +1.2 +1.2 +1.2 | 0.03 |
| japan_monastery_age4_con_stage3 | asi_3x3_stage2 | 6.0 x 5.9 | 9.4 | +1.2 +1.1 +1.2 +1.2 | 0.03 |
| japan_village_age1_01_con_stage3 | asi_3x3_stage2 | 7.9 x 8.3 | 2.9 | +0.2 +0.2 +0.2 -0.2 | 0.23 |
| japan_village_age1_02_con_stage3 | asi_3x3_stage2 | 7.9 x 8.0 | 2.9 | +0.1 +0.3 +0.3 -0.0 | 0.30 |
| japan_village_age1_03_con_stage3 | asi_3x3_stage2 | 7.7 x 8.0 | 2.7 | +0.3 +0.3 +0.2 +0.1 | 0.18 |
| village_age_2_01_con | asi_3x3_stage2 | 8.0 x 8.2 | 3.5 | +0.3 +0.0 +0.1 -0.0 | 0.24 |
| village_age_2_02_con | asi_3x3_stage2 | 7.9 x 8.1 | 3.4 | +0.1 +0.3 +0.4 -0.2 | 0.28 |
| village_age_2_03_con | asi_3x3_stage2 | 7.8 x 8.2 | 3.4 | +0.3 +0.2 -0.0 +0.1 | 0.20 |
| village_age_4_01_con | asi_3x3_stage2 | 7.9 x 8.1 | 3.5 | +0.3 +0.0 +0.2 -0.0 | 0.25 |
| village_age_4_02_con | asi_3x3_stage2 | 8.0 x 8.2 | 3.4 | +0.1 +0.2 +0.0 +0.1 | 0.29 |
| village_age_4_03_con | asi_3x3_stage2 | 8.0 x 8.1 | 3.4 | +0.1 +0.1 +0.2 -0.1 | 0.17 |
| japan_bansho_age2_con_stage3 | asi_4x4_stage2 | 8.1 x 8.8 | 6.4 | +1.2 +1.3 +0.9 +0.4 | 0.09 |
| japan_bansho_age4_con_stage3 | asi_4x4_stage2 | 8.1 x 8.5 | 5.8 | +1.2 +1.2 +1.3 +0.4 | 0.03 |
| india_barracks_age2_con_stage3 | asi_4x4_stage2 | 7.7 x 8.9 | 5.3 | +1.3 +1.5 +0.4 +0.9 | 0.26 |
| india_barracks_age4_con_stage3 | asi_4x4_stage2 | 8.4 x 8.8 | 6.0 | +0.9 +1.1 +0.7 +0.7 | 0.37 |
| india_caravanserai_age2_con_stage3 | asi_4x4_stage2 | 7.6 x 10.8 | 6.2 | +2.1 +0.9 +0.2 -0.8 | 0.22 |
| india_caravanserai_age4_con_stage3 | asi_4x4_stage2 | 7.0 x 11.0 | 6.7 | +1.9 +1.6 +0.0 -0.9 | 0.28 |
| china_castle_age1_con_stage3 | asi_4x4_stage2 | 6.6 x 6.3 | 10.4 | +2.0 +1.9 +2.2 +1.6 | 0.00 |
| india_castle_age1_construction | asi_4x4_stage2 | 7.2 x 7.3 | 8.4 | +1.5 +1.7 +1.7 +1.1 | 0.03 |
| india_castle_age2_construction | asi_4x4_stage2 | 7.2 x 7.3 | 8.3 | +1.6 +1.7 +1.7 +1.2 | 0.02 |
| india_castle_age4_construction | asi_4x4_stage2 | 7.7 x 7.7 | 9.7 | +1.3 +1.4 +1.3 +1.1 | 0.05 |
| japanese_castle_age2_construction | asi_4x4_stage2 | 7.3 x 8.1 | 9.9 | +1.6 +1.6 +1.4 +0.7 | 0.05 |
| china_consulate_age2_con_stage3 | asi_4x4_stage2 | 8.5 x 7.9 | 5.1 | +0.8 +1.3 +1.4 +0.9 | 0.11 |
| china_consulate_age4_con_stage3 | asi_4x4_stage2 | 8.5 x 7.9 | 5.1 | +0.8 +1.2 +1.4 +0.9 | 0.07 |
| india_consulate_age1_con_stage3 | asi_4x4_stage2 | 8.4 x 7.8 | 4.6 | +0.9 +1.2 +1.4 +0.9 | 0.04 |
| india_consulate_age2_con_stage3 | asi_4x4_stage2 | 8.5 x 7.8 | 4.5 | +0.8 +1.3 +1.3 +1.0 | 0.10 |
| india_consulate_age4_con_stage3 | asi_4x4_stage2 | 8.4 x 7.8 | 4.5 | +0.9 +1.2 +1.4 +0.9 | 0.10 |
| japan_consulate_age1_con_stage3 | asi_4x4_stage2 | 8.4 x 7.0 | 5.2 | +0.8 +1.3 +1.5 +1.6 | 0.03 |
| japan_consulate_age2_con_stage3 | asi_4x4_stage2 | 8.4 x 7.8 | 5.2 | +0.8 +1.3 +1.4 +0.9 | 0.12 |
| japan_consulate_age4_con_stage3 | asi_4x4_stage2 | 8.5 x 7.9 | 5.2 | +0.9 +1.2 +1.4 +0.9 | 0.07 |
| japan_dojo_age4_con_stage3 | asi_4x4_stage2 | 7.9 x 7.5 | 6.4 | +1.3 +1.2 +1.2 +1.4 | 0.04 |
| india_monastery_age2_con_stage3 | asi_4x4_stage2 | 7.6 x 8.2 | 10.3 | +1.4 +1.6 +1.5 +0.5 | 0.05 |
| japan_stable_age2_con_stage3 | asi_4x4_stage2 | 7.9 x 10.8 | 4.0 | +0.9 +1.7 +0.1 -0.8 | 0.36 |
| japan_stable_age4_con_stage3 | asi_4x4_stage2 | 9.1 x 10.7 | 6.0 | +0.8 +0.7 -0.1 -0.5 | 0.30 |
| china_towncenter_age2_con_stage3 | asi_4x4_stage2 | 8.1 x 8.2 | 9.1 | +1.1 +1.3 +1.4 +0.5 | 0.13 |
| china_towncenter_age4_con_stage3 | asi_4x4_stage2 | 8.6 x 9.4 | 9.2 | +0.6 +1.3 +0.8 -0.1 | 0.17 |
| india_towncenter_age1_con_stage3 | asi_4x4_stage2 | 8.0 x 8.5 | 8.1 | +1.2 +1.3 +0.9 +0.8 | 0.13 |
| india_towncenter_age2_con_stage3 | asi_4x4_stage2 | 8.2 x 8.5 | 8.1 | +1.0 +1.3 +1.0 +0.6 | 0.18 |
| india_towncenter_age4_con_stage3 | asi_4x4_stage2 | 8.2 x 8.7 | 8.8 | +1.1 +1.2 +0.7 +0.8 | 0.20 |
| japan_towncenter_age1_con_stage3 | asi_4x4_stage2 | 9.1 x 8.5 | 6.2 | +1.2 +0.2 +1.4 +0.3 | 0.13 |
| japan_towncenter_age2_con_stage3 | asi_4x4_stage2 | 8.1 x 8.4 | 8.9 | +1.1 +1.3 +1.3 +0.4 | 0.11 |
| japan_towncenter_age4_con_stage3 | asi_4x4_stage2 | 8.4 x 9.1 | 9.6 | +1.2 +0.9 +0.8 +0.2 | 0.13 |
| china_market_age2_con_stage3 | asi_4x4_stage2 | 5.8 x 9.9 | 7.0 | -0.1 +4.8 +0.3 -0.1 | 0.44 |
| china_market_age4_con_stage3 | asi_4x4_stage2 | 6.5 x 9.6 | 7.0 | -0.2 +4.1 +0.4 +0.2 | 0.44 |
| india_market_age1_con_stage3 | asi_4x4_stage2 | 4.8 x 10.0 | 5.3 | +0.1 +5.8 +0.2 -0.0 | 0.44 |
| india_market_age2_con_stage3 | asi_4x4_stage2 | 6.7 x 10.2 | 5.8 | -0.1 +3.9 +0.1 -0.1 | 0.52 |
| india_market_age4_con_stage3 | asi_4x4_stage2 | 6.8 x 10.2 | 5.2 | -0.1 +3.8 +0.1 -0.1 | 0.48 |
| japan_market_age1_con_stage3 | asi_4x4_stage2 | 9.0 x 9.5 | 5.0 | +0.1 +1.4 +0.8 -0.1 | 0.30 |
| japan_market_age2_con_stage3 | asi_4x4_stage2 | 8.9 x 9.7 | 7.0 | +0.1 +1.4 +0.2 +0.1 | 0.39 |
| japan_market_age4_con_stage3 | asi_4x4_stage2 | 9.2 x 9.7 | 7.2 | +0.1 +1.2 +0.3 +0.2 | 0.42 |
| china_waracademy_age2_con_stage3 | asi_4x4_stage2 | 8.0 x 7.8 | 6.2 | +1.2 +1.3 +1.6 +0.8 | 0.07 |
| china_waracademy_age4_con_stage3 | asi_4x4_stage2 | 8.0 x 7.8 | 5.4 | +1.2 +1.3 +1.6 +0.7 | 0.04 |
| charminar_gate_con_stage3 | asi_4x4_stage2 | 9.1 x 7.3 | 13.2 | +0.8 +0.7 +1.8 +1.0 | 0.08 |
| porcelain_tower_con_stage3 | asi_4x4_stage2 | 9.2 x 7.1 | 10.7 | +0.6 +0.7 +2.0 +1.0 | 0.13 |
| india_victoryoftower_con | asi_4x4_stage2 | 8.1 x 8.2 | 14.0 | +1.2 +1.2 +1.3 +0.7 | 0.05 |
| white_pagoda_construction | asi_4x4_stage2 | 8.0 x 9.0 | 13.8 | +1.4 +1.1 +0.6 +0.5 | 0.15 |
| confucian_academy_construction | asi_5x5_stage2 | 8.6 x 10.8 | 8.6 | +2.0 +1.8 +1.2 +0.2 | 0.04 |
| golden_pavilion_construction | asi_5x5_stage2 | 10.6 x 8.5 | 9.4 | +0.9 +0.9 +1.9 +1.8 | 0.11 |
| karni_mata_con_stage3 | asi_5x5_stage2 | 10.2 x 9.7 | 7.0 | +1.1 +1.1 +1.3 +1.2 | 0.07 |
| giant_buddha_con_stage3 | asi_5x7_stage2 | 11.5 x 8.1 | 7.1 | +2.8 +2.4 +2.4 +1.8 | 0.00 |
| taj_mahal_con_stage3 | asi_5x7_stage2 | 12.2 x 8.4 | 9.8 | +2.4 +2.2 +2.1 +1.7 | 0.00 |
| china_temple_of_heaven_con_stage3 | asi_5x7_stage2 | 12.0 x 10.2 | 10.3 | +2.4 +2.4 +1.1 +0.9 | 0.03 |
| torii_gates_construction | asi_5x7_stage2 | 10.6 x 7.5 | 6.8 | +3.5 +2.6 +2.3 +2.4 | 0.00 |
| toshogu_shrine_construction | asi_5x7_stage2 | 12.6 x 10.5 | 8.2 | +2.1 +2.0 +1.6 +0.2 | 0.03 |
| agra_fort_construction | asi_7x7_stage2 | 13.1 x 13.7 | 7.5 | +0.4 +2.6 +1.1 +1.6 | 0.02 |
| imperial_palace_construction | asi_7x7_stage2 | 15.1 x 14.8 | 12.0 | +0.3 +0.6 +0.6 +1.1 | 0.38 |
| summer_palace_construction | asi_7x7_stage2 | 12.7 x 14.0 | 12.1 | +1.4 +2.0 +0.8 +1.7 | 0.03 |
| china_dock_age2_con_stage3 | dock_stage2 | 12.0 x 9.3 | 4.8 | +1.4 +1.7 -0.4 -1.3 | 0.05 |
| china_dock_age4_con_stage3 | dock_stage2 | 12.0 x 9.3 | 5.8 | +1.4 +1.7 -0.4 -1.2 | 0.04 |
| india_dock_age1_con_stage3 | dock_stage2 | 12.1 x 8.8 | 6.7 | +1.6 +1.4 +0.1 -1.3 | 0.02 |
| india_dock_age2_con_stage3 | dock_stage2 | 11.9 x 9.1 | 5.6 | +1.5 +1.6 -0.3 -1.2 | 0.07 |
| india_dock_age4_con_stage3 | dock_stage2 | 11.9 x 10.6 | 7.0 | +1.7 +1.5 -0.2 -2.8 | 0.05 |
| japan_dock_age1_con_stage3 | dock_stage2 | 12.1 x 9.2 | 4.2 | +1.5 +1.4 -0.2 -1.4 | 0.02 |
| japan_dock_age2_con_stage3 | dock_stage2 | 12.3 x 9.1 | 4.5 | +1.5 +1.4 -0.2 -1.3 | 0.01 |
| japan_dock_age4_con_stage3 | dock_stage2 | 12.1 x 9.1 | 6.0 | +1.4 +1.6 -0.3 -1.2 | 0.01 |
