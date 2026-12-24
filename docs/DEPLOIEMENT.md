# Mise en ligne de DSJPO

Site + API sur **Render**, fichiers sur **Cloudflare R2** (compatible S3), application sur le
**Google Play Store**. Tout ce qui est technique est prêt ; ce guide liste les étapes et ce que
DSJPO doit fournir.

---

## 1. Stockage des fichiers — Cloudflare R2

Le disque d'un serveur Render est **effacé à chaque déploiement** : les photos produits et les
captures de paiement doivent être stockées ailleurs. Le serveur refuse de démarrer sans stockage
durable (pour ne jamais perdre de fichiers en silence).

1. Créer un compte Cloudflare › **R2** › créer **deux** buckets :
   - `dsjpo-media` : photos produits et catégories, **accès public** (Settings › Public access,
     ou un domaine personnalisé du type `images.dsjpo.cd`) ;
   - `dsjpo-private` : captures de paiement, **jamais public**.
2. R2 › *Manage API tokens* › créer un jeton « Object Read & Write » limité à ces deux buckets.
3. Noter : identifiant de compte, *Access Key ID*, *Secret Access Key*, adresse publique de `dsjpo-media`.

Alternative sans R2 : disque persistant Render monté par exemple sur `/var/data`, avec
`MEDIA_ROOT=/var/data/media`, `PRIVATE_MEDIA_ROOT=/var/data/private` et `SERVE_MEDIA=True`
(un seul serveur possible, sauvegardes à prévoir).

## 2. E-mails (« mot de passe oublié »)

Un service d'envoi SMTP est obligatoire en production (ex. Brevo, Mailgun, Amazon SES) :
`EMAIL_URL=smtp+tls://identifiant:motdepasse@smtp-relay.brevo.com:587`.
Déclarer et vérifier le domaine d'envoi (SPF / DKIM) chez le prestataire, sinon les e-mails
finissent dans les indésirables.

## 3. Render

1. Mettre le projet sur GitHub (dépôt **privé**).
2. Render › **New › Blueprint** › choisir le dépôt : `render.yaml` crée le site (`dsjpo`), la base
   PostgreSQL (`dsjpo-db`) et la tâche planifiée (`dsjpo-expire-orders`, toutes les 5 min).
   L'offre gratuite ne convient pas : le site s'endort après 15 min et la base gratuite est
   supprimée au bout de 30 jours.
3. Renseigner les secrets demandés :

| Variable | Valeur |
|---|---|
| `ADMIN_URL` | adresse de l'administration, peu devinable, ex. `gestion-7f3k/` |
| `AWS_STORAGE_BUCKET_NAME` | `dsjpo-media` |
| `PRIVATE_STORAGE_BUCKET_NAME` | `dsjpo-private` |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | jeton R2 |
| `AWS_S3_ENDPOINT_URL` | `https://<identifiant-compte>.r2.cloudflarestorage.com` |
| `AWS_S3_CUSTOM_DOMAIN` | domaine public de `dsjpo-media` (sans `https://`) |
| `EMAIL_URL` | voir §2 |
| `DJANGO_ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` | seulement avec un domaine personnalisé : `dsjpo.cd,www.dsjpo.cd` / `https://dsjpo.cd,https://www.dsjpo.cd` |

4. Après le premier déploiement (Render › dsjpo › *Shell*) :
   ```bash
   python manage.py createsuperuser
   ```
   Puis, dans l'administration : taux de change USD, catégories, produits et **vraies photos**,
   tailles et couleurs, zones de livraison et frais réels, point de retrait, **vrais numéros
   Mobile Money**. Ne **pas** lancer `seed_demo` ni `seed_demo_catalog` en production.
5. Domaine personnalisé (facultatif) : Render › Settings › Custom domains, puis mettre à jour
   `DJANGO_ALLOWED_HOSTS` et `CSRF_TRUSTED_ORIGINS`.
6. Vérifier : `https://<site>/api/health/` répond `{"status": "ok"}`, puis passer une commande test.

Sauvegardes : la base payante Render est sauvegardée automatiquement ; exporter aussi
régulièrement (`pg_dump`) et activer le versionnage des buckets R2 si possible.

## 4. Application Android

