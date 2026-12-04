# -*- coding: utf-8 -*-
"""JARVIS - demandes relevées dans les rapports du 04/12/2026 (PC b5c708, 4c2f22, 6400e2), traitées sans IA (2.04).

Chacune partait vers Gemini ou l'IA locale, qui répondait à côté ou échouait (« Je n'ai pas réussi à faire : … »).
Ce module ne refait rien : il reconnaît la phrase et la redonne à Jarvis sous la forme qu'il comprend déjà.
  « arrête / stoppe / coupe le minuteur »                 -> « annule le minuteur »
  « affiche les alarmes », « montre mes réveils »         -> « quelles sont mes alarmes »
  « connexion avec Gemini » (et « gimini », « jimini »)   -> « connecte gemini »
  « connecte mon AI local », « installe mon IA en local » -> le guide de l'IA locale
  « remplace mon prénom par Commandant »                  -> « appelle-moi Commandant »
  « c'est quoi la nouvelle mise à jour »                  -> « quoi de neuf »
  « mode jeu », « mode gaming »                           -> le mode jeu (jarvis_mode_jeu)
"""
import re
import unicodedata

_VERBE_ARRET = r"(?:arrete[rsz]?|stoppe[rsz]?|stop|coupe[rsz]?|termine[rsz]?|retire[rsz]?|vire[rsz]?|eteins|desactive[rsz]?)"
_MINUTEUR = re.compile(r"^\W*(?:jarvis\W+)?(?:tu peux |peux[- ]tu |s'il te plait )?" + _VERBE_ARRET +
                       r"(?:[- ]moi)? (?P<reste>(?:le |les |mon |mes |ce |tous les )?minuteurs?\b.{0,40})$")
_ALARMES = re.compile(r"^\W*(?:jarvis\W+)?(?:affiche[rsz]?|montre[rsz]?|donne[rsz]?|liste[rsz]?|fais voir|voir|vois)(?:[- ]moi)? "
                      r"(?:la liste de |la liste des |toutes |tous )?(?:les |mes |des )?(?P<quoi>alarmes?|reveils?|rappels?|minuteurs?)\W*$")
_GEMINI_FAUTE = r"(?:g[eu]mini|gimini|jimini|jemini|geminy|geminie|gemeni|j'ai mini)"
_GEMINI = re.compile(r"\b(?:connexion|connection|connecte[rsz]?|connecter|branche[rsz]?|brancher|relie[rsz]?|relier|liaison)\b"
                     r".{0,20}\b" + _GEMINI_FAUTE + r"\b")
_IA_LOCALE = re.compile(r"\b(?:connecte[rsz]?|connecter|connect|branche[rsz]?|relie[rsz]?|installe[rsz]?|configure[rsz]?|ajoute[rsz]?|mets)\b"
                        r".{0,20}\b(?:mon |ma |une |un |l'|la |le )?(?:ia|ai|a\.i\.?|i\.a\.?|ya) (?:en )?loca(?:l|le|ux|les)\b")
_PRENOM = re.compile(r"\b(?:remplace[rsz]?|change[rsz]?|modifie[rsz]?|troque[rsz]?)\b.{0,12}?\b(?:le |mon |ce |mes )?"
                     r"(?P<ancien>[\w'\[\]-]{2,20}) (?:par|pour|en|contre) (?P<nouveau>[\w'-]{2,20})\W*$")
_NOUVEAUTES = re.compile(r"\b(?:c'est quoi|quelle est|qu'y a[- ]t[- ]il dans|que contient|qu'est[- ]ce qu'il y a dans|"
                         r"qu'est[- ]ce que (?:c'est|contient)|parle[- ]moi de|explique[- ]moi|dis[- ]moi (?:ce qu'il y a dans)?)\b.{0,12}"
                         r"\b(?:la|ta|cette|ma) (?:nouvelle|derniere) (?:mise a jour|version|maj)\b")
_MODE_JEU = re.compile(r"\b(?:mode|mod) (?:jeu|jeux|gaming|gamer|game)\b|\bmadgaming\b|\bmad gaming\b|\bgaming mode\b")
_MOTS_INTERDITS_NOM = re.compile(r"^(?:ca|cela|un|une|le|la|les|des|du|moi|toi|defaut|rien|quoi)$")


def _simple(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip(" .!?,;:")


def _noms_actuels():
    """Le prénom et le titre par lesquels Jarvis appelle la personne (en minuscules, sans accents)."""
    noms = {"prenom", "[prenom]", "nom", "titre", "surnom"}
    try:
        import jarvis_caractere
        import jarvis_personnalite
        for n in (jarvis_caractere.titre(), jarvis_personnalite._prenom_connu()):
            if n:
                noms.add(_simple(n))
    except Exception:
        pass
    return noms


def reecrire(t):
    """La phrase que Jarvis comprend déjà, ou None."""
    s = _simple(t)
    if not s or len(s.split()) > 22:
        return None
    m = _MINUTEUR.match(s)
    if m and not re.search(r"\b(?:rappels?|alarmes?|reveils?)\b|\bet\b|\bpuis\b|\d", s):
        return "annule " + m.group("reste")
    m = _ALARMES.match(s)
    if m and not re.search(r"\b(?:tablette|tele|ecran)\b", s):
        return "quelles sont mes alarmes" if m.group("quoi").startswith(("alarme", "reveil")) else "quels sont mes " + (
            "minuteurs" if m.group("quoi").startswith("minuteur") else "rappels")
    if _GEMINI.search(s) and not re.search(r"\b(?:claude|groq|mistral|ollama)\b", s):
        if re.search(r"\best[- ]ce que\b|\best[- ]il\b|\best[- ]elle\b", s):
            return "est-ce que gemini est connecté"
        return "connecte gemini"
    if _IA_LOCALE.search(s) and not re.search(r"\b(?:gemini|groq|claude|mistral ai|openrouter)\b", s):
        return "installe une ia locale"
    m = _PRENOM.search(s)
    if m and m.group("ancien") in _noms_actuels() and not _MOTS_INTERDITS_NOM.match(m.group("nouveau")):
        return "appelle-moi " + m.group("nouveau")
    if _NOUVEAUTES.search(s) and not re.search(r"\bwindows\b|\bjeu\b|\biphone\b|\bandroid\b", s):
        return "quoi de neuf"
    return None


def commande(t, relancer=None):
    """La réponse de Jarvis, ou None si la phrase n'est pas de celles-là. relancer(phrase) redonne une phrase à Jarvis."""
    phrase = reecrire(t)
    if phrase and relancer and _simple(phrase) != _simple(t):
        print("(Demande reformulée sans IA :", phrase, ")")
        return relancer(phrase)
    s = _simple(t)
    if _MODE_JEU.search(s):                       # 2.04 : le vrai mode jeu
        return __import__("jarvis_mode_jeu").commande(t)
    return None
