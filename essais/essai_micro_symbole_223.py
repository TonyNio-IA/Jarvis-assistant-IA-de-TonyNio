# -*- coding: utf-8 -*-
"""2.23 (demande de TonyNio, 23/12) : micro coupé, le message « Micro coupé, clic droit… » ne cache jamais le symbole du
micro barré : toutes les tailles, tous les réacteurs, et pendant un rappel qui sonne."""
import os, socket, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.environ.get("JARVIS_BAC_SOURCE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); os.chdir(tempfile.mkdtemp())
socket.socket.bind = lambda *a, **k: None; socket.socket.listen = lambda *a, **k: None
import jarvis_rapports as _rap; _rap.FICHIER = os.path.join(tempfile.mkdtemp(), "rapports.json")      # jamais le vrai fichier des rapports (il était créé sur un PC neuf)
import jarvis_reacteur as r, jarvis_affichage as A, jarvis_claude
r.FICHIER_POSITION = os.path.join(tempfile.mkdtemp(), "position.txt")
open(r.FICHIER_POSITION, "w").write("200,300,2")
aff = A.Affichage(r)
TEXTE = "Rappel : appeler le garage avant midi et confirmer le rendez-vous de demain"
jarvis_claude.micro_coupe = jarvis_claude.micro_total = True
aff._montrer = lambda *a, **k: None
rates, n, vus = [], 0, set()
A.DELAI_DISCRET = 10 ** 9
fin = time.time() + 3
while time.time() < fin:                                      # le réacteur finit d'apparaître
    r.etat_actuel = "veille"; aff.image(); time.sleep(1 / 60)
for astra in (False, True):
    for holo in (True, False):
        A.ASTRA, A.HOLO = astra, holo
        for echelle in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0):
            aff._echelle_voulue = lambda e=echelle: e
            for forme in (1.0, 0.0):
                for etat in ("veille", "rappel"):
                    r.etat_actuel = etat; r.texte_actuel = TEXTE if etat == "rappel" else ""; aff._fin_active = time.time() + 60
                    aff._alerte, aff._etat_prec = 0.0, "veille"      # l'alerte dure 5 secondes : chaque cas repart de zéro
                    for x in ("_boite_micro", "_rond_micro", "_boite_rappel"):
                        aff.__dict__.pop(x, None)
                    aff._forme = forme
                    aff.image()
                    n += 1
                    rond = getattr(aff, "_rond_micro", None)
                    boite = getattr(aff, "_boite_rappel" if etat == "rappel" else "_boite_micro", None)
                    ou = f"{'astra' if astra else 'horizon'} {'holo' if holo else 'simple'} x{echelle} forme {forme} {etat}"
                    if rond is None or (boite is None and etat == "veille"):
                        rates.append(ou + " : pas dessiné"); continue
                    vus.add((astra, holo, etat, boite is not None))
                    if boite is not None and boite.colliderect(rond):
                        rates.append(f"{ou} : le message {tuple(boite)} touche le symbole {tuple(rond)}")
                    if boite is not None and (boite.top < 0 or boite.left < 0 or boite.right > aff.w):
                        rates.append(f"{ou} : le message sort de la fenêtre {tuple(boite)}")
if not any(v[2] == "rappel" and v[3] for v in vus): rates.append(f"aucun rappel dessiné : k {aff._k} alerte {aff._en_alerte} naissance {aff._naissance} texte {bool(r.texte_actuel)}")
for x in rates[:30]:
    print("RATÉ", x)
print(f"{n - len(rates)} bons sur {n}")
sys.stdout.flush()
os._exit(1 if rates else 0)
