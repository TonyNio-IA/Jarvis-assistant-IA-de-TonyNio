# -*- coding: utf-8 -*-
"""2.17 : « annule ça » sans cible n'envoie plus de touche (obj. 3) ; « télécharge le jeu X sur Steam » ne cherche plus dans
le catalogue de Windows (obj. 10) ; « ouvre un nouvel onglet dans Firefox » ne part que si Firefox est devant (obj. 9).
Clavier, navigateur et winget FICTIFS : aucune touche, aucun programme, aucun réseau."""
import contextlib, io, os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_pratique as PR, jarvis_permissions as PE, jarvis_demandes175 as D, jarvis_navigateur_voix as NV, jarvis_web as W
ok, frappes, winget = [], [], []
CTRL = 0x11
PR._plus_tard = lambda *codes, repetitions=1: frappes.append(codes)
PR.touches = lambda *codes, repetitions=1: (frappes.append(codes), 2 * len(codes))[1]
PR._premiere_fenetre = lambda: 101
devant = {"p": "chrome"}
W._programme_actif = lambda: devant["p"]
D._winget = lambda args, delai=40: (winget.append(args), type("R", (), {"stdout": "", "returncode": 1})())[1]
D._vous = lambda: False


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:320]})" if not cond else ""), flush=True)


def moteur(q):
    del frappes[:], winget[:], b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    return str(r[1]), [e for e in r[2] if "[Console]::OutputEncoding" not in e]


# 1. « annule ça » sans cible
for q in ["annule ça", "annule ca", "jarvis, annule ça.", "annuler ça", "annule cela"]:
    del frappes[:]
    r = PR.commande_raccourci(q)
    verifier(r and "rien en cours à annuler" in r and "contrôle Z" in r and not frappes, f"« {q} » : aucune touche, c'est dit", (r, frappes))
r, effets = moteur("annule ça")
verifier("Je n'ai rien envoyé" in r and not frappes and not any("SendInput" in e for e in effets), "moteur : « annule ça » → aucune touche envoyée", (r, effets, frappes))
PE._titulaire = lambda: ("fictif", "profil", "x")
PE._proprietaire_annulations = PE._titulaire()
defait = []
PE._annulations.append((time.time(), "action fictive", lambda: defait.append(1), False))
verifier(PE.annulable() is True, "une action de Jarvis encore annulable est vue, sans être défaite", defait)
del frappes[:]
r = PR.commande_raccourci("annule ça")
verifier(r and r.startswith("Annuler quoi ?") and "annule ta dernière action" in r and not frappes and not defait, "avec une action de Jarvis annulable : question, rien défait, aucune touche", (r, frappes, defait))
PE._annulations[-1] = (time.time() - PE.ANNULATION_S - 5, "action fictive", lambda: defait.append(1), False)
verifier(PE.annulable() is False, "une action trop ancienne n'est plus annulable")
PE._annulations.clear()
# les vraies annulations restent des ordres directs
for q in ["contrôle z", "fais contrôle z", "annule la frappe", "annule ce que j'ai fait", "annuler la dernière action"]:
    del frappes[:]
    r = PR.commande_raccourci(q)
    verifier(r == "J'ai demandé d'annuler." and frappes == [(CTRL, 0x5A)], f"« {q} » : Contrôle Z, inchangé", (r, frappes))
for q, mot in [("refais", "Je refais."), ("copie ça", "J'ai demandé de copier."), ("colle ça", "J'ai demandé de coller.")]:
    del frappes[:]
    r = PR.commande_raccourci(q)
    verifier(r == mot and len(frappes) == 1, f"« {q} » (inchangé)", (r, frappes))
verifier(PR.rapide("contrôle z") and not PR.commande_raccourci("annule le minuteur"), "« annule le minuteur » n'est pas un raccourci")

# 2. Un jeu demandé à son lanceur
for q, nom in [("télécharge le jeu fictif sur steam", "Steam"), ("installe Jeu Fictif sur Steam", "Steam"), ("installe-moi le jeu fictif depuis epic games", "Epic Games"),
               ("Jarvis, télécharge jeu fictif via gog", "GOG Galaxy"), ("installe le jeu fictif sur ubisoft connect", "Ubisoft Connect"),
               ("peux-tu installer jeu fictif sur battle.net", "Battle.net")]:
    del winget[:]
    r = D.commande(q)
    verifier(r and f"c'est {nom} qui le télécharge" in r and f"« ouvre {nom} »" in r and not winget, f"« {q} » : limite dite, catalogue non interrogé", (r, winget))
r, effets = moteur("télécharge le jeu fictif sur steam")
verifier(("c'est Steam qui le télécharge" in r or "Je ne trouve pas Steam sur ce PC" in r) and "catalogue" not in r and not winget and not effets, "moteur : aucun effet, aucune recherche winget", (r, effets, winget))
for q in ["installe programme fictif", "télécharge logiciel fictif sur mon pc", "installe steam"]:
    del winget[:]
    r = D.installer_programme(D._simple(q))
    verifier(r and "qui le télécharge" not in r, f"« {q} » : installation habituelle (recherche winget fictive), inchangée", (r, winget))
D._installation.update(id=None)
for q in ["ouvre steam", "lance le jeu fictif sur steam", "mets à jour steam"]:
    r = D.installer_programme(D._simple(q))
    verifier(r is None, f"« {q} » : pas une installation", r)

# 3. Nouvel onglet dans un navigateur nommé
for q, p, nom in [("ouvre un nouvel onglet dans firefox", "firefox", "Firefox"), ("nouvel onglet sur chrome", "chrome", "Chrome"),
                  ("ouvre-moi un nouvel onglet dans edge", "msedge", "Edge"), ("peux-tu ouvrir un nouvel onglet dans google chrome", "chrome", "Chrome")]:
    del frappes[:]
    devant["p"] = p
    r = NV.commande(q)
    attendu = f"J'ai demandé à {nom} d'ouvrir un nouvel onglet."
    if q.startswith("peux-tu ouvrir"):
        verifier(r is None or r == attendu, f"« {q} » : rien de faux", r)
        continue
    verifier(r == attendu and frappes == [(CTRL, 0x54)], f"{nom} devant : « {q} » → Contrôle T", (r, frappes))
for autre in ["chrome", "notepad", ""]:
    del frappes[:]
    devant["p"] = autre
    r = NV.commande("ouvre un nouvel onglet dans firefox")
    verifier(r and "Firefox n'est pas au premier plan" in r and r.endswith("Je n'ai rien envoyé.") and not frappes, f"« {autre or 'rien'} » devant : rien envoyé à un autre programme", (r, frappes))
del frappes[:]
devant["p"] = "chrome"
r = NV._envoyer((CTRL, 0x54), "d'ouvrir un nouvel onglet", attendu="firefox")
verifier("Firefox n'est pas au premier plan" in r and not frappes, "le navigateur change entre la vérification et l'envoi : rien envoyé", (r, frappes))
r, effets = moteur("ouvre un nouvel onglet dans firefox")
verifier("Firefox n'est pas au premier plan" in r and not frappes and not effets, "moteur : plus pris pour une application à ouvrir", (r, effets))
del frappes[:]
r = PR.commande_raccourci("nouvel onglet")
verifier(r == "Nouvel onglet." and frappes == [(CTRL, 0x54)], "« nouvel onglet » sans navigateur nommé (inchangé)", (r, frappes))
verifier(NV.commande("ouvre firefox") is None and NV.commande("ouvre un onglet de discussion dans teams") is None, "« ouvre firefox » n'est pas une demande d'onglet")
print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
