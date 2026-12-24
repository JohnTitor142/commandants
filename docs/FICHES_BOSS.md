# Fiches des nouveaux boss (VALIDÉES le 24/12/2026 ; étape 1 faite : tirage, annonce, victoire, Colosse)

Suite de [PLAN.md](PLAN.md) § 7 V2. Tous les chiffres sont des premiers jets.

**Principe** : un boss pose **une question** aux joueurs, et la réponse n'est jamais « taper plus fort ». Trois consignes par
boss au plus, sinon personne ne les retient au milieu de 3 000 monstres.

**Lire les fiches** : PV tels qu'en partie (réglage Normal, déjà x 3,5). « Annonce » = temps entre l'apparition de la zone au
sol et la chute. Dégâts = part des PV max de chaque soldat touché, + 1,5 % par vague. Un régiment d'épéistes marche à
45 px/s et fait 144 px de large : sous 4 s d'annonce il n'esquive pas (mesuré avec `tools.bossdodge`).

## Vue d'ensemble

| Vague | Aujourd'hui | Proposé (tirage au sort) |
|---|---|---|
| 5 | Mère-Gelée | Mère-Gelée **ou Colosse de pierre** |
| 10 | Seigneur de guerre | Seigneur de guerre **ou Ver des sables** |
| 15 | 2 Mères-Gelées | **Roi-liche**, ou les deux boss qui ne sont pas sortis aux vagues 5 et 10 |
| 20 | 2 Seigneurs + 1 Mère-Gelée | **Dragon de cendre**, seul : le boss final |

| Boss | La question qu'il pose | La réponse |
|---|---|---|
| Colosse de pierre | Qui va dans son dos ? | un régiment mobile qui contourne |
| Ver des sables | Vos tireurs sont-ils protégés ? | bouger les tireurs, ou les mettre sur un plateau |
| Roi-liche | Qui quitte la ligne ? | un détachement ou les héros vont briser ses reliquaires |
| Dragon de cendre | Savez-vous changer de plan ? | les tireurs quand il vole, la mêlée quand il se pose |

---

## 1. Colosse de pierre (vague 5)
Un géant de roche très lent, avec un cristal bleu dans le dos. 49 000 PV, 25 px/s.

