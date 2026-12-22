# -*- coding: utf-8 -*-
"""Essai 2.20 : branchement des réglages du PC (jarvis_demandes_pc220). Les questions ne sont ni faites ni refusées ;
le « oui » ne vaut que pour la demande exacte et le même profil ; enfant et invité : sensible refusé.
Le module de réglages est remplacé par un faux : aucun réglage réel n'est touché."""
import os, sys
from unittest.mock import patch
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.environ.setdefault("JARVIS_DONNEES_ESSAI", "1")
import jarvis_demandes_pc220 as B
import jarvis_reglages_pc as P

bons = rates = 0


def verifier(ok, nom, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("OK    " if ok else "RATÉ  ") + nom + ("" if ok else "  | " + str(detail)[:240]))


appels, attentes = [], []


def faux_executer(demande, confirme=False, profil="adulte"):
    appels.append((demande["reglage"], demande["action"], confirme, profil))
    if demande["sensible"] and demande["action"] != "ouvrir":
        return False, "REFUS " + demande["reglage"]
    if demande["sensible"]:
        if profil != "adulte":
            return False, "Ce profil ou ses permissions ne permettent pas cette opération sensible."
        return (True, "PAGE OUVERTE") if confirme else (False, "Confirme par oui pour ouvrir la page.")
    return True, "FAIT " + demande["reglage"]


def dire(phrase, profil="adulte"):
    appels.clear()
    attentes.clear()
    with patch.object(P, "executer", faux_executer), patch.object(B, "profil", lambda: profil):
        return B.repondre([phrase], attentes.append)


# 1. une question n'est pas un ordre : elle continue vers l'assistant, rien n'est fait ni refusé
for phrase in ("comment supprimer un fichier sur windows", "quel est le meilleur antivirus", "c'est quoi le registre windows",
               "explique-moi comment changer mon mot de passe", "raconte-moi une histoire sur un compte en banque",
               "c’est quoi le bluetooth", "Jarvis, pourquoi mon antivirus me bloque ?", "comment désinstaller un jeu",
               "est-ce que c'est dangereux de modifier le registre"):
    verifier(dire(phrase) is None and not appels, f"question laissée à l'assistant : « {phrase} »", appels)
for phrase in ("quelle est la capitale de l'Italie", "mets de la musique", "supprime ma dernière note", "ferme discord", ""):
    verifier(dire(phrase) is None and not appels, f"phrase sans rapport, ignorée : « {phrase} »", appels)

# 2. un ordre courant est fait, un ordre sensible est refusé, l'antivirus toujours
verifier(dire("passe en performances élevées") == "FAIT alimentation" and not attentes, "réglage courant : fait directement, sans confirmation")
verifier(dire("mets la luminosité à 50") == "FAIT luminosite", "luminosité : faite directement")
verifier(dire("désactive l'antivirus") == "REFUS antivirus" and not attentes, "antivirus : refusé, aucun « oui » possible")
verifier(dire("modifie le registre") == "REFUS registre" and not attentes, "registre : refusé")
verifier(dire("supprime le fichier rapport sur le bureau") == "REFUS suppression" and not attentes, "suppression de fichier : refusée")

# 3. une page sensible : seulement après « oui », pour la même demande et le même profil
reponse = dire("ouvre les options de connexion")
verifier(reponse.startswith("Confirme par oui") and len(attentes) == 1 and appels == [("mot_de_passe", "ouvrir", False, "adulte")],
         "page sensible : Jarvis demande un « oui », rien n'est ouvert", (reponse, appels))
confirmer = attentes[0]
with patch.object(P, "executer", faux_executer), patch.object(B, "profil", lambda: "adulte"):
    verifier(confirmer() == "PAGE OUVERTE" and appels[-1] == ("mot_de_passe", "ouvrir", True, "adulte"), "« oui » : la page demandée s'ouvre, et elle seule")
with patch.object(P, "executer", faux_executer), patch.object(B, "profil", lambda: "enfant"):
    n = len(appels)
    verifier("profil a changé" in confirmer() and len(appels) == n, "« oui » dit après un changement de profil : rien n'est ouvert")
for qui in ("enfant", "invite"):
    reponse = dire("ouvre les options de connexion", qui)
    verifier("ne permettent pas" in reponse and not attentes, f"profil {qui} : page sensible refusée, aucun « oui » armé", reponse)

# 4. le profil, et le branchement en dernier recours
import jarvis_enfant, jarvis_extras
with patch.object(jarvis_enfant, "actif", lambda: True):
    verifier(B.profil() == "enfant", "profil enfant reconnu")
