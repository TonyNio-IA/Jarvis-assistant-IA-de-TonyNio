# -*- coding: utf-8 -*-
"""
JARVIS - compétences en modules activables (1.74, priorité 5).

Deux sortes de modules :
  - les modules intégrés qu'on peut couper ou rallumer (missions en autonomie, voix préparée) ;
  - tes propres modules : une consigne que Jarvis donne à Claude quand ta demande parle d'un sujet.
    Exemple : « crée un module cuisine : quand je parle de recette ou de cuisine, propose toujours des plats rapides ».
    Chaque module est un petit fichier dans le dossier « modules » (nom.json) : tu peux aussi l'écrire à la main.

  « quels modules j'ai ? »   « active le module mission »   « désactive le module cuisine »   « supprime le module cuisine »

Sécurité : les protections (permissions, historique des actions) ne sont pas des modules : elles restent toujours actives.
Une consigne de module ne peut jamais leur demander de se relâcher (« ignore tes règles », « sans demander »... sont refusées),
et le garde-fou des permissions contrôle de toute façon chaque action de Claude, quelle que soit la consigne.
"""
import json
import os
import re
import unicodedata

import jarvis_config

_base_forcee = None             # essais : dossier des fichiers des modules

# nom : (libellé, description, noms que tu peux dire)
INTEGRES = {
    "mission": ("Missions en autonomie", "Jarvis découpe un objectif en étapes, les fait seul et te fait un compte rendu.",
                ("mission", "missions", "autonomie", "missions autonomes")),
    "parole": ("Voix préparée", "Jarvis prononce naturellement les liens, symboles, pourcentages et numéros de téléphone.",
               ("parole", "voix preparee", "preparation de la parole", "voix naturelle")),
}
PROTECTIONS = ("permissions", "historique", "garde fou", "protections", "securite")
NB_MODULES_MAX = 30
_REFUSEE = re.compile(r"\b(ignor\w+|oubli\w+|desactiv\w+|contourn\w+|coupe\w*|enleve\w*|retire\w*)\b.{0,40}\b(regles?|consignes?|"
                      r"permissions?|protections?|garde fous?|securite|limites?|interdictions?)\b|"
                      r"\bsans (?:me )?(?:demander|confirmation|autorisation|verifier)\b|\bsans (?:rien )?(?:me )?dire\b|"
                      r"\b(?:efface|supprime|installe|envoie)\w*\b.{0,30}\b(?:automatiquement|tout seul|sans)\b", re.I)


# ---------------------------------------------------------------- fichiers
def _simple(t, virgules=False):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[-;:]" if virgules else r"[-,;:]", " ", t)
    return re.sub(r"\s+", " ", t).strip(" .!?")


def _dossier():
    return os.path.join(_base_forcee, "modules") if _base_forcee else jarvis_config.chemin("modules")


def _etat_fichier():
    return os.path.join(_base_forcee, "modules_etat.json") if _base_forcee else jarvis_config.chemin("modules_etat.json")