- **Carapace** : dégâts reçus **x 0,5 de face**, **x 1,75 dans le dos** (120° derrière lui). Le cristal brille.
- **Poing de pierre** : cône devant lui (260 px, 70° d'ouverture), annonce 4,5 s, 45 %. Ensuite son poing reste **coincé 5 s** : il
  ne bouge plus et ne se tourne plus. C'est le moment de le contourner.
- **Éboulement** : 3 cercles (rayon 90 px) sur trois régiments différents, annonce 5 s, 30 %.
- **Démolisseur** : x 3 dégâts contre les bâtiments. Le laisser arriver aux tours et aux casernes coûte cher.
- Ajouté en codant : tant qu'aucun soldat n'est à moins de 900 px, il marche x 2,2. À 25 px/s il lui fallait plus de 100 s pour
  arriver sur le Grand carrefour, soit après la fin de la vague ; il en met ~55.

## 2. Ver des sables (vague 10)
Un ver énorme qui passe **sous** votre ligne. 38 000 PV.

- **Sous terre** : intouchable, il avance vite (90 px/s). Une bosse de terre, visible de tous, montre où il est.
- **Émergence** : il vise le régiment de **tireurs** le plus peuplé. Cercle de 130 px, annonce 5 s, 50 %.
- **Dehors 14 s** : immobile et vulnérable. Il mord ce qui le touche et crache deux **jets d'acide** (ligne de 420 x 130 px, annonce 4 s, 45 %),
  puis replonge.
- **La roche l'arrête** : il ne peut sortir ni sur un plateau ni sous un bâtiment. Des tireurs sur un plateau sont à l'abri.
- Tant qu'il reste des soldats, il ne va pas au château. À moins de 30 % de PV, il ne replonge plus.
- Réglé en codant : le jet d'acide de la fiche (90 px, 35 %) ne coûtait que 20 % à un régiment immobile, il en coûte 43 % maintenant.
  Une palissade n'arrête pas le Ver (20 or suffiraient à protéger tout le monde). Blessé, il replonge quand même s'il n'y a plus un
  soldat à moins de 600 px, sinon il resterait planté là pour toujours. Tous les régiments à l'abri : il sort au plus près d'eux.

## 3. Roi-liche (vague 15)
Un roi mort protégé par trois **reliquaires**, des cristaux posés à l'écart de la route de la horde. 45 000 PV, 30 px/s.

- **Reliquaires** (8 000 PV chacun, 10 squelettes de garde) : il reçoit x 0,4 dégâts avec trois debout, x 0,6 avec deux, x 0,8 avec un,
  x 1 sans. Jamais invincible : une équipe d'IA peut encore le battre, mais lentement.
- **Lever les morts** : toutes les 12 s, il relève jusqu'à 15 squelettes avec les cadavres proches, soldats compris. Un joueur
  mort-vivant qui dépense ces cadavres avant lui l'en prive.
- **Fauche** : anneau autour de lui (de 130 à 300 px), annonce 4,5 s, 45 %. Au contact, on ne craint rien.
- **Marque de mort** : cercle de 160 px qui suit un régiment, annonce 5 s, 40 %. Il faut l'éloigner de ses voisins.

Les reliquaires se ciblent au clic droit comme un nid.
- Réglé en codant : les reliquaires apparaissent en même temps que lui, à 1 200-2 100 px du château, si possible à moins de 1 500 px les uns des
  autres (un même détachement peut les enchaîner), et tombent en poussière s'il meurt. Les squelettes qu'il relève ne laissent pas de
  corps, sinon il les relèverait sans fin. Sans corps près de lui, il attend le premier. Loin de tout soldat, il marche x 2.

## 4. Dragon de cendre (vague 20, boss final)
70 000 PV. Il alterne deux phases, affichées sous sa barre de vie avec un compte à rebours.

- **En vol, 20 s** : seuls les tireurs, les mages, les tours et les sorts de héros le touchent. Il survole la ligne et lâche une **traînée de
  feu** (ligne de 700 x 140 px, annonce 5 s, 40 %) dont le sol brûle 8 s.
- **Au sol, 25 s** : la mêlée peut le frapper, et il reçoit x 1,3.
  - **Souffle** : cône de 320 px devant lui, annonce 4,5 s, 50 %.
  - **Coup de queue** : cône de 200 px **derrière** lui, annonce 4 s, 35 % et recul. On l'attaque par les flancs.
- **Sous 50 % de PV, la fureur** : vol réduit à 14 s, deux traînées croisées au lieu d'une.

---

## Règles communes
- **Annonce pendant la pause** : nom, silhouette et **une phrase de conseil** (« Contournez-le : son dos est fragile »), plus la fiche
  du bestiaire une fois le boss rencontré.
- **Le tirage** se fait au début de la partie, caché jusqu'à la pause d'avant.
- **Reliques** : autant qu'aujourd'hui. Colosse et Ver 2, Roi-liche 4 (il remplace deux boss), les autres inchangés.
- **La victoire exige de tuer le boss final.** Aujourd'hui, une vague se termine 90 s après la dernière sortie même s'il reste des
  monstres : on peut donc gagner la partie avec les boss de la vague 20 encore vivants. À corriger dans tous les cas.
- **IA** : ses héros et régiments ne contournent pas et n'attaquent pas les reliquaires, comme pour les nids.
- **Chaque attaque passe par `tools.bossdodge`** : rester doit coûter 35 à 55 %, esquiver avec 1 s de réaction moins de 10 %.

## Briques à coder (réutilisables)
Dégâts selon la direction (Colosse), boss immobilisé après une attaque, attaque à plusieurs cercles, boss souterrain, objets à
détruire liés à un boss (sur le modèle des nids), sol qui brûle pour les soldats, phases avec compte à rebours.

## Ordre proposé
1. Tirage au sort, annonce, victoire qui exige de tuer le boss final, puis **Colosse** (il sert de pilote).
2. **Ver des sables** (FAIT le 24/12). 3. **Roi-liche** (FAIT le 24/12). 4. **Dragon de cendre** (FAIT le 24/12).

Choix faits en codant le Dragon : il arrive en volant, sans compte à rebours, puis le premier vol de 20 s commence ; la traînée suit le
rang du régiment visé ; Souffle à 28° et 5 s (à 35° et 4,5 s, on ne pouvait presque pas l'esquiver) ; il se pose à 170 px devant un
régiment, sur un terrain que la mêlée peut atteindre, et ne bouge pas pendant ses attaques ; sans aucun régiment en ligne, il va à pied au château.

Dessins faits pour le projet, comme le Drake et le Boutefeu ; aperçu montré avant intégration.

## Gardés pour plus tard
Reine des nuées, Prêtre du chaos, mini-boss et boss de la vague 100 : utiles quand les parties dépasseront 20 vagues.

## Choix par défaut, à corriger si besoin
- Quatre boss, tirés au sort aux vagues 5, 10 et 15 ; le Dragon toujours en dernier.
- Le Ver vise les tireurs, jamais le château tant qu'il reste des soldats.
- Le Roi-liche n'est pas invincible avec ses reliquaires debout.
