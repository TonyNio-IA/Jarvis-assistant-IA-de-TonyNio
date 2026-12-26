# -*- coding: utf-8 -*-
"""2.23 (n° 26, 41, 194) : les réglages de Jarvis à la voix, dans les deux sens, lus dans LA liste des réglages : un réglage
ajouté plus tard se commande tout seul. « annule ta dernière action » le remet comme avant.
Jamais les rapports, jamais avec un profil enfant ou en mode invité."""
import re

from jarvis_recherche_reglages import _racine, mots

_VERBES = (("oui", ("active", "allume", "reactive", "remets", "rallume")), ("non", ("desactive", "coupe", "enleve", "arrete", "supprime", "retire")),
           ("plus", ("augmente", "monte", "agrandis", "accelere")), ("moins", ("baisse", "diminue", "reduis", "ralentis")))
_VIDES = set("le la les l un une des de du d mon ma mes ton ta tes a au aux et en pour sur dans avec jarvis reglage option s il te plait vous stp".split())
# un mot seul est trop vague : la commande habituelle répond
_SEULS = {"halo"}
_LAISSES = {"mode_jeu_auto", "alertes_materiel", "alertes", "discret", "taille", "conversation", "soutien_suggestions", "veille", "routines_prog", "boutons_windows"}      # déjà une commande à eux


def trouver(texte):
    """(sens, réglage) ou None."""
    s = " ".join(mots(texte))
    s = re.sub(r"^(?:jarvis )?(?:(?:est ce que )?(?:tu peux|peux tu|je veux que tu|il faut que tu) )?", "", s)
    if s.startswith("oui") or not s:
        return None
    verbe = s.split()[0].removesuffix("s") if s.split()[0] not in ("reduis", "remets", "agrandis", "ralentis") else s.split()[0]
    sens = next((n for n, v in _VERBES if verbe in v or s.split()[0] in v), None)
    if not sens:
        return None
    voulus = [m for m in s.split()[1:] if m not in _VIDES]
    if not voulus or len(voulus) == 1 and voulus[0] not in _SEULS or voulus[0] == "mode":     # un mode a déjà sa commande
        return None
    import jarvis_reglages_ui as R
    notes = []
    for r in R.REGLAGES:
        if r[0] in _LAISSES or r[1] == "Rapports" or r[3] not in ("bool", "nombre") or (r[3] == "bool") != (sens in ("oui", "non")):
            continue
        ici = {_racine(m) for m in mots(r[2])}
        trouves = sum(_racine(m) in ici for m in voulus)
        if trouves == len(voulus) or len(voulus) >= 3 and trouves >= len(voulus) - 1 and trouves >= 2:
            notes.append((trouves / len(voulus), -len(ici), r))
    if not notes:
        return None
    notes.sort(key=lambda x: (-x[0], -x[1]))
    if len(notes) > 1 and notes[0][:2] == notes[1][:2]:
        return None                                    # deux réglages aussi proches : on ne devine pas
    return sens, notes[0][2]


def commande(texte, enfant=False, invite=False):
    """La phrase à dire, ou None."""
    s = " ".join(mots(texte))
    m = re.fullmatch(r"(active|allume|remets|desactive|coupe|enleve|arrete) (?:le |ton )?(?:lancement|demarrage)(?: de jarvis)? (?:automatique|avec windows|au demarrage(?: du pc)?|avec le pc)", s)
    if m:
        if enfant or invite:
            return "Ce réglage, c'est pour la personne qui gère ce PC."
        import jarvis_reglages_ui as R
        oui = m[1] in ("active", "allume", "remets")
        if bool(R.demarrage_windows(oui)) != oui:
            return "Je n'ai pas réussi à changer ce réglage."
        return "C'est fait : je me lance avec Windows." if oui else "C'est fait : je ne me lance plus avec Windows. Pour m'ouvrir, clique sur mon raccourci."
    trouve = trouver(texte)
    if not trouve:
        return None
    if enfant or invite:
        return "Ce réglage, c'est pour la personne qui gère ce PC."
    import jarvis_reglages_ui as R
    sens, (cle, _page, libelle, genre, mod, attr, options) = trouve
    libelle = re.sub(r"\s*\(.*?\)|\s*:.*$", "", libelle).strip()
    actuel = R.choix_actuel(cle)
    if actuel is None:                                 # jamais touché : la valeur en service
        actuel = getattr(R._module(mod), attr, None)
    if genre == "bool":
        voulu = sens == "oui"
        if actuel is voulu:
            return f"« {libelle} » : c'est déjà {'activé' if voulu else 'coupé'}."
        R.regler(cle, voulu, annulable=True)
        return f"« {libelle} » : {'activé' if voulu else 'coupé'}."
    bas, haut, pas = options[:3]
    if actuel is None:
        return "Je n'arrive pas à lire ce réglage. Je n'ai rien changé."
    actuel = float(actuel)
    saut = max(pas, (haut - bas) * 0.15)
    neuf = max(bas, min(haut, actuel + (saut if sens == "plus" else -saut)))
    neuf = round(round((neuf - bas) / pas) * pas + bas, 4)
    if abs(neuf - actuel) < pas / 2:
        return f"« {libelle} » : c'est déjà au {'maximum' if sens == 'plus' else 'minimum'}."
    R.regler(cle, neuf, annulable=True)
    return f"« {libelle} » : {'augmenté' if sens == 'plus' else 'baissé'}."
