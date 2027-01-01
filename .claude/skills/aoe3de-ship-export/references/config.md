# The settings of one ship: `MOD/tools/<ship>/ship.json`

Lengths marked **B** are Blender units of the source file (x right, y towards the stern, z up); **G** are game units
(x, y up, z towards the bow). The build turns B into G: `(-x, z, -y) * scale`, then up by `lift`.

| Key | Meaning |
| --- | --- |
| `name` | file stem and art folder: `art/units/<name>/<name>.gr2` |
| `art` | other folder under `art/`; default `units/<name>` |
| `scale`, `lift` | size, and height of the keel against the water line at 0 (**G**). Change them together: 10% bigger = both x 1.1 |
| `materials` | text found in the Blender material name -> page in the game (`mata`, `matb`, ...) |
| `textures`, `normals` | picture path with `{page}` and `{map}` (BaseColor, Normals, Masks, Details); `"opengl"` flips green |
| `pages.<mat>.file` | what `{page}` stands for |
| `pages.<mat>.shared` | instead of `file`: a page already in the mod, path under `art/` without `_BaseColor.ddt`. Nothing is copied |
| `pages.<mat>.details` | `false` = page without player colour. Default: there is a Details picture |
| `pages.<mat>.cutout` | `true` = BaseColor has holes (DXT5). The material must then be a `*cutout*` one in both stages |
| `pages.<mat>.intact`, `.damaged` | `materialdef` per model; plain wood: `default`, `destructible` |
| `two_sided` | objects that are single sheets (sail cloth): they get a back |
| `donor.intact`, `.damaged`, `.hkt` | vanilla files under WORK, never in a repository |
| `donor.hull_bone` | donor bone our rigid parts hang on in the intact model |
| `donor.rename` | optional `[kind, donor name, new name]` for a misspelt donor bone |
| `place` | donor bone -> one of our bones, or a point `[x, y, z]` (**G**). Muzzles are placed on our cannons by the build |
| `damaged.attach` | `[text in object name, lowest z (B), animtrans bone]`, first match: what moves with a clip in the broken ship |
| `damaged.animtrans` | animtrans bones the donor lacks -> the piece they fall with |
| `damaged.reparent` | donor bone -> animtrans it must fall with (a flag on a mast) |
| `damaged.pieces` | rules, first match: `object` (text in the name, lower case), optional `x_min/x_max/z_min/z_max` (**B**) -> `piece` |
| `damaged.not_hull` | starts of donor piece names that are no hull (masts, lids): hull triangles never go there |
| `damaged.donor_hull_top` | donor height (**G**) above which it is no longer hull |
| `damaged.hull_box` | corner to corner box of our hull (**B**); laid over the donor's hull to share out triangles |
| `damaged.inside` | objects whose broken pieces show a dark wooden inside |
| `damaged.small` | parts smaller than this (**G**) stay whole, on one piece |
| `animfile.muzzles` | guns per side |
| `animfile.fishing` | `true` = gathers fish: adds GatherFish and the net |
| `animfile.selection`, `.splash` | selection oval width and length, water splash size (**G**) |
| `animfile.flags` | list of `bone`, `texture`, `size`: cloth flags |
| `animfile.bones` | more bones the game must know by name |
| `animfile.foam_idle`, `.foam_move`, `.foam_death`, `.death`, `.debris` | effects: copy the names from the donor's animfile |

**Pieces, how to fill them.** First build without rules. `ship_build` prints the triangles per piece. Give every mast,
cabin, rudder and prop group the donor piece that stands at the same place, so that it falls with the deck under it. Name
the objects for this in Blender: `cabin_lanterns` falls with the cabin, `props_bow` with the bow. Look at `broken` again.
