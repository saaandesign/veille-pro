# Veille Pro

Application mobile de veille recrutement et de suivi de candidatures, avec le Daruma comme mascotte :
un œil est peint quand on formule le vœu, le second se peint à chaque étape de candidature et se
complète le jour où l'on signe.

## Ce que fait l'app

- **Offres** : la veille du jour, triée par % de match, avec la date de publication
  (récente, moyenne ou ancienne) et une fiche détaillée pour chaque offre.
- **Candidatures** : « J'ai postulé », puis Relancée, Entretien, Signé ou Refus.
  Ces informations restent uniquement sur le téléphone.
- **Prospection** : les candidatures spontanées. Une liste d'entreprises (studios IA, agences, sport, marques, studios freelance), classées « rêve », « bon match » ou « sûr », avec des étapes (À étudier, Prêt, Contacté, Relancé, Réponse, Rendez-vous, Pas maintenant), des rappels de relance à 5 et 12 jours et de recontact à 3 mois, un compteur de 5 contacts par semaine et les modèles de messages à copier. Les contacts (noms, e-mails, LinkedIn) restent uniquement sur le téléphone.
- **Tendances** : les compétences et outils les plus demandés, avec un conseil.

## Comment elle est faite

Une app web installable (PWA), sans outil de compilation :

| Fichier | Rôle |
| --- | --- |
| `index.html` | La structure des écrans et le dessin du Daruma |
| `styles.css` | La charte graphique (anthracite #262222, blanc cassé #fafaf9, rouge #e13232) |
| `app.js` | Le fonctionnement : afficher les offres, suivre les candidatures |
| `data/offres.json` | La veille du jour : c'est le seul fichier à mettre à jour chaque jour |
| `sw.js`, `manifest.webmanifest` | Ce qui permet d'installer l'app et de l'ouvrir hors ligne |
| `icons/` | L'icône Daruma de l'écran d'accueil |

## Mettre en ligne (une seule fois)

Dans GitHub : **Settings → Pages → Branch : `main` / `(root)` → Save**.
Au bout d'une minute, l'app est disponible à l'adresse `https://saaandesign.github.io/veille-pro/`.

## Installer sur le téléphone

- **iPhone (Safari)** : ouvrir l'adresse, bouton Partager, puis « Sur l'écran d'accueil ».
- **Android (Chrome)** : ouvrir l'adresse, menu ⋮, puis « Ajouter à l'écran d'accueil » ou « Installer l'application ».

## Format de `data/offres.json`

```json
{
  "miseAJour": "2026-11-11",
  "exemple": false,
  "offres": [
    {
      "id": "identifiant-unique",
      "titre": "Social Media Manager",
      "entreprise": "Nom de l'entreprise",
      "contrat": "CDI",
      "lieu": "Paris 10e",
      "teletravail": false,
      "publiee": "2026-11-09",
      "match": 92,
      "lien": "https://lien-vers-l-annonce",
      "pourquoi": "Pourquoi ce % de match",
      "missions": ["..."],
      "attendus": ["..."],
      "angle": "Comment se positionner"
    }
  ],
  "tendances": [{ "nom": "Suite Adobe", "pct": 68 }],
  "conseil": "Le conseil du jour",
  "derniereVeille": "2026-11-11T12:05:00+01:00",
  "sources": [
    { "nom": "HelloWork", "statut": "ok", "offres": 9, "motsCles": ["social media manager", "brand designer"] },
    { "nom": "Indeed", "statut": "bloque", "raison": "Le site refuse la lecture automatique." }
  ]
}
```

Champs facultatifs, pour une collecte automatique sans rédaction : `pourquoi`, `missions`, `attendus` et `angle` peuvent être vides ou absents. `source` (ex. « Adzuna »), `reperee` (date et heure ISO du premier repérage, affichée « repérée il y a 40 min »), `famille` (`motion-ia`, `motion`, `brand-video`, `social`) et `motsTrouves` (mots repérés dans l'annonce, qui expliquent la note quand `pourquoi` est vide). `communs` liste les compétences en commun avec le profil. Sans `publiee`, l'âge de l'offre se calcule depuis `reperee`.

Tri dans l'app : « À saisir » (par défaut) classe par match moins 3 points par jour d'ancienneté ; les offres de plus de 14 jours sont masquées, avec un bouton pour les afficher.

Mettre `"exemple": true` affiche « Offres d'exemple » en haut de la liste.

## Format de `data/candidatures.json`

Rempli par le fil « Rédiger mes lettres de motivation » quand une candidature est rédigée. L'app l'ajoute aux candidatures du téléphone sans jamais faire reculer une étape. Le dépôt est public : n'y mettre ni lettre ni donnée personnelle.

```json
{
  "candidatures": {
    "<id de l'offre>": { "etape": "Prête", "date": "2026-11-12", "postuler": "https://lien-de-candidature ou adresse@entreprise.fr" }
  }
}
```

Étapes : Prête, Envoyée, Relancée, Entretien, Signé, Refus. Une candidature « Prête » affiche un bouton « Postuler » (lien ou e-mail), puis « C'est envoyé ».

## Format de `data/prospects.json`

La liste des entreprises à prospecter. Le dépôt est public : uniquement des noms d'entreprises et des infos publiques, jamais le nom ni l'e-mail d'une personne.

```json
{
  "miseAJour": "2026-12-23",
  "familles": { "studio-ia": "Studios et maisons de production avec une activité IA" },
  "niveaux": { "reve": "Rêve", "bon": "Bon match", "sur": "Sûr" },
  "entreprises": [
    { "id": "kyma-production", "nom": "Kyma Production (Paris)", "famille": "studio-ia", "niveau": "sur",
      "signal": "Équipe de 5, 80 % vidéo IA", "aVerifier": "facultatif", "lien": "https://…" }
  ]
}
```

Garder le même `id` quand une entreprise est mise à jour : c'est lui qui relie l'entreprise au suivi enregistré sur le téléphone.
