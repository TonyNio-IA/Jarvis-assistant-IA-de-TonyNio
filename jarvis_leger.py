"""Décision du mode léger partagée entre écoute, réglages et affichage."""
import time

from jarvis_donnees import lire_json, ecrire_json_ou_erreur


def actif(etat):
    choix = etat.get("choix", "auto")
    return choix == "toujours" or (choix != "jamais" and bool(etat.get("actif")))


TEMPORAIRES = ("affichage", "ecoute")


def allure_legere(etat):
    """2.22 : le réacteur change-t-il d'allure ? Une charge passagère garde le même réacteur, avec moins d'images ;
    il ne prend l'allure légère que si elle dure, et ne revient plus en arrière avant le prochain lancement."""
    return actif(etat) and (etat.get("choix") == "toujours" or etat.get("raison") not in TEMPORAIRES
                            or bool(etat.get("durable")))


def choisir(fichier, choix):
    """Le matériel est évalué au démarrage même si le choix initial est manuel."""
    etat = lire_json(fichier, {})
    if not isinstance(etat, dict):
        etat = {}
    materiel = etat.get("materiel", etat.get("raison"))
    if materiel in ("memoire", "processeur"):
        etat["materiel"] = materiel
    else:
        materiel = None
    if choix == "auto" and not materiel and etat.get("choix", "auto") == "auto":
        return etat
    raison = materiel if choix == "auto" else None
    etat.update(choix=choix, actif=choix == "toujours" or bool(raison), raison=raison, retour=[], durable=False)
    if etat["actif"]:
        etat["depuis"] = time.strftime("%d/%m/%Y %H:%M")
    else:
        etat.pop("depuis", None)
    ecrire_json_ou_erreur(fichier, etat)
    return etat


class ChargeDurable:
    """Trois fenêtres lentes de 2 s : soulagement. Récupération après 90 s stables, délai croissant si rechute.
    2.22 : encore 60 s lentes d'affilée malgré le soulagement : allure légère, gardée jusqu'au prochain lancement."""

    CONFIRMATIONS = 10

    def __init__(self, raison):
        self.raison = raison
        self.debut = self.repit = None
        self.nb = self.lents = self.series = 0
        self.attente = 90
        self.confirmees = 0
        self.durable = False          # ce que la dernière décision a donné comme allure

    def observer(self, fichier, t, lent, stable):
        if self.debut is None or t - self.debut > 6:
            # Aucun crédit de stabilité après mise en veille, ni d'alerte sur une pause ponctuelle.
            self.debut, self.repit = t, None
            self.nb = self.lents = self.series = self.confirmees = 0
        self.nb += 1
        self.lents += int(lent)
        if not stable:
            self.repit = None
        elif self.repit is None:
            self.repit = t
        if t - self.debut < 2:
            return
        self.series = self.series + 1 if self.nb >= 3 and self.lents * 2 > self.nb else 0
        if not self.series:
            self.confirmees = 0
        self.debut, self.nb, self.lents = t, 0, 0
        retour = self.repit is not None and t - self.repit >= self.attente
        if self.series < 3 and not retour:
            return
        self.series, self.repit = 0, None
        etat = lire_json(fichier, {})
        if not isinstance(etat, dict) or etat.get("choix", "auto") != "auto" or etat.get("materiel"):
            return
        if retour:
            if etat.get("raison") != self.raison or not actif(etat) or etat.get("durable"):
                return                 # l'allure légère est rapide par nature : elle ne prouve pas que le PC suit l'autre
            self.durable = False
            etat.update(actif=False, raison=None, retour=[], durable=False, revenu_le=time.strftime("%d/%m/%Y %H:%M"))
            self.attente = min(900, self.attente * 2)
        elif actif(etat):
            if etat.get("raison") not in TEMPORAIRES or etat.get("durable"):
                return
            self.confirmees += 1
            if self.confirmees < self.CONFIRMATIONS:
                return
            self.confirmees, self.durable = 0, True
            etat.update(durable=True)
        else:
            self.confirmees, self.durable = 0, False
            etat.update(actif=True, raison=self.raison, retour=[], durable=False, depuis=time.strftime("%d/%m/%Y %H:%M"))
        try:
            ecrire_json_ou_erreur(fichier, etat)
            return etat["actif"]
        except OSError:
            return
