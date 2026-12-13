
## Agenda de la semaine

L'onglet **Semaine** affiche, heure par heure, les rendez-vous et notes datées de MatNot
et les cours de l'emploi du temps de l'école.

- Cours : régler sur Vercel la variable `COURS_ICS_URL` = adresse du flux iCalendar
  (.ics) exporté par le site d'emploi du temps. Le serveur la lit (cache 15 min) ; les
  cours ne sont jamais copiés dans Supabase. Sans elle, l'onglet le signale.
- Route : `GET /cours?debut=AAAA-MM-JJ&jours=7` (protégée par X-API-Key).

## Modifier la page

La page est embarquée dans `api/index.py` (pour être sûre d'être déployée avec la
fonction). On modifie `page/index.html`, puis :

    python outils/embarquer_page.py

## Tests

    pip install pytest httpx
    python -m pytest -q
