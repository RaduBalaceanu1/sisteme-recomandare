import argparse
import os
import random
import time
from pathlib import Path

import pandas as pd
from recombee_api_client.api_client import RecombeeClient, Region
from recombee_api_client.api_requests import (
    AddDetailView,
    Batch,
    ListItems,
    ListUserDetailViews,
    RecommendItemsToUser,
)
from recombee_api_client.exceptions import APIException


# Configurare credentiale Recombee
DB_NAME = "radu-balaceanu-lab-dev"
REGION = Region.EU_WEST

# Configurare dataset CSV (pentru a extrage ID-uri valide de item-uri)
PATH_DATASET = Path(__file__).resolve().parents[1] / "lab02" / "movies.csv"
COLOANA_ID = "id"  # Aceeasi coloana ID folosita la Lab 03

# Configurare generator utilizatori si interactiuni
NUMAR_UTILIZATORI = 20
INTERACTIUNI_PER_UTILIZATOR = 5
DEMO_USER_ID = "lab06_demo_user"
RANDOM_SEED = 6
DEMO_IDS = ("671", "672", "673", "674")
GENRES = ("Fantasy", "Action", "Comedy", "Drama")
BATCH_SIZE = 50


def load_item_ids():
    """Citeste ID-urile item-urilor din CSV, impreuna cu titlurile si genurile."""
    df = pd.read_csv(PATH_DATASET, dtype={COLOANA_ID: "string"})
    columns = [COLOANA_ID, "title", "genres"]
    if not set(columns).issubset(df.columns):
        raise ValueError(f"CSV-ul trebuie să conțină coloanele {', '.join(columns)}.")
    df = df[columns].fillna("")
    df[COLOANA_ID] = df[COLOANA_ID].str.strip()
    if df.empty or df[COLOANA_ID].eq("").any() or df[COLOANA_ID].duplicated().any():
        raise ValueError("CSV-ul este gol sau conține ID-uri lipsă ori duplicate.")
    return {
        item_id: (title, set(genres.split()))
        for item_id, title, genres in df.itertuples(index=False, name=None)
    }


def generate_interactions(movies):
    """Genereaza perechi (user_id, item_id), inclusiv pentru utilizatorul demo."""
    if not set(DEMO_IDS).issubset(movies):
        raise ValueError("Catalogul nu include toate cele patru filme pentru demonstrație.")
    rng = random.Random(RANDOM_SEED)
    users = [f"lab06_user_{number:03d}" for number in range(1, NUMAR_UTILIZATORI + 1)]
    interactions = []

    # Cateva vizualizari initiale pentru utilizatorul demonstrativ
    for item_id in DEMO_IDS:
        interactions.append((DEMO_USER_ID, item_id))

    # Generare interactiuni aleatorii pe utilizatori si item-uri existente
    pools = {}
    for genre in GENRES:
        candidates = sorted(item_id for item_id, (_, genres) in movies.items() if genre in genres)
        if len(candidates) < 20:
            raise ValueError(f"Prea puține filme din genul {genre} în catalog.")
        pools[genre] = rng.sample(candidates, 20)
    pools["Fantasy"] = sorted(set(pools["Fantasy"]) | set(DEMO_IDS))

    for index, user_id in enumerate(users):
        genre = GENRES[index % len(GENRES)]
        for item_id in rng.sample(pools[genre], INTERACTIUNI_PER_UTILIZATOR):
            interactions.append((user_id, item_id))
    return interactions


def catalog_ids(client):
    ids = set()
    offset = 0
    while True:
        page = client.send(ListItems(count=1000, offset=offset, return_properties=False))
        if not isinstance(page, list) or not all(isinstance(item, str) for item in page):
            raise RuntimeError("ListItems nu a returnat lista de ID-uri așteptată.")
        if not page:
            return ids
        if not (set(page) - ids):
            raise RuntimeError("Paginarea catalogului nu a avansat.")
        ids.update(page)
        offset += len(page)


def missing_views(client, views):
    results = client.send(Batch([ListUserDetailViews(user_id) for user_id in views]))
    if len(results) != len(views):
        raise RuntimeError("Răspuns incomplet la verificarea istoricului utilizatorilor.")
    interactions = []
    for (user_id, item_ids), result in zip(views.items(), results):
        if result["code"] == 200:
            existing = {str(event["itemId"]) for event in result["json"]}
        elif result["code"] == 404:
            existing = set()
        else:
            raise RuntimeError(f"Nu pot verifica istoricul {user_id}: {result}")
        interactions.extend((user_id, item_id) for item_id in item_ids if item_id not in existing)
    return interactions


