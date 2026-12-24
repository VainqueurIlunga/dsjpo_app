# Backend DSJPO

API centrale (Django + Django REST Framework + PostgreSQL). **Seule source de vérité** pour les
prix, stocks, commandes, réductions et paiements : l'application Flutter et le site web affichent
ce que l'API renvoie et ne calculent jamais un montant eux-mêmes.

> **Mise en ligne (Render, Play Store) : voir [`docs/DEPLOIEMENT.md`](../docs/DEPLOIEMENT.md).**

## Démarrer en local

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
cp .env.example .env                 # puis changer DJANGO_SECRET_KEY
docker compose up -d --wait db       # PostgreSQL sur le port 5433 (projet Docker « dsjpo »)
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py seed_demo # catalogue de démonstration (facultatif)
.venv/bin/python manage.py seed_demo_catalog  # 19 produits avec photos, promo, code OSEZ10 (facultatif)
.venv/bin/python manage.py seed_vitrine        # casquettes, t-shirts, sweat DSJPO détourés pour la vitrine 3D (facultatif)
.venv/bin/python manage.py runserver
```

- Documentation interactive : http://127.0.0.1:8000/api/docs/ (ReDoc : `/api/redoc/`)
- Fichier OpenAPI pour générer les clients Flutter / web : [`docs/openapi.yaml`](docs/openapi.yaml)
- Administration : http://127.0.0.1:8000/admin/
- Depuis l'émulateur Android : `http://10.0.2.2:8000`

Les photos de démonstration (`demo_assets/`, Unsplash, voir `demo_assets/CREDITS.md`) sont à
remplacer par les vraies photos DSJPO avant la mise en ligne.

## Tests

```bash
.venv/bin/pytest                     # ajouter --create-db après un changement de modèle
.venv/bin/python manage.py spectacular --file docs/openapi.yaml   # après un changement d'API
```

Un test échoue si `docs/openapi.yaml` n'est plus à jour.

## Site web (boutique)

http://127.0.0.1:8000/ — pages rendues par Django (`apps/storefront/`), rapides et bien
référencées, adaptées au mobile, aux couleurs DSJPO (Montserrat, bleu, orange).

- Accueil (vitrine, univers, sélection, nouveautés), catalogue par univers / sous-catégorie avec
  recherche, filtres taille / couleur / disponibilité et tri, fiche produit (galerie, choix couleur et
  taille, combinaisons épuisées barrées), panier, commande (domicile ou retrait, CDF ou USD, moyen de
  paiement, code promo, total recalculé par le serveur), compte (commandes, suivi, annulation,
  nouvel essai de paiement, adresses), connexion et inscription.
- **Aucune règle commerciale propre au site** : il utilise les mêmes services et les mêmes
  sérialiseurs que l'API (`apps/catalog/queries.py`, `apps/cart/services.cart_summary`,
  `apps/orders/services`, `apps/payments/services`, `apps/shipping/services`). Un test vérifie que
  le site et l'API affichent les mêmes prix, en CDF comme en USD.
- La monnaie d'affichage est mémorisée dans la session (CDF par défaut).
- **La vitrine 3D** (`/vitrine/`, et l'écran « La vitrine » de l'app) : les looks (silhouettes),
  le portant (vêtements suspendus qui font un demi-tour) et les pièces en apesanteur, avec ajout
  au panier sans quitter la page. Mêmes données que `GET /api/v1/catalog/showcase/`.
  Pour y placer une pièce, dans l'administration : choisir sa « présentation 3D » (portant ou
  apesanteur) et ajouter une image de type « Détourée — face » par coloris (PNG sur fond
  transparent, ~1100 px). Une image « Détourée — dos » permet le tour complet ; sans elle, la pièce
  se balance de trois quarts. Les looks se gèrent dans Catalogue › Looks.

## Administration (tableau de bord DSJPO)

http://127.0.0.1:8000/admin/ — aux couleurs DSJPO, en clair ou en sombre (bouton en haut à droite).

- **Tableau de bord** : encaissé aujourd'hui et ce mois-ci, panier moyen, ventes des 14 derniers
  jours, commandes à traiter (à préparer, en livraison, espèces à encaisser, remboursements…),
  dernières commandes, meilleures ventes sur 30 jours, articles à réapprovisionner. Chaque membre
  ne voit que les chiffres que son rôle autorise.
