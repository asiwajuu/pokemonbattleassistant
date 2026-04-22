from playwright.sync_api import sync_playwright
import time
import serial

ser = serial.Serial('COM3', 115200, timeout=1)

type_chart = {
    'Normal':   {'Rock': 0.5, 'Ghost': 0, 'Steel': 0.5},
    'Fire':     {'Fire': 0.5, 'Water': 0.5, 'Rock': 0.5, 'Dragon': 0.5, 'Grass': 2, 'Ice': 2, 'Bug': 2, 'Steel': 2},
    'Water':    {'Water': 0.5, 'Grass': 0.5, 'Dragon': 0.5, 'Fire': 2, 'Ground': 2, 'Rock': 2},
    'Electric': {'Electric': 0.5, 'Grass': 0.5, 'Dragon': 0.5, 'Ground': 0, 'Water': 2, 'Flying': 2},
    'Grass':    {'Fire': 0.5, 'Grass': 0.5, 'Poison': 0.5, 'Flying': 0.5, 'Bug': 0.5, 'Dragon': 0.5, 'Steel': 0.5, 'Water': 2, 'Ground': 2, 'Rock': 2},
    'Ice':      {'Water': 0.5, 'Ice': 0.5, 'Grass': 2, 'Ground': 2, 'Flying': 2, 'Dragon': 2},
    'Fighting': {'Normal': 2, 'Ice': 2, 'Rock': 2, 'Dark': 2, 'Steel': 2, 'Poison': 0.5, 'Bug': 0.5, 'Psychic': 0.5, 'Flying': 0.5, 'Fairy': 0.5, 'Ghost': 0},
    'Poison':   {'Grass': 2, 'Fairy': 2, 'Poison': 0.5, 'Ground': 0.5, 'Rock': 0.5, 'Ghost': 0.5, 'Steel': 0},
    'Ground':   {'Fire': 2, 'Electric': 2, 'Poison': 2, 'Rock': 2, 'Steel': 2, 'Grass': 0.5, 'Bug': 0.5, 'Flying': 0, 'Water': 0.5},
    'Flying':   {'Grass': 2, 'Fighting': 2, 'Bug': 2, 'Electric': 0.5, 'Rock': 0.5, 'Steel': 0.5},
    'Psychic':  {'Fighting': 2, 'Poison': 2, 'Psychic': 0.5, 'Steel': 0.5, 'Dark': 0},
    'Bug':      {'Grass': 2, 'Psychic': 2, 'Dark': 2, 'Fire': 0.5, 'Fighting': 0.5, 'Flying': 0.5, 'Ghost': 0.5, 'Steel': 0.5, 'Fairy': 0.5},
    'Rock':     {'Fire': 2, 'Ice': 2, 'Flying': 2, 'Bug': 2, 'Fighting': 0.5, 'Ground': 0.5, 'Steel': 0.5},
    'Ghost':    {'Psychic': 2, 'Ghost': 2, 'Normal': 0, 'Dark': 0.5},
    'Dragon':   {'Dragon': 2, 'Steel': 0.5, 'Fairy': 0},
    'Dark':     {'Psychic': 2, 'Ghost': 2, 'Fighting': 0.5, 'Dark': 0.5, 'Fairy': 0.5},
    'Steel':    {'Ice': 2, 'Rock': 2, 'Fairy': 2, 'Fire': 0.5, 'Water': 0.5, 'Electric': 0.5, 'Steel': 0.5},
    'Fairy':    {'Fighting': 2, 'Dragon': 2, 'Dark': 2, 'Fire': 0.5, 'Poison': 0.5, 'Steel': 0.5},
}

def get_effectiveness(move_type, defender_types):
    multiplier = 1.0
    chart = type_chart.get(move_type, {})
    for dtype in defender_types:
        multiplier *= chart.get(dtype, 1.0)
    return multiplier

def get_pokemon_types_from_web(page, pokemon_name):
    types = page.evaluate(f"""
        () => {{
            try {{
                const species = Dex.species.get('{pokemon_name}');
                return species ? species.types : null;
            }} catch(e) {{ return null; }}
        }}
    """)
    return types

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    page.goto("https://play.pokemonshowdown.com")

    last_calc_time = 0
    calc_interval = 1.0
    last_best = None

    while True:
        try:
            # --- Fast: check for button presses from Pico ---
            if ser.in_waiting:
                response = ser.readline().decode('utf-8').strip()
                if response.isdigit():
                    btn_index = int(response) - 1
                    all_moves = page.query_selector_all("button.movebutton")
                    if 0 <= btn_index < len(all_moves):
                        all_moves[btn_index].click()
                        print(f"Clicked move button {btn_index + 1}")

            # --- Slow: recalculate best move every second ---
            now = time.time()
            if now - last_calc_time < calc_interval:
                time.sleep(0.01)
                continue
            last_calc_time = now

            moves = page.query_selector_all("button.movebutton")
            if not moves:
                time.sleep(0.01)
                continue

            # Get the enemy name
            enemy_name = None
            try:
                enemy_statbar = page.query_selector("div.lstatbar strong")
                if enemy_statbar:
                    raw = enemy_statbar.inner_text().strip()
                    enemy_name = raw.split()[0]
            except Exception as e:
                print(f"Could not parse enemy name: {e}")

            # Look up the enemy's type
            enemy_types = []
            if enemy_name:
                fetched = get_pokemon_types_from_web(page, enemy_name)
                if fetched:
                    enemy_types = fetched
                else:
                    print(f"Unknown types for {enemy_name}")

            # Get your own pokemon name for STAB
            my_name = None
            try:
                my_statbar = page.query_selector("div.rstatbar strong")
                if my_statbar:
                    raw = my_statbar.inner_text().strip()
                    my_name = raw.split()[0]
            except Exception as e:
                print(f"Could not parse own name: {e}")

            my_types = []
            if my_name:
                fetched = get_pokemon_types_from_web(page, my_name)
                if fetched:
                    my_types = fetched

            # Get the user's moves from the html of the buttons
            move_data = []
            for i, move in enumerate(moves):
                target = move.get_attribute("data-target")
                if target == "self":
                    continue

                class_attr = move.get_attribute("class") or ""
                move_type = None
                for part in class_attr.split():
                    if part.startswith("type-"):
                        move_type = part.replace("type-", "").capitalize()
                        break

                if not move_type:
                    continue

                move_name = move.get_attribute("data-move") or move.inner_text().strip()
                stab = 1.5 if move_type in my_types else 1.0
                effectiveness = get_effectiveness(move_type, enemy_types) if enemy_types else 1.0
                effectiveness_stab = effectiveness * stab

                move_data.append({
                    'index': i,
                    'name': move_name,
                    'type': move_type,
                    'effectiveness': effectiveness,
                    'effectiveness_stab': effectiveness_stab,
                    'stab': stab > 1.0,
                })

            best = max(move_data, key=lambda m: m['effectiveness_stab']) if move_data else None

            # Only print when the best move changes
            if best and best['name'] != last_best:
                last_best = best['name']
                print(f"\nEnemy: {enemy_name} {enemy_types} | Me: {my_name} {my_types}")
                for m in move_data:
                    marker = " <-- BEST" if m == best else ""
                    stab_str = f" +STAB Boost = x{m['effectiveness_stab']}" if m['stab'] else ""
                    print(f"  [{m['index']}] {m['name']:20s} ({m['type']:10s}) x{m['effectiveness']}{stab_str}{marker}")

            if best:
                ser.write((str(best['index'] + 1) + '\n').encode('utf-8'))

        except Exception as e:
            continue