# TD 3 - Texte de l'oral, slide par slide

Support : [`slides.pdf`](slides.pdf) (3 slides). Durée visée : 5 à 7 minutes, environ 2 minutes par slide.
Chaque chiffre cité est sur la slide, avec son fichier source sur la ligne grise en dessous.

## Slide 1 - Les modèles comparés (environ 2 min)

**À dire.**

« Notre assistant répond à des questions de chiffre d'affaires en faisant écrire du SQL par un modèle. On a posé
les mêmes 20 questions à six modèles : les cinq du TD 1, appelés pour de vrai le 21 octobre, et le modèle du jour,
dont les traces sont un rejeu du 25 septembre.

Le tableau du haut donne une case par modèle et par question, rangées par famille. À gauche, les questions de période
et de liste de produits : 60 cases sur 60 sont justes, tous les modèles réussissent. À droite, les dix questions avec
une condition d'âge : c'est là que tombent les 26 échecs, tous sans exception.

`gpt-oss-120b` fait 20 sur 20, le modèle du jour 18, `gpt-oss-20b` 17, qwen 15, north et dots 12.

On a lu la cause de chaque échec dans le SQL renvoyé. Il y en a trois familles :
- un filtre trop étroit, qui ne garde aucune ligne, et `COALESCE` transforme ce vide en 0. Par exemple north compare
  l'année de naissance à 25 ;
- une fenêtre d'âge de la mauvaise largeur ou mal placée : 20b prend cinq ans au lieu d'un sur C11 ;
- une mauvaise date de référence ou une borne fausse, chez qwen.

Deux cases ne sont pas des mauvaises réponses. North sur C02, c'est du SQL invalide, donc aucune valeur. Qwen sur C16
à C20, c'est un accès refusé, HTTP 429, relancé une fois : les compteurs de jetons sont vides, pas à zéro.

Le tableau du bas est la fiche des modèles : l'accès gratuit utilisé, et le prix de la route payante du même modèle
au 2 décembre. Trois modèles n'ont aucune route payante : leur prix est N/A, on n'emprunte pas celui d'un autre. »

**Si on demande d'où vient un chiffre.** Une case = une ligne de `td1/traces-td1.csv` (ou
`td3/traces-day-model.csv` pour le modèle du jour), identifiant `fournisseur:modèle:question`, colonne `verdict`.

## Slide 2 - Le quorum et le faux consensus (environ 2 min)

**À dire.**

« Le vote suit une règle simple : n compte tous les membres du panel, k est une majorité stricte, et un membre
indisponible garde son siège sans voter. Sans majorité, le vote s'abstient : il ne renvoie jamais une valeur inventée.

Le tableau montre les dix questions d'âge ; sur les dix autres, tous les quorums sont unanimes et justes. On compare
trois quorums. Le 2 sur 3 du TD 2, sans le modèle du jour : 15 justes, 1 fausse, 4 abstentions. Le 3 sur 5 :
14, 1 et 5. Le 2 sur 3 du jour, avec le modèle du jour : 20 justes.

Deux lectures. D'abord, le 3 sur 5 n'est pas plus sûr que le 2 sur 3 : il perd C02 et C08, gagne C19, et garde la même
erreur. Ensuite, à chaque abstention, 120b avait proposé la bonne valeur : il manquait l'accord, pas la réponse.

Le faux consensus, c'est C09, un cas réel de notre lot. La référence vaut 487 980. North, qwen et dots renvoient
tous 0, donc le 2 sur 3 élit 0, et le 3 sur 5 aussi, avec une voix de plus. Or les trois modèles se trompent pour
trois raisons différentes : north compare une année de naissance à 25, qwen construit une fenêtre vide, dots exige
une naissance et une commande le même jour. Un vote compte des valeurs identiques, pas des raisonnements identiques.

Ce qui l'aurait détecté : un garde-fou sur le 0. Quand la réponse est 0 sur une question d'âge, on compte la
population ciblée : ici 6 clients et 33 commandes, donc le 0 est rejeté. Et un recalcul indépendant en Python,
sans SQL ni modèle, redonne 487 980.

Le quorum du jour réussit C09, mais c'est un panel choisi après avoir vu les résultats : ce n'est pas une garantie. »

**Si on demande d'où vient un chiffre.** Décisions : `td2/A-quorum/td2-vote-decisions.jsonl`, une ligne par question.
Totaux : lignes 4, 5 et 7 de `td3/configuration-table.csv`. C09 : `td2/B-consensus/td2-pair-b-output.txt`.

## Slide 3 - La configuration recommandée (environ 2 min 30)

**À dire.**

« Notre cas d'usage : un chiffre montré à un client. Une marque partenaire pose sa question dans un portail, et le
chiffre s'affiche tel quel, sans relecture. On a posé deux coûts, qui sont nos hypothèses et pas des mesures : une
erreur coûte 50 dollars, une abstention 5 dollars, parce qu'un analyste refait la requête à la main.

On recommande `gpt-oss-120b` seul, avec une vérification déterministe avant l'affichage. La règle : toutes les
familles vont à 120b, le seul modèle à 4 sur 4 sur les questions d'âge au TD 1. Puis le contrôle, sans appel de modèle :
le garde-fou sur 0 et le recalcul de la fenêtre d'âge. Un chiffre rejeté devient une abstention.

Le tableau sépare deux colonnes de coût. L'équivalent API : 0,00038 dollar par question pour 120b, aux prix du
2 décembre. La dépense réelle : 0, parce qu'on a utilisé des offres gratuites. Les configurations avec un modèle
gratuit sont à N/A : on donne leur couverture et un sous-total connu, qui n'est pas leur coût.

Ce qui décide, c'est la colonne des erreurs. 20b seul coûte moins cher en appels, mais ses 3 erreurs sur 20 pèsent
7,50 dollars par question. Le point de bascule est à 0,0012 dollar par erreur : notre erreur à 50 dollars est environ
42 000 fois au-dessus. Le prix des jetons ne compte presque pas.

L'incertitude : 0 erreur sur 20, ce n'est pas 0 %. L'intervalle de Wilson va de 0 à 16,1 %. À la borne haute, les
erreurs coûteraient 8 dollars par question, plus que 20b seul. C'est pour ça qu'on ne recommande pas 120b seul, mais
120b avec le contrôle.

Enfin, ce que notre travail ne couvre pas. Vingt questions et un seul passage : pas de taux d'erreur général, pas de
classement permanent, pas de borne garantie par un quorum. Les questions ne viennent pas du trafic réel. Le modèle du
jour est un rejeu. Le contrôle ne voit pas une erreur non nulle sur une question de période. Tout repose sur un seul
modèle. Et les sorties du simulateur de routage sont synthétiques : disponibilité simulée, enveloppe de jetons fictive. »

**Si on demande « et si 120b est retiré ? »** C'est le cas modifié, [`modified-case.md`](modified-case.md) : 120b seul
ne répond plus (5 dollars par question, tout part chez un analyste). On passe à `gpt-oss-20b` seul avec le même
contrôle : 17 justes, 0 fausse, 3 abstentions, soit 0,75 dollar par question. Le retrait coûte 0,75 dollar par question.

**Si on demande d'où vient un chiffre.** [`slide3-sources.md`](slide3-sources.md) : une ligne par chiffre de la
slide 3, avec son fichier et sa commande.