- **Commandes** : badges de statut, filtre « à traiter », boutons de statut sur la fiche (selon les
  étapes autorisées), bon de livraison imprimable (avec le montant en espèces à encaisser),
  export CSV pour Excel, marquage des remboursements.
- **Catalogue et stock** : miniatures, prix formatés, badges de stock, filtre rupture / stock bas
  (seuil `LOW_STOCK_THRESHOLD`, 3 par défaut), lien « + stock » qui ouvre une réception pré-remplie.
- **Clients** : rôle, nombre de commandes (lien vers la liste), total payé, filtre clients / équipe.

### Rôles de l'équipe

```bash
.venv/bin/python manage.py setup_roles   # à relancer après chaque mise à jour (sans risque)
```

| Rôle | Peut |
|---|---|
| Gérant | Tout gérer : catalogue, stock, commandes, paiements, promotions, livraisons, taux de change ; voir les clients |
| Préparation des commandes | Voir et faire avancer les commandes, imprimer les bons, enregistrer des réceptions de stock |
| Catalogue et promotions | Gérer catégories, produits, tailles, couleurs, photos, promotions et codes promo ; réceptions de stock |
| Comptabilité | Consulter commandes et paiements, confirmer les encaissements en espèces, marquer les remboursements, saisir le taux de change, exporter |

Pour ajouter un membre : *Comptes › Utilisateurs › Ajouter*, cocher **Statut équipe** et choisir son
rôle. Seul un super-administrateur gère les comptes de l'équipe : aucun rôle ne peut modifier un
utilisateur (sinon il pourrait s'attribuer tous les droits).

## Tâches planifiées (production)

| Commande | Fréquence | Rôle |
|---|---|---|
| `python manage.py expire_orders` | toutes les 5 min | Annule les commandes non payées après `ORDER_PAYMENT_TIMEOUT_MINUTES` (60 par défaut) et remet le stock en vente |

## Organisation

```
config/settings/   base.py (commun) · dev.py · test.py · prod.py
apps/core/         briques communes, /api/health/, seed_demo
apps/accounts/     utilisateurs (connexion par e-mail), authentification JWT
apps/currency/     taux de change USD → CDF (historisé), conversion côté serveur
apps/catalog/      catégories (3 niveaux), tailles, couleurs, produits, images, variantes, calcul des prix
apps/inventory/    mouvements de stock (journal immuable, verrouillage)
apps/cart/         panier
apps/shipping/     zones de livraison, points de retrait, carnet d'adresses
apps/orders/       commandes, statuts, historique
apps/payments/     paiements : architecture par prestataires, webhooks
apps/promotions/   promotions catalogue (prix barrés) et codes promo
```

## Règles métier

- **Monnaie** : tous les prix sont saisis et stockés en **CDF**. `?currency=USD` affiche les montants
  convertis avec le taux en vigueur (saisi dans l'administration, jamais modifié : on en ajoute un
  nouveau). Le client paie en CDF ou en USD ; la commande fige le taux et le montant à payer.
- **Prix** : un seul module (`apps/catalog/pricing.py`) calcule le prix de vente d'une variante pour
  le catalogue, le panier et la commande. Promotion catalogue : la meilleure remise s'applique, sans
  cumul, arrondie au franc. Les filtres et le tri par prix du catalogue utilisent le prix normal.
- **Stock** : il ne change que par des mouvements de stock (réception, vente, annulation, retour,
  ajustement), jamais à la main. La commande verrouille les variantes : la dernière pièce ne peut pas
  être vendue deux fois (testé avec deux achats simultanés).
- **Commande** : créée à partir du panier en une seule transaction (vérification du stock, prix,
  frais de livraison, code promo, conversion, décompte du stock, paiement). Les montants et l'adresse
  sont copiés dans la commande : un changement de prix ou d'adresse ne la modifie plus.
- **Statuts** : En attente de paiement → Confirmée → En préparation → En cours de livraison / Prête
  au retrait → Livrée ; Annulée possible jusqu'à la livraison (le stock revient). Le client peut
  annuler tant que la commande n'est ni payée ni en préparation. Une commande payée puis annulée
  passe en « Remboursement à effectuer ».
- **Paiements** : chaque prestataire est un adaptateur (`apps/payments/providers/`). Activés :
  espèces à la livraison ou au retrait (commande confirmée tout de suite, encaissement confirmé par
  l'équipe dans l'administration) et, en développement uniquement, `sandbox` (faux paiement en ligne
  avec notification signée). Une notification n'est acceptée que signée, pour le bon montant et la
  bonne monnaie, et une seule fois. Le sandbox est refusé au démarrage en production.
  Flutterwave et Pesapal : phase 5.
- **Mobile Money avec capture** (solution d'attente, sans prestataire agréé) : le client envoie le
  montant sur un numéro DSJPO (*Paiements › Numéros Mobile Money DSJPO*), puis la capture et la
  référence de transaction. L'équipe vérifie dans *Paiements › Preuves de paiement* (alerte sur le
  tableau de bord) et accepte (commande payée et confirmée) ou refuse avec un motif (le client peut
  renvoyer). Délai : `MANUAL_PAYMENT_TIMEOUT_MINUTES` (24 h) ; la commande n'expire pas pendant la
  vérification ; une même référence ne sert qu'une fois. Les captures sont stockées hors du dossier
  public (`PRIVATE_MEDIA_ROOT`) et ne sont visibles que par l'équipe autorisée (rôle Comptabilité ou
  Gérant). **Les numéros fournis par `seed_demo_catalog` sont fictifs.**
