import argparse
import csv
import gzip
import re
from collections import Counter
from math import log
from pathlib import Path

import numpy as np


STOP_WORDS = set(
    "a an and are as at be been but by for from had has have in into is it its "
    "of on or that the their them they this to was were which will with you your".split()
)
TOKEN_PATTERN = re.compile(r"[^\W\d_]+")
LAB_DIR = Path(__file__).resolve().parent


def tokenize(text):
    return Counter(
        word for word in TOKEN_PATTERN.findall(text.casefold())
        if len(word) > 1 and word not in STOP_WORDS
    )


def load_movies(path):
    movies = []
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        columns = {"id", "title", "overview"}
        if not columns.issubset(reader.fieldnames or []):
            raise ValueError("CSV-ul trebuie să conțină id, title și overview.")
        for row in reader:
            movie_id = (row["id"] or "").strip()
            title = (row["title"] or "").strip()
            if not movie_id or not title or movie_id in seen:
                raise ValueError(f"ID duplicat sau date de identificare lipsă: {movie_id!r}, {title!r}.")
            seen.add(movie_id)
            words = tokenize(row["overview"] or "")
            if words:
                movies.append((movie_id, title, words))
    if len(movies) < 2:
        raise ValueError("Sunt necesare cel puțin două filme, fiecare cu o descriere utilă.")
    return movies


def tfidf_vectors(documents):
    document_frequency = Counter(word for document in documents for word in document)
    vocabulary = {word: index for index, word in enumerate(sorted(document_frequency))}
    vectors = np.zeros((len(documents), len(vocabulary)), dtype=np.float32)
    for row_index, document in enumerate(documents):
        for word, frequency in document.items():
            idf = log((1 + len(documents)) / (1 + document_frequency[word])) + 1
            vectors[row_index, vocabulary[word]] = frequency * idf
    return vectors


def cosine_matrix(vectors):
    norms = np.array([np.linalg.norm(row) for row in vectors], dtype=vectors.dtype)
    vectors /= norms[:, None]
    scores = vectors @ vectors.T
    np.clip(scores, 0, 1, out=scores)
    np.fill_diagonal(scores, 1)
    return scores


def save_matrix(path, movies, scores):
    labels = [f"{movie_id} | {title}" for movie_id, title, _ in movies]
    path.parent.mkdir(parents=True, exist_ok=True)
    open_output = gzip.open if path.suffix.lower() == ".gz" else open
    with open_output(path, "wt", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["item"] + labels)
        for label, row in zip(labels, scores):
            writer.writerow([label] + [f"{score:.6f}" for score in row])


def show_neighbors(movies, scores, title):
    matching = [index for index, movie in enumerate(movies) if movie[1].casefold() == title.casefold()]
    if not matching:
        raise ValueError(f"Titlul {title!r} nu a fost găsit în catalog.")
    for target in matching:
        movie_id, movie_title, _ = movies[target]
        print(f"\nFilm de referință: {movie_title} (ID {movie_id})")
        ranked = sorted(
            (index for index in range(len(movies)) if index != target and scores[target, index] > 0),
            key=lambda index: (-scores[target, index], movies[index][1].casefold(), index),
        )
        if not ranked:
            print("Nu există alte titluri cu vocabular comun.")
        for index in ranked[:5]:
            other_id, other_title, _ = movies[index]
            print(f"  {scores[target, index]:.6f}  {other_title} (ID {other_id})")


def main():
    parser = argparse.ArgumentParser(description="Similaritatea cosinus între rezumatele filmelor.")
    parser.add_argument("--input", type=Path, default=LAB_DIR.parent / "lab02" / "movies.csv")
    parser.add_argument("--output", type=Path, default=LAB_DIR / "matrice_similaritate.csv.gz")
    parser.add_argument("--query", help="Titlu exact pentru afișarea a până la cinci vecini.")
    args = parser.parse_args()
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError("Fișierul pentru rezultate trebuie să fie diferit de dataset.")
        movies = load_movies(args.input)
        scores = cosine_matrix(tfidf_vectors([movie[2] for movie in movies]))
        if args.query:
            show_neighbors(movies, scores, args.query)
        save_matrix(args.output, movies, scores)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Eroare: {error}\n")
    print(f"Filme analizate: {len(movies)}. Matrice: {scores.shape[0]} × {scores.shape[1]}.")
    print(f"Rezultat: {args.output}")


if __name__ == "__main__":
    main()
