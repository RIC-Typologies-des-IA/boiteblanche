# Pré-cache hors connexion

Le fichier source `sw.js` contient la politique du Service Worker, pas la liste des fichiers à maintenir. Au build, `scripts/build_site.py` reconstruit `PRECACHE_URLS` à partir de toutes les pages HTML publiées et de leurs dépendances locales statiquement détectables.

## Dépendances découvertes

Le parcours suit les références locales des pages HTML (images, scripts, feuilles de style, médias, manifestes, liens vers les pages), puis les dépendances transitives des CSS (`url()`, `@import`) et des JavaScript (imports statiques, `importScripts`, `new URL(..., import.meta.url)` et appels `fetch()` avec URL littérale). Les références externes, fragments et données intégrées ne sont pas ajoutés au pré-cache.

Les chemins sont résolus relativement au fichier qui les déclare. Une ressource locale déclarée mais absente, y compris en cas d'erreur de casse, fait échouer le build. Une ressource retirée avec sa référence disparaît automatiquement de l'inventaire au build suivant.

## Ressources dynamiques

Une URL construite à l'exécution à partir de variables ne peut pas être déduite de façon fiable par une analyse statique. Si une fonctionnalité introduit ce type de dépendance et doit absolument fonctionner hors connexion, il faudra ajouter une règle générique de découverte ou un mécanisme applicatif explicite ; ne pas recopier une liste manuelle parallèle dans `sw.js`.

## Déroulement

1. L'auteur modifie librement les contenus et ressources.
2. GitHub Actions assemble l'artefact à partir du commit exact.
3. Le build découvre les ressources et génère le `sw.js` publié, avec un nom de cache propre au commit.
4. La validation recalcule l'inventaire et vérifie son identité, l'unicité et l'existence des chemins.
5. Le déploiement n'est autorisé que si tous les contrôles réussissent.

Le cache conserve la stratégie existante : navigation HTML Network First avec repli hors ligne, ressources statiques Cache First. Le versionnement et le nettoyage des anciens caches restent gérés par le Service Worker.
