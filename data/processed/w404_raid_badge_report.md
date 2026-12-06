# Wizard404 raid and badge audit

- Raid items: **821**
- Badge-required items: **76**
- Badge items with API ReqHasBadge data: **76**

## Sample raid items

- `1712287` Ardent Crimefighter's Hat (Level 180+) (level 180)
- `1693998` Ardent Crimefighter's Hat (Level 170+) (level 170)
- `1712308` Ardent Private Eye's Hat (Level 180+) (level 180)
- `1696019` Ardent Private Eye's Hat (Level 170+) (level 170)
- `1569119` Balanced Conical of The Void (Level 150+) (level 150)
- `1588732` Balanced Conical of The Void (Level 160+) (level 160)
- `1712290` Clever Crimefighter's Hat (Level 180+) (level 180)
- `1696001` Clever Crimefighter's Hat (Level 170+) (level 170)
- `1712311` Clever Private Eye's Hat (Level 180+) (level 180)
- `1696022` Clever Private Eye's Hat (Level 170+) (level 170)
- `1712288` Crafty Crimefighter's Hat (Level 180+) (level 180)
- `1693999` Crafty Crimefighter's Hat (Level 170+) (level 170)

## Badge requirements

| Badge | Items |
|---|---:|
| Earn all badges for Challenge Mode in Selenopolis | 10 |
| Foremost Everythingist | 4 |
| Aggrobah Enforcer | 4 |
| Earn all badges for Ahmarra Challenge Mode | 4 |
| Earn all badges for Aquila Challenge Mode | 4 |
| Champion of Art and Espionnage | 4 |
| Earn all badges for Barkingham Palace Challenge Mode | 4 |
| Earn all badges for Darkmoor Challenge Modes | 4 |
| Scion of Challenge Mode | 3 |
| Team Player | 3 |
| Clean Plate Club | 3 |
| Cosmic Completionist | 3 |
| Complete all Wallaru Challenge Modes 50 Times | 3 |
| Position Coach | 3 |
| Ghultures' Bane | 2 |
| Boa Bruiser | 2 |
| Sayameez Sergeant | 2 |
| Tabbi Soldier | 2 |
| Serpentine Scout | 2 |
| Calixco Commando | 2 |
| Dunes Marshal | 2 |
| Caterwaul Conscript | 2 |
| Dunes Warrior | 2 |
| Trengil Thrasher | 1 |
| Conscript Crusher | 1 |

## Acquisition fields on badge items

`sold_by`: 76, `crafted_by`: 7

## Method

- Raid membership uses the local Wizard404 source overlay bit 10 (`Raid`).
- Badge requirements were read from `/api/v1/items/{template_id}` at `data.parsed_data.purchase_requirements.requirements[]` where `class == "ReqHasBadge"`.
- The public item-detail API does not expose a Raid source field; the local Wizard404 source overlay is required for Raid classification.
