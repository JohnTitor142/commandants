"""Registre des types d'unités (content/units.py) : cohérence, et valeurs identiques à celles d'avant le refactor H0."""
import numpy as np

from app import sim
from app.content import units


def test_registry_is_valid():
    assert units.validate() == []


def test_kind_numbers_are_frozen():
    """Les numéros de types circulent dans le protocole : ils ne doivent jamais changer."""
    ids = [u.id for u in units.UNITS]
    assert ids[:12] == ["sword", "spear", "archer", "mage", "rat", "goblin", "orc", "bat",
                        "knight", "warden", "axe", "gun"]
    picked = [ids[k] for k in (sim.SWORD, sim.RAT, sim.BAT, sim.KNIGHT, sim.GUN)]
    assert picked == ["sword", "rat", "bat", "knight", "gun"]
    assert units.MONSTER_KINDS == (sim.RAT, sim.GOBLIN, sim.ORC, sim.BAT, sim.SHAMAN, sim.TROLL, sim.SPITTER,
                                   sim.MOTHER, sim.JELLY, sim.WARLORD, sim.WARG, sim.SPIDER, sim.NEST, sim.nst.QUEEN,
                                   sim.COLOSSUS, sim.WORM, sim.LICH, sim.PHYLACTERY, sim.RISEN, sim.DRAGON,
                                   sim.mb.PAVISE, sim.mb.BOAR, sim.mb.SWAMP, sim.rd.SAPPER, sim.rd.PROWLER,
                                   sim.rd.BALLISTA, sim.dk.SPECTRE, sim.dk.KNIGHT)
    assert ids[12:19] == ["hero", "shaman", "troll", "spitter", "mother", "jelly", "warlord"]
    assert ids[19:] == ["sentinel", "blade", "watcher", "arcanist", "stag", "pistol", "smg", "hmg", "grenadier", "tank",
                        "grunt", "wolf", "javelin", "ogre", "warshaman",
                        "skeleton", "bonespear", "ghoul", "revenant", "necromancer",
                        "legionary", "auxiliary", "ballista", "cataphract", "praetorian",
                        "hunter", "horsearcher", "lightlancer", "kheshig", "windshaman",
                        "warg", "spider",                     # bêtes sauvages (17/12)
                        "peasant", "miner", "gatherer", "sapper", "peon", "thrall", "fabri", "nomad",   # ouvriers
                        "bonearcher",
                        "hammer", "engineer", "cannon",       # nains (23/12)
                        "sergeant", "rifleman", "sniper", "mortar", "commissar", "crier", "cleric", "treewarden",
                        "lasso", "drummer",                    # réservés aux sept fiches (23/12)
                        "nest", "queen",                      # nids (24/12)
                        "colossus", "sandworm", "lich", "phylactery", "risen", "dragon",   # nouveaux boss (24/12)
                        "pavise", "boar", "swamp",            # monstres à particularité (25/12)
                        "gobsapper", "prowler", "orcballista", "spectre", "darkknight"]
    assert tuple(range(51, 59)) == units.WORKER_KINDS