### 4.1 Clé de signature (une seule fois — à conserver précieusement)

La clé « upload » signe chaque version envoyée au Play Store. **La perdre empêche de publier les
mises à jour** (une procédure de réinitialisation existe mais prend du temps). La garder hors du
projet, sauvegardée en deux endroits, avec ses mots de passe dans un gestionnaire de mots de passe.

```bash
keytool -genkeypair -v -keystore ~/cles/dsjpo-upload.jks -storetype PKCS12 \
  -keyalg RSA -keysize 2048 -validity 10000 -alias upload
```

Créer `mobile_dsjpo/android/key.properties` (déjà ignoré par git) :

```properties
storePassword=<mot de passe du fichier>
keyPassword=<mot de passe de la clé>
keyAlias=upload
storeFile=/home/<vous>/cles/dsjpo-upload.jks
```

Sans ce fichier, la construction de la version Play Store s'arrête volontairement.

### 4.2 Construire le paquet

```bash
cd mobile_dsjpo
flutter build appbundle --release --dart-define=API_URL=https://<site>/api/v1
# → build/app/outputs/bundle/release/app-release.aab
```

L'application refuse de démarrer si `API_URL` manque ou n'est pas en HTTPS. Avant chaque nouvelle
version, augmenter `version:` dans `pubspec.yaml` (ex. `1.0.1+2` : le nombre après « + » doit
toujours augmenter).

### 4.3 Play Console

- Compte développeur (25 $, une fois). **Compte personnel récent** : test fermé obligatoire avec
  au moins **12 testeurs pendant 14 jours** avant la production. **Compte organisation** : dispensé,
  mais demande les documents officiels de l'entreprise.
- Identifiant de l'application : `cd.dsjpo.app` (**définitif après le premier envoi** — c'est le
  moment de le changer si besoin, dans `android/app/build.gradle.kts`).
- Activer *Play App Signing* (proposé à la première version).
- Fiche : icône `docs/store/icone-play-store-512.png`, bannière
  `docs/store/banniere-play-store-1024x500.png` (**provisoires**, à refaire avec le logo officiel),
  au moins 2 captures d'écran de téléphone, description courte et longue.
- Politique de confidentialité : `https://<site>/confidentialite/`.
- Suppression de compte (exigée) : dans l'application (Compte › Supprimer mon compte) et sur le
  web : `https://<site>/suppression-du-compte/`.
- Pas de publicité ; public cible adulte ; remplir le questionnaire de classification.

### 4.4 Formulaire « Sécurité des données » (ce que fait réellement l'application)

| Donnée | Collectée | Obligatoire | Usage |
|---|---|---|---|
| Nom, e-mail | oui | oui | compte, commandes |
| Téléphone | oui | non (oui pour le retrait sans téléphone au profil) | livraison |
| Adresse postale | oui | pour la livraison à domicile | livraison |
| Position précise | oui | **non** (sur action de l'utilisateur, jamais en arrière-plan) | livraison |
| Photos | oui | non (capture d'un paiement Mobile Money) | vérification du paiement |
| Historique d'achats | oui | oui | commandes, comptabilité |
| Identifiants appareil, contacts, publicité | non | — | — |

Données chiffrées en transit : **oui** (HTTPS). Partage avec des tiers à des fins propres : **non**
(seulement des sous-traitants techniques : hébergement, stockage, e-mails). Suppression à la
demande : **oui**.

---

## 5. À fournir par DSJPO avant la mise en ligne

- [ ] Logo officiel (vectoriel) → icône, écran de démarrage, bannière, site
- [ ] Vraies photos des produits (les photos de démonstration Unsplash ne doivent pas être publiées)
- [ ] Vrais numéros Mobile Money et nom des comptes
- [ ] Adresse de la boutique (point de retrait) et horaires
- [ ] Communes desservies et frais de livraison réels
- [ ] Textes juridiques complétés et validés (CGV, confidentialité, mentions légales : RCCM,
      Id. Nat., NIF, adresse, contact, durées de conservation, politique de retour)
- [ ] Adresse e-mail de contact et service d'envoi d'e-mails
- [ ] Nom de domaine (facultatif, conseillé)
- [ ] Comptes : GitHub, Render, Cloudflare, Google Play Console