def send_detail_views(client, interactions):
    """Trimite interactiunile AddDetailView catre Recombee in loturi (Batch)."""
    requests = []
    for user_id, item_id in interactions:
        # cascade_create=True creeaza automat utilizatorul daca nu exista deja
        requests.append(AddDetailView(user_id, item_id, cascade_create=True))

    confirmed = 0
    for start in range(0, len(requests), BATCH_SIZE):
        batch = requests[start:start + BATCH_SIZE]
        results = client.send(Batch(batch))
        if len(results) != len(batch):
            raise RuntimeError("Răspuns incomplet la trimiterea vizualizărilor.")
        errors = []
        for request, result in zip(batch, results):
            if 200 <= result["code"] < 300:
                confirmed += 1
            else:
                errors.append(f"{request.user_id}/{request.item_id}: {result}")
        print(f"Vizualizări noi confirmate: {confirmed}/{len(requests)}")
        if errors:
            raise RuntimeError(f"{len(errors)} vizualizări respinse. Prima eroare: {errors[0]}")


def get_recommendations_for_user(client, user_id, count=5, scenario=None):
    """Apeleaza RecommendItemsToUser pentru un utilizator si afiseaza rezultatele."""
    for attempt in range(4):
        history = client.send(ListUserDetailViews(user_id))
        missing = set(DEMO_IDS) - {str(event["itemId"]) for event in history} if user_id == DEMO_USER_ID else set()
        if not missing:
            break
        if attempt < 3:
            time.sleep(2)
    if missing:
        missing_ids = ", ".join(sorted(missing))
        raise RuntimeError(
            f"Istoricul lui {user_id} conține {len(history)} vizualizări; "
            f"lipsesc ID-urile {missing_ids}. Verifică istoricul în Recombee Admin UI."
        )
    print(f"Vizualizări în istoricul lui {user_id}: {len(history)}")
    params = {
        "user_id": user_id,
        "count": count,
        "return_properties": True,
        "included_properties": ["title", "genres"],
    }
    if scenario:
        params["scenario"] = scenario
    response = client.send(RecommendItemsToUser(**params))
    print(f"Recomandări pentru {user_id} (recommId: {response['recommId']}):")
    recommendations = response["recomms"]
    if not recommendations:
        raise RuntimeError("Recombee nu a returnat recomandări. Verifică baza și încearcă --recommend-only.")
    for rank, item in enumerate(recommendations, start=1):
        properties = item.get("values") or {}
        title = properties.get("title") or "(fără titlu)"
        genres = properties.get("genres") or "(fără genuri)"
        print(f"  {rank}. {title} | ID {item['id']} | {genres}")


def main():
    parser = argparse.ArgumentParser(description="Laboratorul 6: vizualizări și recomandări Recombee.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--send", action="store_true", help="Trimite vizualizările și cere recomandări.")
    mode.add_argument("--recommend-only", action="store_true", help="Cere recomandări fără vizualizări noi.")
    args = parser.parse_args()
    try:
        if not args.recommend_only:
            movies = load_item_ids()
            interactions = generate_interactions(movies)
            views = {}
            for user_id, item_id in interactions:
                views.setdefault(user_id, []).append(item_id)
            total = len(interactions)
            print(f"Plan: {len(views)} utilizatori, {total} vizualizări.")
            for item_id in views[DEMO_USER_ID]:
                print(f"  {DEMO_USER_ID} -> {item_id} | {movies[item_id][0]}")
            if not args.send:
                print("Verificare locală. Nu s-a trimis nimic la Recombee. Pentru trimitere: --send")
                return

        private_token = os.environ.get("RECOMBEE_PRIVATE_TOKEN", "").strip()
        if not private_token:
            raise ValueError("Setează RECOMBEE_PRIVATE_TOKEN în acest terminal.")
        client = RecombeeClient(DB_NAME, private_token, region=REGION)
        if args.send:
            available_ids = catalog_ids(client)
            selected = {item_id for item_ids in views.values() for item_id in item_ids}
            missing = selected - available_ids
            if missing:
                examples = ", ".join(sorted(missing)[:5])
                raise ValueError(f"Lipsesc {len(missing)} ID-uri în Recombee (ex.: {examples}). Verifică Lab 03.")
            print(f"Am verificat {len(selected)} ID-uri distincte în catalog.")
            interactions = missing_views(client, views)
            print(f"Vizualizări din plan deja înregistrate: {total - len(interactions)}/{total}")
            send_detail_views(client, interactions)

        # Testati recomandarile pentru utilizatorul demonstrativ (sau alt user_id)
        get_recommendations_for_user(client, DEMO_USER_ID, count=5)
    except (APIException, OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Eroare: {error}\n")


if __name__ == "__main__":
    main()
