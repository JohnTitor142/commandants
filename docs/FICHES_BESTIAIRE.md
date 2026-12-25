# Fiches des nouveaux monstres (VALIDÉES le 25/12/2026 ; étape 1 codée, dessins à valider)

But : des monstres plus costauds et plus intéressants que rats, gobelins et orcs. Tous les chiffres sont des premiers jets.

**Principe** : comme les boss, chaque monstre pose **une question**. Il se reconnaît à sa silhouette, n'a qu'une
particularité, et la réponse n'est jamais « taper plus fort ».

**Ils remplacent, ils ne s'ajoutent pas** : à partir de la vague 4, une partie des rats et des gobelins laisse la place à ces
monstres, à valeur en or égale (un porte-pavois = une dizaine de gobelins). La fin de partie devient plus dure sans devenir plus
lourde à calculer : la vague 20 compte aujourd'hui environ 12 000 monstres, surtout des petits.

**Repères** : PV tels qu'en partie (réglage Normal, déjà x 3,5). Rat 63, gobelin 158, orc 630, troll 2 450.

## Vue d'ensemble

| Monstre | Vague | PV | Combien | La question qu'il pose | La réponse |
|---|---|---|---|---|---|
| Porte-pavois | 4 | 1 600 | 6 à 40 | Vos tirs passent-ils ? | mêlée, flancs, magie de zone |
| Sanglier de guerre | 5 | 1 100 | 6 à 40 | Qui tient le choc ? | lanciers, carré, palissade |
| Sapeur gobelin | 6 | 200 | 4 à 25 | Vos murs sont-ils surveillés ? | tireurs et tours sur le mur |
| Rôdeur | 7 | 450 | 5 à 30 | Vos tireurs sont-ils seuls ? | un régiment de mêlée à côté d'eux |
| Troll des marais | 9 | 3 500 | 2 à 15 | Savez-vous concentrer vos coups ? | l'achever d'une traite, ou le feu |
| Spectre | 8, la nuit | 700 | 5 à 25 | Avez-vous autre chose que des flèches ? | magie, héros |
| Chevaliers noirs | 12 | 1 800 | par rangs de 12 | Votre ligne vaut-elle la leur ? | flancs, charge, dos |
| Baliste orque | 13 | 2 800 | 1 à 5 | Oserez-vous sortir ? | cavalerie, héros, sortie |

---

## 1. Porte-pavois (vague 4)
Un orc large derrière un grand bouclier de bois.
- De face, les tirs directs lui font **trois fois moins**. De dos ou de côté, rien ne change.
- Il **abrite** ceux qui le suivent : à moins de 70 px derrière lui, les tirs venus de devant font moitié moins.
- Lent. La horde s'organise d'elle-même derrière lui, ce qui se voit de loin.

## 2. Sanglier de guerre (vague 5)
Un sanglier cuirassé, sans cavalier.
- À 200 px d'un régiment, il gratte le sol 1 s puis **charge tout droit**. Il bouscule les soldats sur son passage et traverse
  jusqu'à 4 rangs.
- Lanciers et piquiers de face l'arrêtent net et le blessent (dégâts x 3). Un mur ou une falaise l'assomme 3 s.

## 3. Sapeur gobelin (vague 6)
Un gobelin qui porte un tonneau de poudre plus gros que lui.
- Il **ignore les soldats** et court vers le mur, la porte ou la tour les plus proches. Sans ouvrage, il va au château.
- Au contact : mèche de 1,5 s, puis explosion (800 dégâts à l'ouvrage, soit un tiers d'un tronçon de muraille).
- Tué en route, il explode sur place et **blesse aussi la horde** : le viser au milieu des siens est un bon coup.

## 4. Rôdeur (vague 7)
Une bête maigre aux longs bras, presque noire.
- Il **bondit par-dessus** les deux premiers rangs (un saut de 160 px, toutes les 8 s) et cherche les tireurs.
- Fragile une fois au sol. Il ne saute pas sur une muraille : elle protège vraiment vos archers.

## 5. Troll des marais (vague 9)
Un troll verdâtre couvert de mousse.
- Il **se régénère** : 4 % de ses PV par seconde dès qu'il n'a rien reçu depuis 2 s. Le feu coupe la régénération 6 s.
- Laissé à moitié mort, il revient entier.

## 6. Spectre (vague 8, la nuit seulement)
Une silhouette pâle et translucide.
- Il **traverse** palissades et lignes, mais pas les murailles.
- Flèches, balles et lames : dégâts divisés par 3. Magie, héros et sorts : dégâts normaux.
- Il ne tue pas vite : il fait surtout baisser le **moral** du régiment qu'il traverse.

## 7. Chevaliers noirs (vague 12)
Des humains en armure noire, les seuls monstres qui se battent **en ligne**.
- Ils marchent par blocs de 12, au même pas, et arrivent ensemble au contact.
- De face : dégâts reçus x 0,5 tant qu'ils sont au moins 6. Pris de flanc ou de dos, ou réduits à 5, ils n'ont plus rien.

## 8. Baliste orque (vague 13)
Une machine tirée par deux orcs.
- Elle s'arrête à **500 px** et tire toutes les 6 s sur un mur, une tour ou un régiment immobile. La zone touchée est
  annoncée 2 s avant.
- Presque sans défense au contact : il faut aller la chercher, donc ouvrir une porte.

---

## Les champions
Porte-pavois, sanglier et chevalier noir rejoindraient les champions possibles, avec les trois pouvoirs actuels.

## Dessins
Tous originaux, en pixel art, dans le style des unités actuelles. Une planche d'aperçu sera montrée avant toute intégration.

## Ordre de travail proposé
1. **Porte-pavois, sanglier, troll des marais** : les plus utiles tout de suite, et le remplacement des petits monstres.
2. **Sapeur, rôdeur, baliste** : ceux qui donnent leur sens aux murailles.
3. **Spectre, chevaliers noirs**.
Puis « Continuer » après la vague 20 et le record, qui profiteront de tout ce bestiaire.

## Vérifications prévues
- Chaque monstre contre un régiment qui répond bien, puis mal (`tools.duel`) : la bonne réponse doit coûter nettement moins cher.
- Coût par pas inchangé (`tools.bench`), parties entre IA avec et sans, essai dans Chromium.
