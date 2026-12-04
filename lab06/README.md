# Laborator 6 – Interacțiuni și recomandări în Recombee

Autor: Radu Balaceanu

Scriptul refolosește filmele din `../lab02/movies.csv` și baza de dezvoltare de la Lab 03. Coloana `id` din CSV este `itemId` în Recombee. Generatorul pregătește **104 vizualizări fictive**: câte 5 pentru 20 de utilizatori grupați după gen și 4 filme Harry Potter pentru `lab06_demo_user`.

Înainte de trimitere, scriptul verifică ID-urile în catalog. Trimite vizualizările lipsă prin `Batch` de cel mult 50, cu `AddDetailView(cascade_create=True)`, și verifică fiecare răspuns. Dacă rulezi din nou, perechile deja înregistrate sunt omise. Pentru demo, afișează până la 5 rezultate de la `RecommendItemsToUser`, cu ID, titlu și genuri.

## Rulare din rădăcina repository-ului

```powershell
python -m pip install -r .\lab06\requirements.txt
python .\lab06\recombee_interactions.py
$env:RECOMBEE_PRIVATE_TOKEN = [System.Net.NetworkCredential]::new("", (Read-Host "Tokenul privat Recombee (baza Lab 03)" -AsSecureString)).Password
python .\lab06\recombee_interactions.py --send
```

Prima rulare doar afișează planul local. Dacă ai deja Recombee SDK și pandas instalate în mediul virtual, poți sări peste instalare. Variabila se setează în același terminal și tokenul rămâne în afara repository-ului. Pentru a cere din nou recomandări fără a trimite vizualizări, folosește `--recommend-only`.

## Rezultate

API-ul a confirmat toate cele **104 vizualizări**, în loturi de 50, 50 și 4.
La rularea cu `--recommend-only`, API-ul a confirmat cele 4 vizualizări din istoricul lui `lab06_demo_user` și a returnat:

| # | Film | ID | Genuri |
|---|---|---|---|
| 1 | Hereafter | 44603 | Drama Fantasy |
| 2 | Kung Fu Hustle | 9470 | Action Comedy Crime Fantasy |
| 3 | Harry Potter and the Order of the Phoenix | 675 | Adventure Fantasy Family Mystery |
| 4 | Harry Potter and the Half-Blood Prince | 767 | Adventure Fantasy Family |
| 5 | Miss Potter | 13967 | Drama Family Romance |

Două dintre sugestii sunt alte filme din seria Harry Potter, pe lângă cele patru din istoricul demonstrativ.

Verificare în [Recombee Admin UI](https://admin.recombee.com/): pagina **KPI** afișează 104 vizualizări, iar în **Users** apar 21 de utilizatori. În **Users → lab06_demo_user → Interactions**, filtrul **Detail View** afișează cele patru filme cu ID-urile 671, 672, 673 și 674.
