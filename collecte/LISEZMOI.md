# Robot de collecte

Ce robot cherche les nouvelles offres tout seul et met à jour `data/offres.json`, que l'app affiche.
Il tourne sur GitHub, gratuitement, et n'utilise pas Claude : il ne consomme rien sur ton abonnement.

## Quand il tourne

- En semaine : toutes les heures, de 7 h à 21 h (heure de Paris).
- Le week-end : toutes les 3 heures.
- À la demande : onglet **Actions** du dépôt → **Collecte des offres** → **Run workflow**.

## Ce qu'il fait

1. Il lit les sources : les pages métier de Jobijoba en Île-de-France (motion designer, graphiste, monteur vidéo, directeur artistique…), les pages carrière des entreprises de ta liste et Arbeitnow. Adzuna s'ajoute si une clé est fournie.
2. Il garde les CDI, CDD et missions freelance à Paris, Rambouillet, Dourdan et 30 km autour, ou en télétravail complet, publiées il y a 14 jours ou moins. Il écarte les stages, alternances et postes hors sujet.
3. Il note chaque offre sur 100 :
   - intitulé motion ou IA : 55 points ; brand, graphisme ou vidéo : 40 ; social media avec vidéo : 20 ;
   - chaque outil reconnu (After Effects, Cavalry, Midjourney, Runway…) : +4, jusqu'à +20 ;
   - IA générative citée : +10 ; ta zone ou télétravail : +10 ; page carrière d'une entreprise : +5 ;
   - poste senior, lead ou direction : −10.
4. Il ajoute les nouvelles offres à l'app et retire celles de plus de 21 jours.
5. Il t'envoie une alerte (une « issue » GitHub qui te mentionne) pour chaque nouvelle offre notée 70 ou plus et publiée il y a 2 jours ou moins, 5 au maximum par passage.

## Le régler

Tout se règle dans [`reglages.json`](reglages.json), modifiable directement sur GitHub (icône crayon) :

- `cercle1`, `cercle2`, `cercle3` : les intitulés recherchés, du plus proche au plus large ;
- `outils` et `mots_ia` : ce qui fait monter la note ;
- `exclure_titre` et `exclure_entreprise` : ce qui élimine une offre ;
- `jobijoba_metiers` : les métiers dont le robot lit la page sur Jobijoba ;
- `entreprises` : la liste des pages carrière à surveiller. Le robot trouve seul l'outil de recrutement de chaque entreprise (Lever, Greenhouse, Ashby, Recruitee, SmartRecruiters, Workable). Celles où il ne trouve aucune offre sont listées dans l'app, à la source « Pages carrière non trouvées » (soit elles ne recrutent pas en ce moment, soit leur adresse est différente). On peut alors corriger `slug` (le nom de l'entreprise dans l'adresse de sa page carrière) ou retirer l'entreprise ;
- `alerte` : la note minimale et l'ancienneté maximale pour recevoir une alerte.

Les mots-clés envoyés depuis le profil de l'app sont aussi pris en compte.

Bon à savoir : les petits studios et agences de la liste de prospection spontanée (Barrage, Supermint, Gorille, Bengale…) ne publient pas leurs offres dans un outil lisible par un robot, et Welcome to the Jungle refuse la lecture automatique. Ils sont donc suivis par la prospection spontanée, et leurs annonces remontent quand même via Adzuna quand elles sont diffusées sur les sites d'emploi.

## La clé Adzuna (facultative)

Adzuna rassemble des milliers de sites d'emploi français. Sa clé est gratuite pour une recherche personnelle :

1. Crée un compte sur [developer.adzuna.com/signup](https://developer.adzuna.com/signup).
2. Dans ton tableau de bord Adzuna, copie l'**Application ID** et l'**Application Key**.
3. Sur GitHub, dans le dépôt : **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
   - Nom `ADZUNA_APP_ID`, valeur : ton Application ID.
   - Puis un second : nom `ADZUNA_APP_KEY`, valeur : ton Application Key.

Sans clé, le robot fonctionne quand même, sans Adzuna.

## Essayer sur ton ordinateur (facultatif)

```
python3 collecte/collecte.py --essai
```

Le mode essai affiche ce que le robot trouverait, sans rien écrire.
