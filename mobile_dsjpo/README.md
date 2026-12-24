# Application mobile DSJPO

Application Flutter de la boutique DSJPO — *De rien, je suis partie, j’ai osé.*
Elle affiche ce que renvoie l'API Django (`../backend`) et ne calcule jamais un montant :
prix, remises, frais de livraison, totaux et conversions viennent du serveur.

> **Mise en ligne (Render, Play Store) : voir [`docs/DEPLOIEMENT.md`](../docs/DEPLOIEMENT.md).**

## Lancer en développement

1. Démarrer l'API (voir `../backend/README.md`) : `python manage.py runserver`.
2. Lancer l'application :

```bash
flutter pub get
flutter run                       # émulateur Android : l'API est jointe sur http://10.0.2.2:8000
flutter run -d chrome             # web / bureau : http://127.0.0.1:8000
flutter run --dart-define=API_URL=https://api.exemple.cd/api/v1   # autre serveur
```

Le HTTP non chiffré n'est autorisé qu'en développement (Android : configuration `debug` ;
iOS : réseau local). En production, l'API doit être en HTTPS.

## Tests

```bash
flutter analyze
flutter test
```

`test/fixtures/` contient de **vraies réponses** de l'API : les tests vérifient que l'application
comprend exactement ce que le serveur envoie. Après un changement de l'API, recapturer ces fichiers
depuis le serveur de développement.

## Organisation

```
lib/
  core/          client API (jeton, renouvellement de session, monnaie, erreurs en français),
                 stockage chiffré des jetons, formatage des montants
  data/models/   modèles calqués sur les réponses de l'API
  data/repositories/  un dépôt par domaine : auth, catalogue, panier, livraison, commandes
  cubits/        état des écrans (flutter_bloc)
  ui/pages/      écrans ; ui/widgets/ composants réutilisables
  router.dart    navigation (go_router) : onglets Boutique / Panier / Compte
  app.dart       assemblage ; main.dart point d'entrée
```

## Parcours disponibles

- Accueil de marque au premier lancement, puis boutique : promotion en cours, univers, sélection,
  nouveautés.
- Catalogue par catégorie (sous-catégories), recherche, tri, filtre « disponibles », chargement
  progressif.
- Fiche produit : photos par couleur, choix couleur / taille (combinaisons épuisées grisées),
  prix barré en cas de promotion, ajout au panier (connexion demandée si besoin).
- Panier synchronisé avec le serveur : quantités, alertes de stock, sous-total.
- Commande : livraison à domicile (carnet d'adresses avec point de repère) ou retrait gratuit,
  paiement en CDF ou en USD, moyen de paiement, code promo, récapitulatif recalculé par le serveur.
- Suivi : statut, historique, paiement (lien, instructions, nouvel essai), annulation.
- Compte : connexion, inscription, adresses, réglages (monnaie d'affichage CDF / USD, thème).

## Identité visuelle

Bleu dominant, orange réservé à l'action principale et aux promotions, dégradé bleu→orange
utilisé uniquement sur la bannière de marque. Thèmes clair et sombre (`lib/utils/theme.dart`).
Le logo officiel remplacera le nom typographique (`ui/widgets/brand_wordmark.dart`).