- **Ville et localisation** : DSJPO est à **Lubumbashi** (`SHOP_CITY`, fuseau `Africa/Lubumbashi`,
  zones = communes de Lubumbashi). Une adresse peut porter une **position GPS** facultative (position
  actuelle du téléphone ou repère sur la carte OpenStreetMap) ; elle est copiée dans la commande.
  L'équipe a un lien « Ouvrir dans Google Maps » et le bon de livraison porte un **QR code** d'itinéraire.
- **Codes promo** : pourcentage (plafonnable) ou montant fixe, sur le sous-total hors livraison,
  avec minimum d'achat, période, limite globale et par client. Une commande annulée libère l'usage.

Simuler un paiement en développement : `python manage.py simulate_payment PAY-… succeeded`.

## Routes — `/api/v1/`

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| POST | `auth/register/` | public | Créer un compte client (renvoie les jetons) |
| POST | `auth/token/` · `auth/token/refresh/` · `auth/logout/` | public | Connexion, renouvellement, déconnexion |
| GET / PATCH | `auth/me/` | client | Profil |
| POST | `auth/me/password/` | client | Changer de mot de passe (déconnecte les autres appareils) |
| GET | `catalog/categories/` · `catalog/categories/<slug>/` | public | Arbre, détail + fil d'Ariane |
| POST / PATCH / DELETE | `catalog/categories/…` | équipe | Gérer les catégories |
| GET | `catalog/products/` | public | Recherche : `category`, `q`, `size`, `color`, `min_price`, `max_price`, `in_stock`, `featured`, `ordering` (`newest`, `price`, `-price`, `name`) |
| GET | `catalog/products/<slug>/` | public | Fiche produit : images, tailles, variantes, prix, disponibilité |
| GET | `catalog/sizes/` · `catalog/colors/` | public | Valeurs des filtres |
| GET | `currency/rate/` | public | Taux USD → CDF en vigueur |
| GET / DELETE | `cart/` | client | Voir / vider le panier |
| POST | `cart/items/` | client | Ajouter un article |
| PATCH / DELETE | `cart/items/<id>/` | client | Changer la quantité / retirer |
| POST | `cart/merge/` | client | Fusionner le panier invité après connexion |
| GET | `shipping/zones/` · `shipping/pickup-points/` | public | Zones et frais, points de retrait |
| CRUD | `shipping/addresses/` | client | Carnet d'adresses |
| POST | `orders/preview/` | client | Devis exact avant de commander |
| POST | `orders/` | client | Commander (+ lancer le paiement) |
| GET | `orders/` · `orders/<reference>/` | client | Mes commandes, suivi |
| POST | `orders/<reference>/pay/` | client | Payer ou réessayer |
| POST | `orders/<reference>/cancel/` | client | Annuler |
| GET | `payments/methods/` | public | Moyens de paiement (filtrable par `currency`) |
| POST | `payments/webhooks/<prestataire>/` | prestataire | Notification de paiement |
| GET | `promotions/` | public | Promotions en cours |
| POST | `promotions/coupons/check/` | client | Vérifier un code promo sur le panier |

Tous les prix acceptent `?currency=USD`. Connexion, inscription, changement de mot de passe et
vérification de codes promo sont limités à 10 requêtes/minute.