def test_tables_match_the_values_before_the_refactor():
    """H0 ne change aucun comportement : les tableaux reconstruits valent les anciennes constantes de sim.py.
    (Les 12 premiers types ; le héros, ajouté en H2, est vérifié à part. Chauve-souris : 150 PV et 10 dps depuis le
    17/12, volant de harcèlement plus rare et plus résistant ; avant 30 PV et 5 dps.
    Arquebusiers : 7 dps depuis le 24/12, ils rechargent 5 s entre deux balles.)"""
    base = np.array([
        [70.0, 100.0, 14.0, 22.0, 0], [65.0, 110.0, 11.0, 30.0, 0], [70.0, 60.0, 5.25, 200.0, 0],
        [60.0, 50.0, 5.0, 180.0, 0], [95.0, 18.0, 4.0, 18.0, 0], [75.0, 45.0, 7.0, 20.0, 0],
        [55.0, 180.0, 16.0, 26.0, 0], [90.0, 150.0, 10.0, 18.0, 1], [115.0, 130.0, 10.0, 58.0, 0],
        [45.0, 230.0, 7.0, 24.0, 0], [62.0, 95.0, 22.0, 55.0, 0], [55.0, 70.0, 7.0, 450.0, 0]])
    # Effectifs variables (17/12) : un soldat d'une troupe d'élite (régiment de moins de 40) a plus de PV et de
    # dégâts, dans la proportion 40 / effectif : le régiment garde la même force
    power = 40.0 / sim.KIND_SIZE[:12]
    base[:, 1] *= np.where(np.isin(np.arange(12), (4, 5, 6, 7)), 1.0, power)
    base[:, 2] *= np.where(np.isin(np.arange(12), (4, 5, 6, 7)), 1.0, power)
    # Réglage de difficulté (12/12) : les monstres ont des PV et des dégâts multipliés (MONSTER_HP_MULT / _DPS_MULT)
    mon = np.isin(np.arange(12), (4, 5, 6, 7))
    base[:, 1] *= np.where(mon, units.MONSTER_HP_MULT, 1.0)
    base[:, 2] *= np.where(mon, units.MONSTER_DPS_MULT, 1.0)
    assert np.allclose(sim.KIND_STATS[:12], base)
    assert sim.KIND_SIZE[:12].tolist() == [40, 40, 30, 15, 40, 40, 40, 40, 15, 30, 40, 30]
    assert sim.REG_COST.tolist()[:12] == [200, 200, 250, 300, 0, 0, 0, 0, 350, 250, 250, 300]
    assert sim.GOLD_BY_KIND.tolist()[:12] == [0, 0, 0, 0, 1, 2, 5, 8, 0, 0, 0, 0]
    assert sim.BASE_DMG.tolist()[:12] == [0, 0, 0, 0, 1, 2, 5, 4, 0, 0, 0, 0]
    assert sim.SHOT_PERIOD.tolist()[:12] == [0, 0, 1.2, 1.5, 0, 0, 0, 0, 0, 0, 0, 5.0]
    assert sim.KIND_CHARGE.tolist()[:12] == [3.0] * 8 + [5.0, 3.0, 3.0, 3.0]
    assert sim.MORALE_TAKEN.tolist()[:12] == [1.0] * 9 + [0.5, 1.0, 1.0]
    bonus = np.ones((sim.NK, sim.NK))
    bonus[sim.SPEAR, sim.ORC], bonus[sim.GUN, sim.ORC], bonus[sim.AXE, sim.ORC] = 1.5, 2.0, 1.3
    bonus[sim.SENTINEL, sim.BAT], bonus[sim.TANK, sim.ORC] = 1.5, 1.5            # elfes et armée moderne (15/12)
    bonus[sim.BONESPEAR, sim.ORC] = 1.4                                         # morts-vivants (15/12)
    for rebel in (sim.LEGIONARY, sim.AUXILIARY, sim.BALLISTA):                    # prétoriens contre révoltés (23/12)
        bonus[sim.PRAETORIAN, rebel] = 1.5
    assert np.array_equal(sim.BONUS, bonus)


def test_the_hero_kind_is_number_12_with_neutral_counters():
    """Étape H2 : le héros est le type 12 (à la fin du registre), sans prix, sans charge, sans perte de moral."""
    assert units.HERO_KIND == sim.HERO == 12
    assert sim.NK == 89                     # puis bestiaire, factions, bêtes sauvages, ouvriers, archers squelettes
    assert units.UNITS[12].role == "hero"
    assert sim.KIND_STATS[12].tolist() == [95.0, 900.0, 30.0, 26.0, 0]
    assert sim.REG_COST[12] == 0 and sim.GOLD_BY_KIND[12] == 0 and sim.BASE_DMG[12] == 0
    assert sim.KIND_CHARGE[12] == 1.0 and sim.MORALE_TAKEN[12] == 0.0
    assert (sim.BONUS[12] == 1).all() and (sim.BONUS[:, 12] == 1).all()


def test_ranged_role_matches_reach():
    """La simulation reconnaît un tireur à sa portée (>= 60 px) : le rôle déclaré doit dire la même chose."""
    for k, u in enumerate(units.UNITS):
        if u.role != "monster":                # un monstre peut tirer (cracheur) sans être « tireur » côté troupes
            assert (u.role == "ranged") == (sim.KIND_STATS[k, sim.REACH] >= 60), u.id
