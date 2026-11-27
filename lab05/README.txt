Laborator 05 - Recomandări content-based cu cosine similarity
Autor: Radu Balaceanu

Scriptul citește ../lab02/movies.csv și compară rezumatele din coloana
overview folosind TF-IDF și similitudinea cosinus.
Sursă: https://www.kaggle.com/datasets/abdallahwagih/movies

Rulare din folderul lab05
  python -m pip install -r requirements.txt
  python cosine_similarity.py --query "Harry Potter and the Chamber of Secrets"

Rezultate
Scriptul exclude 4 filme fără rezumat și salvează matricea de
4.799 × 4.799 de scoruri în matrice_similaritate.csv.gz.

Exemplu: Harry Potter and the Chamber of Secrets (ID 672) și
Harry Potter and the Prisoner of Azkaban (ID 673) au scorul 0,330800.
Ambele rezumate îi menționează pe Harry, Ron și Hermione și revenirea
la Hogwarts. Filmul 673 apare primul în lista de sugestii pentru 672.
