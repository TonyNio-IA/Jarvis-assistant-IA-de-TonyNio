# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : quand aucune IA ne peut répondre, Jarvis dit la VRAIE raison, et chaque raison a son message :
limite atteinte (quota), panne du service, Internet coupé, assistant injoignable, clé refusée, clé absente, accord pas
donné, compte non relié, compte gratuit. Au tutoiement comme au vouvoiement, sans mélange, et sans jamais dire la clé.
Comptes FICTIFS dans un dossier provisoire ; réseau SIMULÉ (aucune connexion) ; rien n'est envoyé."""
import os, re, socket, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_raisons_ia_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_assistants as A, jarvis_panne as P, jarvis_personnalite as PE
import jarvis_claude as j
j._MESSAGES_SUR_DISQUE = False                       # rien n'est gardé sur le disque pendant l'essai
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

verifier(os.path.abspath(A.FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "comptes d'assistants dans un dossier provisoire", A.FICHIER)
CLE = "cle-fictive-ZZ99-ne-pas-dire"
fournisseur = next((f for f, d in A.PAR_ID.items() if not d.get("sans_cle")), None)
def compte(**champs):
    c = {"id": "fictif-1", "fournisseur": fournisseur, "cle": CLE, "actif": True, "adresse": "https://exemple.invalid/v1"}
    c.update(champs)
    return c
def installer(comptes, consentement=True):
    d = A._vide()
    d["comptes"], d["consentement"] = comptes, consentement
    A.sauver(d)
dans = time.time() + 1800
ETATS = {
    "limite atteinte": ([compte(pause_jusqua=dans, derniere_erreur="limite atteinte")], True, "limite"),
    "service en panne": ([compte(pause_jusqua=dans, derniere_erreur="a un problème en ce moment")], True, "problème"),
    "injoignable": ([compte(pause_jusqua=dans, derniere_erreur="Impossible de joindre le service")], True, "injoignable"),
    "trop lent": ([compte(pause_jusqua=dans, derniere_erreur="met trop de temps")], True, "trop de temps"),
    "clé refusée": ([compte(actif=False, derniere_erreur="clé refusée")], True, "clé a été refusée"),
    "clé absente": ([compte(cle="")], True, "pas de clé"),
    "accord pas donné": ([compte()], False, "accord"),
}
TU = re.compile(r"\b(?:tes|ton|ta|tu|toi|dis|vérifie|(?<!je le )réessaie|redemande-moi|branche-le)\b", re.I)   # « je le réessaie » : Jarvis
VOUS = re.compile(r"\b(?:vos|votre|vous|dites|vérifiez|réessayez|redemandez-moi)\b", re.I)
messages = {}
for vous in (False, True):
    PE._regler(vous=vous)
    for nom, (comptes, accord, mot) in ETATS.items():
        installer(comptes, accord)
        j._derniers_messages.pop("raison_assistants", None)          # le message complet, comme la première fois
        brut = A.pourquoi_indisponible()
        texte = ""
        for _ in range(2):                               # le message complet n'est dit qu'une fois par heure
            t = j._raison_assistants(A)
            texte = t if len(t) > len(texte) else texte
        quoi = "vouvoiement" if vous else "tutoiement"
        verifier(mot in brut, f"{nom} : la raison est nommée", brut)
        verifier(CLE not in brut and CLE not in texte, f"{nom} ({quoi}) : la clé n'est jamais dite")
        verifier(bool(texte), f"{nom} ({quoi}) : un message est dit", texte)
        melange = (TU if vous else VOUS).findall(texte)
        verifier(not melange, f"{nom} ({quoi}) : pas de mélange tu / vous", (melange, texte))
        messages[(nom, vous)] = brut
verifier(len({messages[(n, False)] for n in ETATS}) == len(ETATS), "sept causes, sept raisons différentes")
installer([], True)
verifier(A.pourquoi_indisponible() == "" and j._raison_assistants(A) == "", "aucun assistant branché : pas de fausse raison (un autre message s'en charge)")
installer([compte()], True)
verifier(A.pourquoi_indisponible() == "", "un assistant prêt : aucune raison d'indisponibilité")
# compte Claude : trois états, quatre formes chacun, toutes différentes
formes = [t for textes in j._MSG_COMPTE.values() for t in textes]
verifier(len(set(formes)) == len(formes) == 12, "Claude : limite, compte non relié, compte gratuit — messages tous différents")
for etat, (tu_long, vous_long, tu_court, vous_court) in j._MSG_COMPTE.items():
    verifier(not VOUS.search(tu_long + tu_court) and not TU.search(vous_long + vous_court), f"Claude « {etat} » : pas de mélange tu / vous")
# Internet coupé ou service en panne (réseau simulé)
vraie = socket.create_connection
try:
    def coupe(*a, **k):
        raise OSError("réseau simulé coupé")
    class Ouverte:
        def __enter__(self): return self
        def __exit__(self, *a): return False
    socket.create_connection = coupe
    sans = [P.preciser(g, tu=True) for g in P._GENERIQUES]
    socket.create_connection = lambda *a, **k: Ouverte()
    avec = [P.preciser(g, tu=True) for g in P._GENERIQUES]
    avec_vous = [P.preciser(g, tu=False) for g in P._GENERIQUES]
finally:
    socket.create_connection = vraie
verifier(all("Internet ne répond pas" in t and "commandes de l'ordinateur marchent" in t for t in sans),
         "Internet coupé : dit, et les commandes locales restent annoncées comme possibles")
verifier(all("Internet marche" in t for t in avec) and not set(sans) & set(avec), "service de l'IA en panne ou lent : dit, distinct d'Internet coupé")
verifier(not any(TU.search(t) for t in avec_vous), "panne au vouvoiement : pas de mélange", [t for t in avec_vous if TU.search(t)])
verifier(P.preciser("Il est 8 heures.") == "Il est 8 heures.", "une réponse normale n'est jamais transformée en message de panne")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
