# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : Internet et l assistant distant sont deux états, dits séparément sur question directe.
États simulés (aucun réseau, aucun assistant réel, aucune question envoyée)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:320]})" if not cond else ""), flush=True)


def moteur(q):
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    # seule lecture tolérée : la liste des programmes du menu Démarrer, que le moteur consulte (bloquée par le bac)
    return str(r[1]), [e for e in r[2] if "[Console]::OutputEncoding" not in e]


def fin():
    print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
    sys.stdout.flush()
    os._exit(0 if all(ok) else 1)


import jarvis_local as L, jarvis_assistants as A, jarvis_panne as PN
appels = []
ETAT = {"claude": False, "autre": False, "net": False}
L._claude_installe = lambda: ETAT["claude"]
A.disponible = lambda: ETAT["autre"]
PN.internet_ok = lambda delai=0.7: (appels.append("net"), ETAT["net"])[1]
L._internet = lambda: "Oui, tu es bien connecté à Internet." if ETAT["net"] else "Non, je n'arrive pas à joindre Internet. Vérifie ta box ou ton câble."


def dit(q):
    return L.commande(q, q)


CAS = [((False, False, True), "Aucun assistant n'est branché", "Internet marche."),
       ((False, False, False), "Aucun assistant n'est branché", "Internet ne répond pas non plus."),
       ((True, False, True), "Claude est branché et Internet marche.", "Je ne sais pas s'il répondra"),
       ((True, False, False), "Claude est branché, mais Internet ne répond pas", "Les commandes de l'ordinateur marchent toujours"),
       ((False, True, True), "Un assistant de secours est branché et Internet marche.", "je te dirai pourquoi"),
       ((False, True, False), "Un assistant de secours est branché, mais Internet ne répond pas", "pour l'instant")]
for (cl, au, net), debut, suite in CAS:
    ETAT.update(claude=cl, autre=au, net=net)
    r = dit("est-ce que ton assistant marche")
    verifier(r and debut in r and suite in r, f"assistant={cl or au}, internet={net} → « {debut} »", r)
ETAT.update(claude=True, autre=False, net=True)
r = dit("est-ce que ton assistant marche")
verifier("marche bien" not in r and "Oui" not in r, "jamais de réussite annoncée sans l'avoir vérifiée", r)
for q in ["est-ce que ton assistant marche", "ton ia fonctionne", "est-ce que claude est disponible", "l'assistant distant répond", "tu es relié à une ia",
          "est-ce que tu as un assistant", "Jarvis, est-ce que l'intelligence artificielle est branchée ?", "es-tu connecté à claude", "gemini marche encore"]:
    r = dit(q)
    verifier(r and "branché" in r, f"« {q} » : état de l'assistant", r)
for net, mot in [(True, "Oui, tu es bien connecté"), (False, "Non, je n'arrive pas à joindre Internet")]:
    ETAT.update(net=net)
    for q in ["est-ce que tu as internet", "tu es connecté à internet", "as-tu accès à internet", "tu es en ligne"]:
        r = dit(q)
        verifier(r and mot in r and "assistant" not in r, f"internet={net} : « {q} » → Internet seul", r)
ETAT.update(claude=False, autre=False, net=False)
for q, mot in [("est-ce que tu as internet", "Non, je n'arrive pas à joindre Internet"), ("est-ce que ton assistant marche", "Aucun assistant n'est branché")]:
    r, effets = moteur(q)
    verifier(mot in r and not effets, f"moteur : « {q} » → réponse locale, aucune action", (r, effets))
import jarvis_enfant as E
reel = E.actif
E.actif = lambda: True
r = L._etat_assistant()
verifier("Avec ce profil, je n'utilise aucun assistant" in r, "profil enfant : aucun assistant, dit", r)
E.actif = reel
for q in ["mon assistant social est en retard", "l'ia va-t-elle remplacer les humains", "c'est quoi une ia", "ouvre claude", "est-ce que la box marche", "tu as vu internet hier"]:
    r = dit(q)
    verifier(not r or "branché" not in r, f"« {q} » : pas pris pour une question d'état", r)

# le micro : autorisation de Windows lue (simulée ici), jamais modifiée
for etat, mot in [("refuse", "Windows bloque le micro"), ("autorise", "Windows autorise le micro"), (None, "Je n'arrive pas à lire")]:
    L.lecture_confidentialite_micro = lambda e=etat: e
    r = dit("est-ce que mon micro est coupé")
    verifier(r and mot in r, f"confidentialité « {etat} » → « {mot} »", r)
L.lecture_confidentialite_micro = lambda: "autorise"
for q in ["est-ce que le micro est bloqué", "est-ce que windows bloque mon micro", "dis-moi si mon micro est autorisé"]:
    r = dit(q)
    verifier(r and "Windows autorise le micro" in r, f"« {q} »", r)
L.lecture_confidentialite_micro = None
r = dit("est-ce que mon micro est coupé")
verifier(r and "Je n'arrive pas à lire" in r, "en essai, sans valeur simulée : le vrai Windows n'est pas lu", r)
for q in ["coupe le micro", "mon micro est coupé", "active le micro"]:
    r = dit(q)
    verifier(not r or "Confidentialité" not in r, f"« {q} » : pas pris pour la question", r)
fin()