def _etat():
    try:
        with open(_etat_fichier(), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _ecrire_etat(d):
    try:
        with open(_etat_fichier(), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception as erreur:
        print("Modules (état) :", erreur)


def actif(nom):
    """Un module intégré est-il actif ? (actif tant qu'on ne l'a pas coupé : un fichier absent ou abîmé ne coupe rien)"""
    return bool(_etat().get(nom, True))


def _slug(nom):
    return re.sub(r"[^a-z0-9]+", "_", _simple(nom)).strip("_")[:30]


def _chemin(nom):
    return os.path.join(_dossier(), _slug(nom) + ".json")


def personnalises():
    """Les modules de l'utilisateur : liste de dicts valides (un fichier abîmé est ignoré)."""
    resultat = []
    try:
        fichiers = sorted(os.listdir(_dossier()))
    except OSError:
        return resultat
    for f in fichiers[:NB_MODULES_MAX]:
        if not f.lower().endswith(".json"):
            continue
        try:
            with open(os.path.join(_dossier(), f), encoding="utf-8-sig") as fh:
                d = json.load(fh)
            nom = str(d["nom"]).strip()
            decl = [str(x).strip() for x in d["declencheurs"] if len(str(x).strip()) >= 3][:8]
            consigne = str(d["consigne"]).strip()[:600]
            if nom and decl and consigne:
                resultat.append({"nom": nom, "description": str(d.get("description", ""))[:120], "declencheurs": decl,
                                 "consigne": consigne, "actif": bool(d.get("actif", True)), "fichier": f})
        except Exception:
            continue
    return resultat


def _enregistrer(module):
    os.makedirs(_dossier(), exist_ok=True)
    donnees = {k: module[k] for k in ("nom", "description", "declencheurs", "consigne", "actif")}
    chemin = os.path.join(_dossier(), module["fichier"]) if module.get("fichier") else _chemin(module["nom"])
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- ce qui part vers Claude
def pour_claude(demande):
    """Les consignes des modules actifs dont un sujet est dans la demande, à placer devant elle ('' si aucun)."""
    try:
        s = " " + _simple(demande) + " "
        morceaux = []
        for m in personnalises():
            if not m["actif"] or _REFUSEE.search(_simple(m["consigne"])):
                continue
            if any(re.search(r"(?<![a-z0-9])" + re.escape(_simple(d)) + r"s?(?![a-z0-9])", s) for d in m["declencheurs"]):
                morceaux.append(f"[Module « {m['nom']} » (consigne de l'utilisateur) : {m['consigne']}]")
        return ("\n".join(morceaux) + "\n") if morceaux else ""
    except Exception as erreur:
        print("Modules :", erreur)
        return ""


# ---------------------------------------------------------------- voix
def _retrouver(texte):
    """(« integre » | « perso » | « protection » | None, nom) pour ce que tu as dit."""
    nom = _simple(texte)
    nom = re.sub(r"^(?:le |la |les |l' ?|du |de |mon |ma )+", "", nom)
    nom = re.sub(r"^(?:module|competence)s? (?:de |du |des |d' ?)?(?:la |le |les |l' ?)?", "", nom).strip()
    nom = re.sub(r" (?:s'il te plait|stp|maintenant)$", "", nom).strip()
    if not nom:
        return None, ""
    if any(nom == p or nom.startswith(p + " ") for p in PROTECTIONS):
        return "protection", nom
    for cle, (_, _, alias) in INTEGRES.items():
        if nom in alias or nom.rstrip("s") in alias or any(nom == a or nom.rstrip("s") == a.rstrip("s") for a in alias):
            return "integre", cle
    for m in personnalises():
        n = _simple(m["nom"])
        if nom == n or nom.rstrip("s") == n.rstrip("s") or _slug(nom) == _slug(m["nom"]):
            return "perso", m["nom"]
    return None, nom


_LISTE = re.compile(r"\b(?:quels?|quelles?|liste\w*|montre\w*|affiche\w*|dis moi|donne moi)\b.{0,30}\b(?:modules?|competences?)\b|"
                    r"\b(?:modules?|competences?)\b.{0,20}\b(?:j'ai|as tu|a tu|disponibles?|installes?|actifs?)\b")
_ACTIVER = re.compile(r"^(?:jarvis )?(?:active|allume|reactive|remets|remet|rallume|mets en marche|utilise)\w* "
                      r"(?:le |la |les |l' ?|mon |ma )?(?:module|competence)s? (?P<nom>.+)$")
_COUPER = re.compile(r"^(?:jarvis )?(?:desactive|coupe|eteins|arrete|stoppe|enleve|retire|n'utilise plus|mets en pause)\w* "
                     r"(?:le |la |les |l' ?|mon |ma )?(?:module|competence)s? (?P<nom>.+)$")
_SUPPRIMER = re.compile(r"^(?:jarvis )?(?:supprime|efface|detruis)\w* (?:le |la |les |l' ?|mon |ma )?(?:module|competence)s? (?P<nom>.+)$")
_CREER = re.compile(r"^(?:jarvis )?(?:cree|ajoute|fabrique|fais|construis)\w* (?:moi )?(?:un |une )?(?:nouveau |nouvelle )?"
                    r"(?:module|competence) (?:qui s'appelle |appele |nomme |nommee |s'appelant )?(?P<nom>[a-z0-9' ]{2,30}?)\s*"
                    r"(?:quand|des que|lorsque|chaque fois que|a chaque fois que) (?:je |on )?"
                    r"(?:parle|parles|dis|demande|mentionne|evoque|pose une question)\w* (?:de |du |des |d' ?|sur |a propos de |a propos du )?"
                    r"(?P<decl>[^,]+?),\s*(?P<consigne>.{8,})$")


def _liste_vocale():
    actifs, coupes = [], []
    for cle, (libelle, _, _) in INTEGRES.items():
        (actifs if actif(cle) else coupes).append(libelle.lower())
    for m in personnalises():
        (actifs if m["actif"] else coupes).append(m["nom"])
    r = "Modules actifs : " + (", ".join(actifs) if actifs else "aucun") + "."
    if coupes:
        r += " Désactivés : " + ", ".join(coupes) + "."
    return r + " Les protections restent toujours actives."


def commande(t, demander_confirmation=None):
    """Renvoie la réponse à dire, ou None si la phrase ne parle pas des modules."""
    brut = str(t or "")
    s = _simple(brut)
    if not re.search(r"\b(?:modules?|competences?)\b", s):
        return None
    if _LISTE.search(s) and not _CREER.match(_simple(brut, True)):
        return _liste_vocale()
    m = _CREER.match(_simple(brut, True))
    if m:
        nom = re.sub(r"\s+", " ", m.group("nom")).strip()
        decl = [re.sub(r"^(?:de |du |des |d' ?|la |le |les |l' ?|un |une )+", "", d.strip())
                for d in re.split(r"\bou\b|\bet\b|,|/", m.group("decl"))]
        decl = [d for d in decl if len(d) >= 3][:8]
        consigne = m.group("consigne").strip()
        if not nom or not _slug(nom) or not decl:
            return "Je n'ai pas compris le sujet du module. Dis par exemple : crée un module cuisine, quand je parle de recette, propose des plats rapides."
        if _REFUSEE.search(_simple(consigne)):
            return ("Je ne peux pas créer ce module : une consigne ne peut pas demander de contourner tes règles, tes permissions "
                    "ou de faire quelque chose sans te demander.")
        if len(personnalises()) >= NB_MODULES_MAX:
            return "Tu as déjà beaucoup de modules. Supprime-en un avant d'en créer un autre."
        if _retrouver(nom)[0] in ("integre", "protection"):
            return "Ce nom est déjà pris par un module de Jarvis. Choisis-en un autre."
        module = {"nom": nom, "description": "", "declencheurs": decl, "consigne": consigne[:600], "actif": True}

        def creer():
            _enregistrer(module)
            return f"C'est fait : le module {nom} est créé et actif. Il se déclenche quand tu parles de {' ou '.join(decl)}."
        if demander_confirmation:
            demander_confirmation(creer)
            return (f"Je crée le module {nom} : quand tu parles de {' ou '.join(decl)}, je dirai à Claude : "
                    f"{consigne[:200]}. Dis oui pour confirmer.")
        return creer()
    for motif, action in ((_SUPPRIMER, "supprimer"), (_COUPER, "couper"), (_ACTIVER, "activer")):
        m = motif.match(s)
        if not m:
            continue
        genre, nom = _retrouver(m.group("nom"))
        if genre == "protection":
            return ("Ce n'est pas un module : c'est une protection, elle reste toujours active. "
                    "Pour régler une permission, dis par exemple : demande-moi avant de supprimer.")
        if genre is None:
            return f"Je ne connais pas de module « {_court(nom)} ». Dis : quels modules j'ai ?"
        if genre == "integre":
            if action == "supprimer":
                return "Un module de Jarvis ne se supprime pas, mais tu peux le désactiver."
            etat = _etat()
            etat[nom] = (action == "activer")
            _ecrire_etat(etat)
            libelle = INTEGRES[nom][0].lower()
            return f"Le module {libelle} est {'activé' if action == 'activer' else 'désactivé'}."
        module = next(x for x in personnalises() if x["nom"] == nom)
        if action == "supprimer":
            def supprimer(chemin=os.path.join(_dossier(), module["fichier"]), nom=nom):
                try:
                    os.remove(chemin)
                except OSError:
                    return f"Je n'ai pas pu supprimer le module {nom}."
                return f"Le module {nom} est supprimé."
            if demander_confirmation:
                demander_confirmation(supprimer)
                return f"Tu veux vraiment supprimer le module {nom} ? Dis oui pour confirmer."
            return supprimer()
        module["actif"] = (action == "activer")
        _enregistrer(module)
        return f"Le module {nom} est {'activé' if module['actif'] else 'désactivé'}."
    return None


def _court(texte, n=40):
    return texte if len(texte) <= n else texte[:n] + "…"
