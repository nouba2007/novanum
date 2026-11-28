# Plateforme Numérique

Portail hybride de démonstration : publications, formations, ressources, opportunités, recherche et administration.

## Prérequis
- Python 3.11 ou plus récent
- Git

## Installation Ubuntu
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```
Ouvrir http://127.0.0.1:5000

## Administration locale
Identifiant initial : `admin`
Mot de passe initial : `ChangeMoi123!`

Changez ces identifiants avant tout déploiement public en définissant `ADMIN_USERNAME`, `ADMIN_PASSWORD` et `SECRET_KEY` dans l'environnement. Ne publiez jamais ces secrets.

## Fonctions présentes
- Liste des publications, filtre par catégorie et recherche
- Lecture d'un article
- Connexion administrateur
- Création, modification et suppression de publications
- Téléversement de fichiers autorisés
- Pages À propos et Contact

## Important
Cette version est un socle pédagogique local, pas encore une application prête pour une exposition publique. Avant le déploiement : désactiver le mode debug, configurer une clé secrète forte, changer le mot de passe admin, ajouter une protection CSRF, limiter les tentatives de connexion, mettre en place une politique de sauvegarde et configurer HTTPS.
