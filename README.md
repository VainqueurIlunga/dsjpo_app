# DSJPO

Boutique de mode et d'accessoires — *De rien, je suis partie, j’ai osé.*

| Dossier | Contenu |
|---|---|
| [`backend/`](backend/README.md) | API Django (seule source de vérité : prix, stocks, commandes, paiements), tableau de bord d'administration et site web, dont la vitrine 3D |
| [`mobile_dsjpo/`](mobile_dsjpo/README.md) | Application Flutter (Android) reliée à l'API |
| [`docs/DEPLOIEMENT.md`](docs/DEPLOIEMENT.md) | Mise en ligne : Render, Cloudflare R2, e-mails, Google Play |
| [`render.yaml`](render.yaml) | Description des services Render (web, base PostgreSQL, tâche planifiée) |

## Démarrer en local

1. Le serveur : voir [`backend/README.md`](backend/README.md) (`.env` à créer depuis `.env.example`).
2. L'application : voir [`mobile_dsjpo/README.md`](mobile_dsjpo/README.md).

## Tests

```bash
cd backend && .venv/bin/python -m pytest
cd mobile_dsjpo && flutter test
```

## À ne jamais versionner

Le fichier `backend/.env`, la clé de signature Android (`key.properties`, `*.jks`) et les photos
ajoutées dans l'administration (`media/`). Ils sont exclus par les fichiers `.gitignore`.
