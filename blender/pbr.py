"""Registry of the curated CC0 photo-scanned PBR library in blender/assets_pbr/.

Import-safe (no bpy).  Files are produced by `python3 blender/fetch_pbr.py`.

    import pbr
    pbr.PBR['lime_plaster_wall']['meters']     # world size of one texture tile (U), metres
    pbr.paths('red_brick', '1k')               # {'albedo': ..., 'normal': ..., 'rough': ..., 'ao': ...}

Per entry:
  dir      folder under assets_pbr/
  asset    source asset id (Poly Haven unless noted)
  meters   real-world width of one tile along U, metres (from the asset's scan dimensions)
  meters_uv (u, v) when the tile is not square
  tint     optional (r, g, b) multiplier for the albedo that we recommend for the scene, or None
  notes    what it is / how to use it
Maps: albedo = sRGB, normal = OpenGL (+Y up, Blender convention), rough / ao = non-colour.
"""
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets_pbr')
MAPS = ('albedo', 'normal', 'rough', 'ao')


def _e(asset, meters, tint=None, notes='', meters_uv=None):
    return {'asset': asset, 'meters': meters, 'meters_uv': meters_uv or (meters, meters),
            'tint': tint, 'notes': notes}


PBR = {
    # ---------------------------------------------------------------- walls
    'lime_plaster_wall': _e('worn_mossy_plasterwall', 1.80, None,
        'Off-white lime/whitewash plaster with grey-green damp stains and grime. Main exterior wall.'),
    'plaster_damp': _e('white_plaster_rough_01', 1.00, (0.70, 0.70, 0.62),
        'Olive-tan, water-stained rough plaster with darker damp blotches (albedo is mid-tone; the tint darkens it). Wall bases / plinth band, '
        'under eaves, blend in by height mask. 1 m tile: scale up (x1.5) or mask-blend to hide repeats.'),
    'plaster_interior': _e('yellow_plaster', 2.00, (1.0, 0.95, 0.85),
        'Warm ochre-yellow worn distemper plaster, mottled. Interior walls; the tint warms it toward lamp-lit amber.'),
    'plaster_peeling': _e('white_rough_plaster', 1.00, None,
        'White lime plaster flaking off in patches to grey render beneath. Accent patches, '
        'corners, the abandoned room.'),
    # ---------------------------------------------------------------- masonry
    'laterite_stone': _e('castle_brick_02_red', 1.50, (0.80, 0.62, 0.55),
        'No true laterite scan exists on Poly Haven; this is old rough, pitted red brick in irregular '
        'courses (~22x6 cm units). The tint pushes it toward dull maroon-brown laterite. Use for '
        'compound wall, plinth, gate pillars.'),
    'red_brick': _e('large_red_bricks', 2.00, None,
        'Old red brick, running bond, lighter mortar. Exposed brick where plaster has fallen, outbuildings.'),
    'clay_roof_tiles': _e('roof_09', 4.00, (0.80, 0.72, 0.68),
        'Weathered terracotta interlocking/channel tiles with lichen (closest scan to Mangalore tiles). '
        'Tile columns run along image V (vertical), rows of overlap along U; downslope = image bottom '
        '(-V), i.e. map V up-the-slope toward the ridge. ~13 tiles across 4 m. Tint darkens for wet/old.'),
    # ---------------------------------------------------------------- wood
    'teak_wood_old': _e('weathered_brown_planks', 1.80, (0.95, 0.82, 0.68),
        'Weathered brown planks, boards run along U (horizontal). Beams, rafters, verandah posts, '
        'old furniture. Tint warms toward teak.'),
    'wood_painted_green': _e('green_rough_planks', 1.50, None,
        'Weathered green-painted planks, paint worn on edges. Window shutters, louvres. Boards run along U.'),
    'wood_floor_dark': _e('old_wooden_floor_02', 2.03, (0.70, 0.62, 0.56),
        'Warm brown worn strip/plank floor (albedo is mid-brown; tint darkens it), narrow boards along U, scuffs. Interior floors / loft.'),
    'door_wood': _e('wooden_garage_door', 1.98, None,
        'Dark wooden panelled door with pyramid iron studs (reads like a Chettinad/Konkan studded '
        'door). 4 panel rows x ~4 per tile. Fit 1 tile (or half in U) on the main door leaf.'),
    'mirror_frame_wood': _e('wood_table_worn', 0.55, None,
        'Dark worn varnished hardwood, grain along V. Mirror frame, small furniture, cupboard.'),
    # ---------------------------------------------------------------- floors
    'kota_stone_floor': _e('worn_tile_floor', 2.00, None,
        'Dark grey-green worn square stone slabs (~50 cm) with grime: Kota-stone verandah floor.'),
    'patterned_floor_tiles': _e('dirty_tiles', 2.26, None,
        'Red-oxide cement floor tiles (~20 cm), stained and mottled: the classic Indian red-oxide / '
        'Athangudi-style floor. No CC0 encaustic-pattern scan was suitable.'),
    'concrete_floor_worn': _e('damaged_concrete_floor', 4.50, None,
        'Dark brown damp, scuffed concrete floor. Kitchen, store room, courtyard slab.'),
    # ---------------------------------------------------------------- ground
    'mud_wet': _e('brown_mud_02', 1.30, None,
        'Dark wet brown mud with small stones. Base yard ground. Small tile: scale x2 and blend.'),
    'mud_puddles_ground': _e('brown_mud_03', 1.30, None,
        'Very wet mud with shiny water patches (roughness map has the wet areas). Puddle zones, by the gate.'),
    'mud_tracks': _e('muddy_tracks', 2.25, None,
        'Reddish-brown wet mud with tyre/foot tracks, tracks run along V. Driveway / road to gate (bonus key).'),
    'gravel': _e('rocky_gravel', 1.81, (0.85, 0.80, 0.78),
        'Reddish-brown angular gravel (laterite-region look). Path to the house, roadside.'),
    'grass_ground': _e('sparse_grass', 2.00, (0.85, 0.90, 0.82),
        'Dark short dense grass/moss ground, olive-green. Wet lawn / field edges.'),
    'leaves_ground': _e('dry_decay_leaves', 2.00, (0.70, 0.66, 0.60),
        'Dense brown decaying leaf litter. Tint darkens it to read as wet. Under trees, corners.'),
    # ---------------------------------------------------------------- trees
    'bark_tree': _e('bark_brown_02', 1.00, None,
        'Furrowed brown bark with green moss streaks. Mango/jackfruit-type trunks. Grain along V.'),
    'bark_palm': _e('palm_bark', 1.86, None,
        'Coconut/areca palm trunk: ringed horizontal ridges along U (rings run around the trunk). Bonus key.'),
    # ---------------------------------------------------------------- metal
    'rusty_iron': _e('rusty_metal_04', 2.00, None,
        'Heavily rusted metal with remnants of grey-white paint, rust streaks running along V. Darken (or use only the rustier areas) for black-painted wrought iron. Wrought-iron gate, railings, grilles. '
        'The source also has a metalness map (not downloaded): treat as non-metal paint/rust, rough ~0.7.'),
    'metal_painted_car': _e('green_metal_rust', 1.00, None,
        'Dark bottle-green painted metal, mostly intact with light wear and rust specks. Old car body '
        '(Ambassador/Fiat-style). Green is baked into the albedo; tints only shift it slightly.'),
    # ---------------------------------------------------------------- textiles
    'fabric_cotton': _e('fabric_pattern_05', 0.50, None,
        'Off-white cotton with blue window-pane check (col_01 variant). Men\'s shirt, ~16 cm checks.'),
    'fabric_saree': _e('quatrefoil_jacquard_fabric', 0.28, None,
        'Deep red woven jacquard with small quatrefoil motif. Saree / blouse. No AO map.',
        meters_uv=(0.280, 0.284)),
    'fabric_upholstery': _e('velour_velvet', 0.284, None,
        'Crimson-pink velour (try tint (0.7,0.45,0.5) for faded maroon). Old sofa, car bench seat.', meters_uv=(0.284, 0.2735)),
    'leather_worn': _e('fabric_leather_02', 0.50, None,
        'Tan-brown worn leather with creases and seams. Bags, belt, chair seat, car seat bolsters.'),
    'rug_pattern': _e('floral_jacquard', 0.253, (0.75, 0.30, 0.25),
        'Grey floral damask jacquard; the tint turns it into a faded maroon patterned rug/durrie. '
        'Non-square tile.', meters_uv=(0.253, 0.384)),
    'dust_sheet_cloth': _e('terlenka', 0.266, None,
        'Plain off-white/beige woven cloth. Dust sheets over furniture, curtains, bedsheets.',
        meters_uv=(0.266, 0.266)),
}

for _k, _v in PBR.items():
    _v['dir'] = os.path.join(ROOT, _k)


def paths(key, res='2k'):
    """Map paths for `key` at '2k' or '1k'; maps that are missing on disk -> None."""
    if res not in ('2k', '1k'):
        raise ValueError("res must be '2k' or '1k'")
    d = PBR[key]['dir']
    suf = '' if res == '2k' else '_1k'
    out = {}
    for m in MAPS:
        p = os.path.join(d, f'{m}{suf}.jpg')
        out[m] = p if os.path.exists(p) else None
    return out


def available():
    """Keys whose albedo is present on disk."""
    return [k for k in PBR if paths(k)['albedo']]


if __name__ == '__main__':
    for k, v in PBR.items():
        p = paths(k)
        print(f"{k:24s} {v['asset']:28s} {v['meters']:5.2f} m  maps: "
              + ','.join(m for m in MAPS if p[m]))
