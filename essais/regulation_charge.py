# -*- coding: utf-8 -*-
"""Regulation dynamique de la charge pour la suite complete des essais (18/12/2026, mission 4).
OUTIL DE DEVELOPPEMENT : reste sur le PC de TonyNio, n'est jamais publie.

Principe (rien n'est supprime, rien n'est assoupli : seul le MOMENT du lancement d'un essai change) :
  - une mesure lissee du processeur (moyenne des derniers echantillons) et de la memoire libre ;
  - a 90 % ou plus : on ne LANCE plus de nouvel essai pendant quelques secondes (les essais en cours ne sont jamais
    interrompus) ;
  - sous 80 % : on relance, mais un seul nouvel essai a la fois, espaces d'au moins ESPACE_S secondes (montee progressive) ;
  - entre les deux : on espace les lancements ;
  - jamais d'attente infinie : au bout de ATTENTE_MAX_S, l'essai est lance quand meme (et la suite le note) ;
  - si la mesure est impossible (psutil absent, erreur), aucune attente : le comportement d'avant est conserve.
Les compteurs (pauses, secondes attendues, pic de processeur) servent au rapport.

18/12/2026 (soir, mission 5) : MESURE CENTRALISEE ET LEGERE. Avant, chaque demande de lancement mesurait elle-meme le
processeur pendant 0,5 s EN TENANT LE VERROU : les 8 fils de la suite attendaient les uns derriere les autres (au moins
0,5 s par lancement, 359 lancements), et les echantillons lisses venaient de fils differents. Maintenant un seul fil
d'echantillonnage mesure une fois par seconde (sans bloquer personne) le processeur, la memoire libre et l'activite du
disque ; feu_vert() lit la derniere valeur lissee. Memes seuils, memes regles. Le fil compte aussi le temps passe au-dessus
de 90 % et de 98 %, la charge moyenne, la memoire libre minimale et l'activite du disque (pour le rapport ; le disque est
MESURE mais ne decide de rien : sa signification sous Windows n'est pas encore validee).
Une mesure injectee (mesure=...) garde exactement l'ancien fonctionnement (essais avec donnees fictives)."""
import threading
import time

SEUIL_PAUSE = 90.0        # % du processeur : on ne lance plus
CIBLE_HAUTE = 80.0        # % : en dessous, on relance progressivement
ESPACE_S = 2.0            # secondes minimum entre deux lancements quand la charge n'est pas basse
PAUSE_S = 2.0             # duree d'un temps d'attente avant de remesurer
ATTENTE_MAX_S = 30.0      # au-dela, on lance quand meme (pas d'attente infinie)
RAM_LIBRE_MIN_MO = 1500   # moins de memoire libre : meme regle que pour le processeur
FENETRE = 3               # nombre d'echantillons lisses (1 par seconde environ)
PERIODE_S = 1.0           # echantillonnage centralise : une mesure par seconde


def _source_psutil():
    """(cpu %, ram libre Mo, temps disque cumule en ms ou None) ; mesure NON bloquante (cpu_percent sans intervalle)."""
    import psutil
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().available / (1024 * 1024)
    try:
        d = psutil.disk_io_counters()
        disque = float(d.read_time + d.write_time) if d else None
    except Exception:
        disque = None
    return cpu, ram, disque


class Echantillonneur:
    """Un seul fil mesure pour toute la suite. prelever() peut aussi etre appele a la main (essais)."""

    def __init__(self, source=None, horloge=time.monotonic, periode=PERIODE_S):
        self._source = source or _source_psutil
        self._horloge = horloge
        self._periode = periode
        self._verrou = threading.Lock()
        self._derniers = []
        self.ram = None
        self.ok = True
        self.n = 0
        self.somme_cpu = 0.0
        self.s_90 = 0
        self.s_98 = 0
        self.s_70_90 = 0
        self.pic_cpu = 0.0
        self.ram_min = None
        self.disque_pic = 0.0
        self._disque_avant = None
        self._fil = None
        self._arret = threading.Event()

    def prelever(self):
        try:
            cpu, ram, disque = self._source()
        except Exception:
            with self._verrou:
                self.ok = False
            return
        t = self._horloge()
        with self._verrou:
            self.ok = True
            cpu = float(cpu)
            self._derniers.append(cpu)
            del self._derniers[:-FENETRE]
            self.ram = float(ram)
            self.n += 1
            self.somme_cpu += cpu
            self.s_90 += cpu >= 90
            self.s_98 += cpu >= 98
            self.s_70_90 += 70 <= cpu < 90
            self.pic_cpu = max(self.pic_cpu, cpu)
            self.ram_min = self.ram if self.ram_min is None else min(self.ram_min, self.ram)
            if disque is not None:
                if self._disque_avant is not None and t > self._disque_avant[1]:
                    occ = 100.0 * (disque - self._disque_avant[0]) / (1000.0 * (t - self._disque_avant[1]))
                    self.disque_pic = max(self.disque_pic, occ)
                self._disque_avant = (disque, t)

    def valeur(self):
        """(cpu lisse, ram libre) ou None si aucune mesure valable."""
        with self._verrou:
            if not self.ok or not self._derniers:
                return None
            return sum(self._derniers) / len(self._derniers), self.ram

    def demarrer(self):
        if self._fil is None:
            self.prelever()                         # premiere valeur (cpu_percent : reference)
            time.sleep(0.2)
            self.prelever()
            self._fil = threading.Thread(target=self._boucle, daemon=True, name="echantillonneur-charge")
            self._fil.start()

    def _boucle(self):
        while not self._arret.wait(self._periode):
            self.prelever()

    def arreter(self):
        self._arret.set()

    def bilan(self):
        with self._verrou:
            return {"echantillons": self.n, "charge_moyenne": round(self.somme_cpu / self.n, 1) if self.n else None,
                    "s_au_dessus_90": self.s_90, "s_au_dessus_98": self.s_98, "s_entre_70_et_90": self.s_70_90,
                    "pic_cpu": round(self.pic_cpu), "ram_libre_min_mo": round(self.ram_min) if self.ram_min is not None else None,
                    "disque_occupation_pic_pct": round(self.disque_pic)}