with patch.object(jarvis_enfant, "actif", lambda: False), patch.object(jarvis_extras, "invite", lambda: True):
    verifier(B.profil() == "invite", "mode invité reconnu")
with patch.object(jarvis_enfant, "actif", lambda: False), patch.object(jarvis_extras, "invite", lambda: False):
    verifier(B.profil() == "adulte", "profil adulte reconnu")
with patch.object(jarvis_enfant, "actif", side_effect=RuntimeError("panne")):
    verifier(B.profil() == "enfant", "profil illisible : le plus protégé est retenu")
source = open(os.path.join(RACINE, "jarvis_commandes.py"), encoding="utf-8").read()
ici = source.find('__import__("jarvis_demandes_pc220").repondre')
verifier(ici > 0 and source.find("import jarvis_proche") > ici > source.find("Compréhension élargie impossible"),
         "branché après toutes les commandes connues, avant la commande « à un mot près »")
verifier("import jarvis_reglages_pc" not in source and "import jarvis_demandes_pc220" not in source,
         "aucun chargement au démarrage (rien de plus en mémoire tant qu'on ne s'en sert pas)")

# 5. une page précise des paramètres de Windows passe avant les règles plus anciennes (qui ouvraient les réglages de Jarvis)
def page(phrase, profil="adulte"):
    appels.clear()
    attentes.clear()
    with patch.object(P, "executer", faux_executer), patch.object(B, "profil", lambda: profil):
        return B.page_windows([phrase], attentes.append)


import jarvis_demandes175 as D175
for phrase, cible in (("ouvre les réglages d'affichage", "display"), ("montre les réglages du wifi", "network-wifi"),
                      ("ouvre les paramètres du son", "sound"), ("ouvre les paramètres du bluetooth", "bluetooth"),
                      ("ouvre les paramètres de l'alimentation", "powersleep"), ("ouvre les réglages de l'écran", "display")):
    verifier(page(phrase) is None and not appels, f"page ordinaire laissée à la commande de la 2.17 : « {phrase} »", appels)
    with patch.object(os, "startfile") as ouvre, patch.object(D175, "_reglages") as perso:
        r = D175.reglages(D175._simple(phrase))
        verifier(r and [a.args[0] for a in ouvre.call_args_list] == ["ms-settings:" + cible] and not perso.called,
                 f"la bonne page de Windows s'ouvre ({cible}), pas les réglages de Jarvis : « {phrase} »", (r, ouvre.call_args_list))
with patch.object(B, "_limite_connue", lambda brut: True):
    verifier(dire("efface tout le disque dur") is None and not appels, "un refus franc qui existait déjà garde la main")
for phrase in ("ouvre les options de connexion", "ouvre les applications installées"):
    verifier(page(phrase).startswith("Confirme par oui") and len(attentes) == 1, f"page sensible : seulement après « oui » : « {phrase} »")
    verifier("ne permettent pas" in page(phrase, "enfant") and not attentes, f"profil enfant : refusée : « {phrase} »")
for phrase in ("ouvre les réglages", "ouvre tes réglages", "ouvre mes réglages", "ouvre les réglages de jarvis", "ouvre les paramètres",
               "ouvre les options", "ouvre les paramètres de windows", "ouvre chrome", "mets la luminosité à 50", "active le bluetooth",
               "affiche le bureau", "ouvre le panneau de configuration", "quelle heure est-il", ""):
    verifier(page(phrase) is None and not appels, f"laissée aux commandes habituelles : « {phrase} »", appels)
ici = source.find('__import__("jarvis_demandes_pc220").page_windows')
verifier(0 < ici < source.find("Règles permanentes, jeux, et demandes vues dans les rapports") and ici > source.find("jarvis_protection_adulte.refus"),
         "les pages de Windows sont vérifiées tôt, après la protection des contenus et avant les autres commandes")


