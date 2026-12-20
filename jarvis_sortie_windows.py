"""2.17 (étude, objectif 17) : la sortie audio PAR DÉFAUT de Windows (musique, jeux, navigateur), demandée à la voix.

Ce qui est documenté par Windows : lister les sorties, lire leur état (active, débranchée, désactivée, absente) et lire
laquelle est la sortie par défaut (MMDevice : IMMDeviceEnumerator), et ouvrir la page « Son » des paramètres
(ms-settings:sound). Ce qui ne l'est PAS : changer la sortie par défaut. La seule voie connue est l'interface interne
IPolicyConfig (pycaw : AudioUtilities.SetDefaultDevice), que Microsoft ne garantit pas.

D'où deux modes :
- BASCULE_ACTIVE = False (défaut) : Jarvis dit la sortie actuelle et l'état de la sortie demandée, ne change rien, et
  propose d'ouvrir les réglages de son (après un « oui »).
- BASCULE_ACTIVE = True (sur double fictif uniquement) : une cible unique et active, une question qui la nomme, un « oui », tout revérifié au « oui »,
  un seul ordre, puis relecture de la sortie par défaut : le succès n'est annoncé que si Windows confirme la cible.
  Tout autre cas est dit tel quel, avec la proposition d'ouvrir les réglages.
Le volume réglé par Jarvis reste celui du PC : celui d'une télé ou d'un écran se règle sur l'appareil."""
import os
import sys

BASCULE_ACTIVE = False
ACTIVE, DEBRANCHEE, DESACTIVEE, ABSENTE = "active", "debranchee", "desactivee", "absente"
_ETATS_DITS = {DEBRANCHEE: "est débranchée", DESACTIVEE: "est désactivée dans Windows", ABSENTE: "n'est plus présente"}
RIEN = "Je n'ai rien changé."
_source = None                  # pour les essais : un double qui offre sorties(), defaut() et basculer(ident)


class _Windows:
    """Le vrai PC, par pycaw. Jamais utilisé pendant les essais."""

    @staticmethod
    def _garde():
        if ("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI") or os.environ.get("JARVIS_BAC_SOURCE")
                or os.environ.get("JARVIS_JOURNAL_ESSAI")):
            raise PermissionError("Accès aux sorties audio réelles interdit pendant les essais.")

    def sorties(self):
        self._garde()
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import EDataFlow, DEVICE_STATE
        etats = {1: ACTIVE, 2: DESACTIVEE, 4: ABSENTE, 8: DEBRANCHEE}
        return [{"id": str(a.id), "nom": " ".join(str(a.FriendlyName or "").split()),
                 "etat": etats.get(int(getattr(a.state, "value", a.state)), ABSENTE)}
                for a in AudioUtilities.GetAllDevices(EDataFlow.eRender.value, DEVICE_STATE.MASK_ALL.value)]

    def defaut(self):
        self._garde()
        from pycaw.pycaw import AudioUtilities
        return str(AudioUtilities.GetSpeakers().id)

    def basculer(self, ident):
        self._garde()
        raise PermissionError("Bascule réservée au matériel fictif.")


def _pc():
    return _source if _source is not None else _Windows()