class Regulateur:
    def __init__(self, mesure=None, horloge=time.monotonic, dormir=time.sleep, echantillonneur=None):
        self._mesure = mesure
        self._horloge = horloge
        self._dormir = dormir
        self._verrou = threading.Lock()
        self._derniers = []
        self._dernier_lancement = None
        self.pauses = 0
        self.attente_s = 0.0
        self.forces = 0           # lancements faits apres l'attente maximale
        self.pic_cpu = 0.0
        self.lancements = 0
        # mesure injectee : ancien fonctionnement ; sinon un echantillonneur central (cree a la premiere demande)
        self._ech = echantillonneur
        self._ech_a_creer = mesure is None and echantillonneur is None

    def _lisse(self):
        """(cpu lisse, ram libre) ; None si la mesure est impossible."""
        if self._mesure is not None:
            try:
                cpu, ram = self._mesure()
            except Exception:
                return None
            self._derniers.append(float(cpu))
            del self._derniers[:-FENETRE]
            self.pic_cpu = max(self.pic_cpu, float(cpu))
            return sum(self._derniers) / len(self._derniers), float(ram)
        if self._ech is None and self._ech_a_creer:
            self._ech_a_creer = False
            try:
                import psutil  # noqa: F401  (absent : comportement d'avant)
                self._ech = Echantillonneur()
                self._ech.demarrer()
            except Exception:
                self._ech = None
        if self._ech is None:
            return None
        v = self._ech.valeur()
        if v is not None:
            self.pic_cpu = max(self.pic_cpu, self._ech.pic_cpu)
        return v

    def charge(self):
        """Mesure lissée partagée, sans lancer un second échantillonneur ni consommer un feu vert."""
        with self._verrou:
            return self._lisse()

    def feu_vert(self):
        """Bloque (jamais plus de ATTENTE_MAX_S) jusqu'a ce qu'un nouvel essai puisse etre lance. Retourne les secondes attendues."""
        debut = self._horloge()
        attendu_pause = False
        while True:
            with self._verrou:
                m = self._lisse()
                maintenant = self._horloge()
                if m is None:
                    self._dernier_lancement = maintenant
                    self.lancements += 1
                    return 0.0
                cpu, ram = m
                charge_haute = cpu >= SEUIL_PAUSE or ram < RAM_LIBRE_MIN_MO
                espace_ok = (self._dernier_lancement is None or cpu < CIBLE_HAUTE - 10
                             or maintenant - self._dernier_lancement >= ESPACE_S)
                if not charge_haute and espace_ok:
                    self._dernier_lancement = maintenant
                    self.lancements += 1
                    attente = maintenant - debut
                    self.attente_s += attente
                    return attente
                if maintenant - debut >= ATTENTE_MAX_S:
                    self._dernier_lancement = maintenant
                    self.lancements += 1
                    self.forces += 1
                    attente = maintenant - debut
                    self.attente_s += attente
                    return attente
                if charge_haute and not attendu_pause:
                    self.pauses += 1
                    attendu_pause = True
            self._dormir(PAUSE_S if charge_haute else 0.5)

    def bilan(self):
        b = {"lancements": self.lancements, "pauses": self.pauses, "attente_s": round(self.attente_s),
             "forces": self.forces, "pic_cpu": round(self.pic_cpu)}
        if self._ech is not None:
            b["mesure"] = self._ech.bilan()
        return b
