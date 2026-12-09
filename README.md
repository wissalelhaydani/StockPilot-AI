# StockPilot AI

**Intelligent Inventory & Demand Forecasting**

## 1. Présentation du projet

StockPilot AI est une application web intelligente de gestion des stocks multi-entrepôts, intégrant des fonctionnalités d'analyse décisionnelle, de prévision de la demande et de recommandation de réapprovisionnement.

Ce projet est réalisé dans le cadre du module Software Engineering and DevOps à l'École Nationale des Sciences Appliquées de Fès.

**Réalisé par :** Wissal El Haydani et Aya Jabbour  
**Encadré par :** Mme Insaf Bellamine  
**Filière :** Génie Logiciel et Intelligence Artificielle (ILIA)  
**Année universitaire :** 2026–2027

## 2. Objectifs

- Concevoir une application web multi-conteneurs.
- Développer une API REST avec Flask.
- Assurer la communication entre les services Docker.
- Garantir la persistance des données MySQL.
- Automatiser le déploiement avec Docker Compose.
- Intégrer le Machine Learning pour anticiper la demande.

## 3. Technologies utilisées

| Composant | Technologie |
|---|---|
| Frontend | HTML5, CSS3, JavaScript, Chart.js |
| Serveur web | Nginx |
| Backend | Python 3.12, Flask, Gunicorn |
| Base de données | MySQL 8.0 |
| ORM | SQLAlchemy |
| Authentification | JWT, RBAC |
| Machine Learning | Scikit-learn, Pandas, NumPy, Joblib |
| Conteneurisation | Docker, Docker Compose |
| Tests | Pytest |

## 4. Architecture

L'application repose sur trois conteneurs :

- **stockpilot-frontend** : interface utilisateur et reverse proxy Nginx.
- **stockpilot-backend** : API REST, logique métier et modèles ML.
- **stockpilot-db** : stockage des données dans MySQL.

Les services communiquent via le réseau Docker `stockpilot-network`, de type bridge.

Le volume `mysql-data`, monté sur `/var/lib/mysql`, permet de conserver les données indépendamment du cycle de vie des conteneurs.

Seul le frontend publie un port sur la machine hôte : `8080:80`.

## 5. Structure du projet

```text
StockPilot-AI/
├── backend/
│   ├── app/
│   ├── ml/
│   │   └── artifacts/
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── pages/
│   └── Dockerfile
├── database/
│   ├── init.sql
│   └── seed.sql
├── data/
│   ├── raw/
│   ├── processed/
│   └── generate_demo_data.py
├── docs/
├── scripts/
├── .env.example
├── .gitignore
├── compose.yaml
└── README.md
```

## 6. Prérequis

- Docker Desktop
- Docker Compose
- Python 3.12 pour la génération des données, l'entraînement ML et les tests locaux
- Port 8080 disponible

## 7. Installation et configuration

Depuis la racine du projet, sous PowerShell :

```powershell
Copy-Item .env.example .env
```

Adapter les variables d'environnement si nécessaire. Les secrets de développement doivent être remplacés avant toute utilisation en production.

Si les données et les artefacts ML ne sont pas fournis, préparer l'environnement Python :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

Générer les données synthétiques :

```powershell
python data\generate_demo_data.py
```

Entraîner les modèles :

```powershell
python backend\ml\run_training.py
```

## 8. Déploiement Docker

Vérifier la configuration :

```powershell
docker compose config --quiet
```

Construire les images et démarrer les services :

```powershell
docker compose up -d --build
```

Vérifier les conteneurs :

```powershell
docker compose ps
```

Les trois services doivent atteindre l'état `healthy`.

## 9. Accès à l'application

URL : http://localhost:8080

La page de connexion propose quatre comptes de démonstration :

- Admin
- Stock Manager
- Analyst
- Viewer

Ces comptes permettent de découvrir les fonctionnalités selon différents rôles.

## 10. Fonctionnalités principales

- Authentification et contrôle des accès.
- Gestion CRUD des produits.
- Gestion des fournisseurs et entrepôts.
- Gestion des mouvements de stock.
- Gestion des commandes fournisseurs.
- Dashboard décisionnel.
- Alertes de rupture de stock.
- Prévision de la demande.
- Recommandations de réapprovisionnement.
- Rapports et analyses.

## 11. Données de démonstration

Les données utilisées sont synthétiques et générées automatiquement.

| Indicateur | Valeur initiale |
|---|---:|
| Produits | 160 |
| Fournisseurs | 18 |
| Entrepôts | 3 |
| Mouvements de stock | 156 587 |
| Taille du fichier seed.sql | 20,50 Mio |

## 12. Machine Learning

Le pipeline compare quatre approches de prévision :

- Seasonal Naive, Lag 7.
- Moving Average, 14 jours.
- Random Forest Regressor.
- Gradient Boosting Regressor.

Le découpage chronologique comprend 70 % pour l'entraînement, 15 % pour la validation et 15 % pour le test.

Les modèles sont comparés à l'aide des métriques MAE, RMSE, WAPE et R². La sélection repose sur la MAE de validation.

Les artefacts sont enregistrés dans `backend/ml/artifacts/` :

- `demand_model.joblib`
- `model_metadata.json`

Les résultats concernent un dataset synthétique et ne constituent pas une validation sur des données industrielles réelles.

## 13. Tests automatisés

Depuis la racine du projet :

```powershell
cd backend
python -m pytest tests -v
cd ..
```

Lors de la campagne de tests réalisée :

- 26 tests exécutés.
- 24 tests réussis.
- 2 tests échoués.
- Couverture globale : 73 %.

Les deux échecs concernent la sérialisation JSON des réponses d'erreur lors de la validation de données invalides.

## 14. Administration Docker

Consulter les images :

```powershell
docker images
```

Consulter les logs :

```powershell
docker compose logs
docker compose logs backend
docker compose logs db
```

Inspecter le réseau :

```powershell
docker network ls
docker network inspect stockpilot-network
```

Inspecter le volume :

```powershell
docker volume ls
docker volume inspect mysql-data
```

Accéder à MySQL avec les identifiants de développement configurés :

```powershell
docker compose exec db mysql -u stockpilot_app -p stockpilot_db
```

## 15. Persistance des données

Arrêter et supprimer les conteneurs sans supprimer le volume :

```powershell
docker compose down
```

Vérifier la conservation du volume :

```powershell
docker volume ls
```

Redémarrer les services :

```powershell
docker compose up -d
```

Le volume MySQL est réutilisé lors du redémarrage.

## 16. Suppression complète

Attention : la commande suivante supprime les conteneurs, le réseau du projet et le volume MySQL associé.

```powershell
docker compose down -v
```

Les données ajoutées ou modifiées après l'initialisation seront perdues en l'absence de sauvegarde.

## 17. Conclusion

StockPilot AI illustre la conception et le déploiement d'une application web multi-conteneurs associant développement logiciel, gestion de données, intelligence artificielle et pratiques DevOps.

Le projet met en œuvre Docker Compose, la communication inter-services, les volumes persistants, les API REST et les tests automatisés dans un contexte de gestion intelligente des stocks.