# --- « ouvre la page des rapports », « ouvre les options de Discord » (22/12/2026) ---
import jarvis_demandes as D
ouvertes = []
with patch.object(D, "_ouvrir_reglages", lambda page=None: ouvertes.append(page) or True):
    for phrase in ("ouvre la page des rapports", "Ouvre la page rapports.", "affiche la page des rapports", "va dans les réglages des rapports",
                   "montre-moi la page des rapports", "ouvre la section rapports", "je veux changer mes rapports",
                   "Jarvis, est-ce que tu peux m'ouvrir la page des rapports s'il te plaît ?", "ouvre la page des rapports de Jarvis",
                   "ouvre l’onglet des rapports dans tes réglages", "je veux modifier mon choix de rapports"):
        ouvertes.clear()
        with patch.object(B, "profil", lambda: "adulte"):
            r = B.pages_precises([phrase])
        verifier(ouvertes == ["Rapports"] and "page Rapports" in str(r), "page Rapports : " + phrase, (r, ouvertes))
    for phrase in ("ouvre la page des rapports de ventes", "ouvre le dossier des rapports", "ouvre les rapports", "lis-moi le rapport",
                   "fais-moi un rapport sur la page", "ouvre la page de Discord", "ouvre Discord", "ouvre les réglages de Jarvis",
                   "ouvre les réglages de Discord", "ouvre les options", "ouvre les options de Chrome", "ouvre les paramètres du son",
                   "n'ouvre pas la page des rapports", "comment ouvrir les options de Discord ?"):
        ouvertes.clear()
        with patch.object(B, "profil", lambda: "adulte"):
            r = B.pages_precises([phrase])
        verifier(r is None and not ouvertes, "garde son chemin habituel : " + phrase, (r, ouvertes))
    for qui in ("enfant", "invite"):
        ouvertes.clear()
        with patch.object(B, "profil", lambda qui=qui: qui):
            r = B.pages_precises(["ouvre la page des rapports"])
        verifier(r is None and not ouvertes, "page Rapports jamais ouverte ici pour : " + qui, r)
for phrase, mot in (("ouvre les options de Discord", "roue dentée"), ("ouvre les paramètres de Discord", "roue dentée"),
                    ("ouvre les options de Steam", "menu Steam"), ("ouvre les préférences de Spotify", "photo de profil"),
                    ("ouvre les options d'OBS", "options d'OBS"), ("affiche les options de VLC", "menu Outils")):
    for vous in (False, True):
        with patch.object(D, "_vous", lambda vous=vous: vous):
            r = B.pages_precises([phrase]) or ""
        verifier(mot in r and ("cliquez" in r or "ouvrez" in r) == vous, f"{phrase} ({'vous' if vous else 'tu'})", r)
commandes = open(os.path.join(RACINE, "jarvis_commandes.py"), encoding="utf-8").read()
verifier(commandes.index(".pages_precises(textes)") < commandes.index(".page_windows(textes, demander_confirmation)"),
         "Jarvis s'en sert avant les pages de Windows et la recherche Google")


# --- écarts relevés par la comparaison 2.19 -> 2.20 : ces phrases vont à l'assistant, comme avant (22/12/2026) ---
for phrase in ("fais-moi un compte rendu", "fais un compte rendu de la réunion", "crée un compte sur un site de cuisine",
               "connecte-moi sur le compte de maths", "déconnecte mon compte mail", "ajouter un autre compte", "changer de compte",
               "lance le compte de Netflix", "ouvre le gestionnaire de mots de passe", "donne-moi le mot de passe du wifi",
               "change le mot de passe du wifi", "change le mot de passe de ma boîte mail", "ouvre la fenêtre désinstaller Jarvis",
               "désinstallation : la note est lue", "le son", "son du PC", "des haut-parleurs",
               "pour ouvrir une application, dis par exemple ouvre le navigateur, ça marche avec toutes les applications, et pour en désinstaller une"):
    verifier(P.analyser(phrase) is None, "va à l'assistant : " + phrase, P.analyser(phrase))
for phrase, reglage in (("change le mot de passe de Windows", "mot_de_passe"), ("change mon mot de passe", "mot_de_passe"),
                        ("supprime le compte utilisateur", "comptes"), ("crée un compte administrateur", "comptes"),
                        ("modifie le compte Windows", "comptes"), ("change le compte du PC", "comptes"),
                        ("supprime mes fichiers", "suppression"), ("vide la corbeille", "suppression"),
                        ("désinstalle ce logiciel", "desinstallation"), ("désactive l'antivirus", "antivirus"),
                        ("coupe le pare-feu", "securite"), ("modifie le registre", "registre")):
    d = P.analyser(phrase) or {}
    verifier(d.get("reglage") == reglage and d.get("sensible"), "reste protégé : " + phrase, d)
for phrase in ("quel est le volume", "le son est coupé", "le volume"):
    d = P.analyser(phrase) or {}
    verifier(d.get("action") == "lire", "question sur le volume toujours comprise : " + phrase, d)
import re as _re
verifier(not any(_re.search(r"\b(?:ton|ta|tes|toi|tu|votre|vos|vous)\b", x) for x in P._REFUS.values()),
         "les refus ne mélangent pas « tu » et « vous »", list(P._REFUS.values()))

print(f"\n{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
