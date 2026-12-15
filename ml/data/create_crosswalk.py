#!/usr/bin/env python3
"""Create FL-* to database slug crosswalk and generate reviewed annotations."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "v4"))

from taxonomy import TAXONOMY

# Crosswalk: FL-* class_id -> database slug (from seed_ingredients.sql)
CROSSWALK = {
    # Grain (FL-001 to FL-021)
    'FL-001': 'wheat_flour',
    'FL-002': 'all_purpose_flour',
    'FL-003': 'rice_flour',
    'FL-004': 'corn_flour',
    'FL-005': 'rice_flour',
    'FL-006': 'barley',
    'FL-007': 'rye',
    'FL-008': 'almond_flour',
    'FL-009': 'chickpea_flour',
    'FL-010': 'almond_flour',
    'FL-011': 'coconut_flour',
    'FL-012': 'tapioca_starch',
    'FL-013': 'corn_starch',
    'FL-014': 'potato_starch',
    'FL-015': 'corn_starch',
    'FL-016': 'wheat_starch',
    'FL-017': 'rice_flour',
    'FL-018': 'semolina',
    'FL-019': 'rolled_oats',
    'FL-020': 'wheat_bran',
    'FL-021': 'rice_bran',

    # Sweetener (FL-022 to FL-041)
    'FL-022': 'cane_sugar',
    'FL-023': 'brown_sugar',
    'FL-024': 'cane_sugar',
    'FL-025': 'cane_sugar',
    'FL-026': 'glucose_syrup',
    'FL-027': 'fructose',
    'FL-028': 'dextrose',
    'FL-029': 'maltose',
    'FL-030': 'lactose',
    'FL-031': 'honey',
    'FL-032': 'maple_syrup',
    'FL-033': 'agave_syrup',
    'FL-034': 'molasses',
    'FL-035': 'invert_sugar_syrup',
    'FL-036': 'high_fructose_corn_syrup',
    'FL-037': 'rice_syrup',
    'FL-038': 'date_syrup',
    'FL-039': 'coconut_sugar',
    'FL-040': 'malt_extract',
    'FL-041': 'treacle',

    # Oil/Fat (FL-042 to FL-061)
    'FL-042': 'sunflower_oil',
    'FL-043': 'palm_oil',
    'FL-044': 'palm_oil',
    'FL-045': 'coconut_oil',
    'FL-046': 'olive_oil',
    'FL-047': 'soybean_oil',
    'FL-048': 'canola_oil',
    'FL-049': 'canola_oil',
    'FL-050': 'corn_oil',
    'FL-051': 'sesame_oil',
    'FL-052': 'peanut_oil',
    'FL-053': 'cottonseed_oil',
    'FL-054': 'rice_bran_oil',
    'FL-055': 'safflower_oil',
    'FL-056': 'avocado_oil',
    'FL-057': 'cocoa_butter',
    'FL-058': 'butter',
    'FL-059': 'ghee',
    'FL-060': 'shortening',
    'FL-061': 'palm_olein',

    # Dairy/Egg (FL-062 to FL-080)
    'FL-062': 'milk_powder',
    'FL-063': 'skim_milk_powder',
    'FL-064': 'whole_milk_powder',
    'FL-065': 'whey',
    'FL-066': 'whey_protein_concentrate',
    'FL-067': 'milk_protein_concentrate',
    'FL-068': 'casein',
    'FL-069': 'sodium_caseinate',
    'FL-070': 'buttermilk',
    'FL-071': 'cream',
    'FL-072': 'cheddar_cheese',
    'FL-073': 'mozzarella_cheese',
    'FL-074': 'yogurt',
    'FL-075': 'milk_solids',
    'FL-076': 'condensed_milk',
    'FL-077': 'egg_powder',
    'FL-078': 'dried_egg_white',
    'FL-079': 'dried_egg_yolk',
    'FL-080': 'whole_egg',

    # Plant Protein (FL-081 to FL-100)
    'FL-081': 'soy_protein_isolate',
    'FL-082': 'soy_protein_concentrate',
    'FL-083': 'textured_vegetable_protein',
    'FL-084': 'pea_protein',
    'FL-085': 'rice_protein',
    'FL-086': 'vital_wheat_gluten',
    'FL-087': 'vital_wheat_gluten',
    'FL-088': 'lentil_flour',
    'FL-089': 'pea_flour',
    'FL-090': 'soy_flour',
    'FL-091': 'peanut_flour',
    'FL-092': 'sunflower_protein',
    'FL-093': 'pumpkin_seed_protein',
    'FL-094': 'hemp_protein',
    'FL-095': 'fava_bean_protein',
    'FL-096': 'chickpea_protein',
    'FL-097': 'potato_protein',
    'FL-098': 'oat_protein',
    'FL-099': 'almond_protein',
    'FL-100': 'sesame_protein',

    # Herb/Spice (FL-101 to FL-120)
    'FL-101': 'salt',
    'FL-102': 'salt',
    'FL-103': 'black_pepper',
    'FL-104': 'black_pepper',
    'FL-105': 'paprika',
    'FL-106': 'turmeric',
    'FL-107': 'cumin',
    'FL-108': 'coriander',
    'FL-109': 'cinnamon',
    'FL-110': 'ginger',
    'FL-111': 'garlic',
    'FL-112': 'onion',
    'FL-113': 'chili_powder',
    'FL-114': 'cardamom',
    'FL-115': 'clove',
    'FL-116': 'nutmeg',
    'FL-117': 'oregano',
    'FL-118': 'basil',
    'FL-119': 'thyme',
    'FL-120': 'rosemary',

    # Fruit/Veg (FL-121 to FL-140)
    'FL-121': 'tomato_paste',
    'FL-122': 'tomato_paste',
    'FL-123': 'apple_juice_concentrate',
    'FL-124': 'lemon_juice_concentrate',
    'FL-125': 'orange_juice_concentrate',
    'FL-126': 'mango_puree',
    'FL-127': 'banana_puree',
    'FL-128': 'strawberry_puree',
    'FL-129': 'raspberry_puree',
    'FL-130': 'pineapple_juice_concentrate',
    'FL-131': 'carrot_powder',
    'FL-132': 'beetroot_powder',
    'FL-133': 'spinach_powder',
    'FL-134': 'pumpkin_puree',
    'FL-135': 'onion_flakes',
    'FL-136': 'garlic_puree',
    'FL-137': 'potato_flakes',
    'FL-138': 'cocoa_powder',
    'FL-139': 'cocoa_mass',
    'FL-140': 'desiccated_coconut',

    # Additive (FL-141 to FL-160)
    'FL-141': 'citric_acid_anhydrous',
    'FL-142': 'ascorbic_acid',
    'FL-143': 'lactic_acid',
    'FL-144': 'acetic_acid',
    'FL-145': 'malic_acid',
    'FL-146': 'tartaric_acid',
    'FL-147': 'phosphoric_acid',
    'FL-148': 'sodium_benzoate',
    'FL-149': 'potassium_sorbate',
    'FL-150': 'calcium_propionate',
    'FL-151': 'sodium_nitrite',
    'FL-152': 'sodium_nitrate',
    'FL-153': 'monosodium_glutamate',
    'FL-154': 'xanthan_gum',
    'FL-155': 'guar_gum',
    'FL-156': 'locust_bean_gum',
    'FL-157': 'pectin',
    'FL-158': 'carrageenan',
    'FL-159': 'lecithin',
    'FL-160': 'baking_powder',

    # Additive_2 (FL-161 to FL-180)
    'FL-161': 'calcium_carbonate',
    'FL-162': 'sodium_carbonate',
    'FL-163': 'potassium_carbonate',
    'FL-164': 'calcium_chloride',
    'FL-165': 'sodium_citrate',
    'FL-166': 'potassium_citrate',
    'FL-167': 'sodium_lactate',
    'FL-168': 'calcium_lactate',
    'FL-169': 'sorbitol',
    'FL-170': 'xylitol',
    'FL-171': 'erythritol',
    'FL-172': 'sucralose',
    'FL-173': 'aspartame',
    'FL-174': 'acesulfame_potassium',
    'FL-175': 'steviol_glycosides',
    'FL-176': 'silicon_dioxide',
    'FL-177': 'titanium_dioxide',
    'FL-178': 'riboflavin',
    'FL-179': 'tocopherol',
    'FL-180': 'glycerol',
}

def main():
    # Write crosswalk CSV
    import csv
    from pathlib import Path

    crosswalk_path = Path('ml/data/annotated/fl_to_slug_crosswalk.csv')
    crosswalk_path.parent.mkdir(parents=True, exist_ok=True)

    with open(crosswalk_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['fl_class_id', 'database_slug', 'canonical_name', 'type', 'category'])
        for item in TAXONOMY:
            slug = CROSSWALK.get(item.class_id, '')
            writer.writerow([item.class_id, slug, item.canonical_name, item.type, item.category])

    print(f'Wrote crosswalk to {crosswalk_path}')
    print(f'Total mappings: {len(CROSSWALK)}')
    print(f'Taxonomy classes: {len(TAXONOMY)}')

    # Verify coverage
    mapped = sum(1 for item in TAXONOMY if item.class_id in CROSSWALK and CROSSWALK[item.class_id])
    print(f'Mapped: {mapped}/{len(TAXONOMY)}')

if __name__ == '__main__':
    main()