def _restreint():
    try:
        import jarvis_enfant, jarvis_extras
        return bool(jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True


def _demander(action):
    module = sys.modules.get("jarvis_commandes")
    if module is None or not hasattr(module, "demander_confirmation"):
        return False
    import jarvis_profils
    profil = jarvis_profils.actif()
    def apres_confirmation():
        if _restreint():
            return "Ce réglage vaut pour tout le PC : je ne le change pas en mode invité ni pour un profil enfant. " + RIEN
        if jarvis_profils.actif() != profil:
            return "Le profil a changé depuis la demande. " + RIEN
        return action()
    module.demander_confirmation(apres_confirmation)
    return True


def _ouvrir_reglages():
    try:
        os.startfile("ms-settings:sound")
    except Exception:
        return "Je n'ai pas pu ouvrir les réglages de son. Ouvre les Paramètres de Windows, Système, Son."
    return "J'ai demandé à Windows d'ouvrir les réglages de son : choisis la sortie dans la liste « Sortie »."


def _proposer_reglages(debut):
    """La phrase, suivie de la proposition d'ouvrir les réglages de son (seulement si un « oui » peut être attendu)."""
    if _demander(_ouvrir_reglages):
        return debut + " Veux-tu que j'ouvre les réglages de son de Windows ? Dis oui."
    return debut + " Tu peux la choisir dans les Paramètres de Windows, Système, Son."


def _lire():
    """(sorties, identifiant de la sortie par défaut) ; lève une exception si Windows ne répond pas."""
    pc = _pc()
    sorties = [s for s in pc.sorties() if s.get("id") and s.get("nom")]
    return sorties, str(pc.defaut() or "")


def _nom(sorties, ident):
    return next((s["nom"] for s in sorties if s["id"] == ident), "")


def _est_un_ecran(nom):
    import jarvis_sortie_audio as S
    return bool(S._mots(nom) & {"tv", "tele", "television", "hdmi", "displayport", "ecran", "moniteur", "monitor", "display"})


def _basculer(cible):
    """Appelée par le « oui ». Tout est revérifié, un seul ordre, puis relecture : jamais de succès sans confirmation."""
    if _restreint():
        return "Ce réglage vaut pour tout le PC : je ne le change pas en mode invité ni pour un profil enfant. " + RIEN
    try:
        sorties, defaut = _lire()
    except Exception:
        return _proposer_reglages("Je n'arrive plus à lire les sorties audio de Windows. " + RIEN)
    actives = [s for s in sorties if s["id"] == cible["id"] and s["etat"] == ACTIVE and s["nom"] == cible["nom"]]
    if len(actives) != 1 or defaut != cible["avant"] or sum(1 for s in sorties if s["nom"] == cible["nom"] and s["etat"] == ACTIVE) != 1:
        return "Les sorties audio ont changé depuis ta demande. " + RIEN
    try:
        _pc().basculer(cible["id"])
    except Exception:
        try:
            apres = _lire()[1]
        except Exception:
            apres = None
        if apres == cible["avant"]:
            return _proposer_reglages(f"Windows a refusé de passer le son sur {cible['nom']}. " + RIEN)
        return _proposer_reglages(f"Windows a refusé de passer le son sur {cible['nom']}, et je n'arrive pas à vérifier "
                                  "la sortie actuelle.")
    try:
        sorties, apres = _lire()
    except Exception:
        return _proposer_reglages(f"J'ai demandé à Windows de passer le son sur {cible['nom']}, mais je ne peux pas le vérifier.")
    if apres == cible["id"]:
        suite = (" Le volume que je règle reste celui du PC : celui de la télé ou de l'écran se règle sur l'appareil."
                 if _est_un_ecran(cible["nom"]) else "")
        return f"C'est fait : d'après Windows, le son du PC sort maintenant sur {cible['nom']}." + suite
    if apres == cible["avant"]:
        return _proposer_reglages(f"Windows n'a pas changé de sortie : le son sort toujours sur {_nom(sorties, apres) or 'la même sortie'}.")
    return _proposer_reglages(f"Windows n'a pas confirmé {cible['nom']} : le son sort maintenant sur "
                              f"{_nom(sorties, apres) or 'une sortie que je ne sais pas nommer'}.")


def demande(cible):
    """« change la sortie audio sur le casque » (cible : « casque », ou vide). La phrase à dire."""
    import jarvis_sortie_audio as S
    if _restreint():
        return "Ce réglage vaut pour tout le PC : je ne le change pas en mode invité ni pour un profil enfant. " + RIEN
    try:
        sorties, defaut = _lire()
    except Exception:
        return _proposer_reglages("Je n'arrive pas à lire les sorties audio de Windows. " + RIEN)
    actuelle = _nom(sorties, defaut)
    dit_actuelle = f"Le son du PC sort sur {actuelle}." if actuelle else "Je ne sais pas dire sur quelle sortie le son du PC sort."
    actives = [s for s in sorties if s["etat"] == ACTIVE]
    liste = ("Sorties disponibles : " + ", ".join(s["nom"] for s in actives) + ".") if actives else "Je ne vois aucune sortie disponible."
    if not cible:
        return _proposer_reglages(dit_actuelle + " " + liste + " " + RIEN)
    trouvees = [s for s in sorties if S._correspond(cible, s["nom"])]
    prets = [s for s in trouvees if s["etat"] == ACTIVE]
    if not trouvees:
        return _proposer_reglages(f"Je ne vois pas de sortie qui corresponde à « {cible} ». " + liste + " " + RIEN)
    if not prets:
        s = trouvees[0]
        return f"{s['nom']} {_ETATS_DITS.get(s['etat'], 'ne répond pas')} : le son ne peut pas y passer. " + dit_actuelle + " " + RIEN
    if len(prets) > 1:
        if len({s["nom"] for s in prets}) < len(prets):
            return _proposer_reglages(f"{len(prets)} sorties portent le même nom, {prets[0]['nom']} : je ne peux pas les "
                                      "distinguer. " + RIEN)
        return (f"{len(prets)} sorties correspondent à « {cible} » : " + ", ".join(s["nom"] for s in prets)
                + ". Dis-moi laquelle avec un mot de son nom. " + RIEN)
    voulue = prets[0]
    if voulue["id"] == defaut:
        return f"Le son du PC sort déjà sur {voulue['nom']}. " + RIEN
    if not BASCULE_ACTIVE or _source is None:
        return _proposer_reglages(f"{dit_actuelle} {voulue['nom']} est disponible, mais je ne change pas moi-même la sortie "
                                  "de Windows. " + RIEN)
    if _restreint():
        return "Ce réglage vaut pour tout le PC : je ne le change pas en mode invité ni pour un profil enfant. " + RIEN
    if sum(1 for s in sorties if s["nom"] == voulue["nom"]) > 1:      # un homonyme débranché : au « oui », lequel ?
        return _proposer_reglages(f"Plusieurs sorties portent le nom {voulue['nom']} : je ne peux pas les distinguer. " + RIEN)
    if not _demander(lambda: _basculer({"id": voulue["id"], "nom": voulue["nom"], "avant": defaut})):
        return "Je ne peux pas demander de confirmation ici. " + RIEN
    return (f"Passer le son du PC de {actuelle or 'la sortie actuelle'} à {voulue['nom']} ? Ma voix ne change pas de sortie. "
            "Dis oui pour confirmer.")
