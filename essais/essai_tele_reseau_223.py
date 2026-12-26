# -*- coding: utf-8 -*-
"""2.23 (n° 190) : télés Android TV et Google TV trouvées sur le réseau, sans Freebox. Tout est simulé : aucun réseau, aucune télé."""
import contextlib, io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
import jarvis_tele as T, jarvis_tele_reseau as R, jarvis_associer_tele as A, jarvis_freebox as FB
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
T.DOSSIER_CERT = tempfile.mkdtemp(); FB._lire = lambda *a, **k: None
appels = []; reseau = []
R._parcourir = lambda d: appels.append(d) or list(reseau)
def neuf(): R._memo.update(quand=0.0, liste=[]); T._memo.update(ip=None, quand=0.0); T._memos.clear()
neuf(); v(T.adresse() is None, "aucune télé : rien")
reseau[:] = [{"nom": "Télé du salon", "ip": "192.0.2.10"}]; neuf(); v(T.adresse() == "192.0.2.10", "une seule télé, sans Freebox : trouvée")
n = len(appels); T.adresse(); v(len(appels) == n, "gardée en mémoire : pas de nouvelle recherche"); T.adresse(forcer=True); v(len(appels) == n + 1, "recherche forcée")
reseau.append({"nom": "Bravia chambre", "ip": "192.0.2.11"}); neuf(); v(T.adresse() is None, "deux télés, aucun choix : Jarvis ne devine pas")
v(T.adresse(appareil="bravia chambre") == "192.0.2.11", "une télé nommée"); R.garder("Bravia chambre"); neuf(); v(R.choisie() == "Bravia chambre" and T.adresse() == "192.0.2.11", "le choix fait à l'association est retenu")
FB._lire = lambda *a, **k: [{"host_type": "freebox_pop", "primary_name": "Player", "l3connectivities": [{"af": "ipv4", "active": True, "addr": "192.0.2.99"}]}]; neuf(); n = len(appels)
v(T.adresse() == "192.0.2.99" and len(appels) == n, "avec une Freebox : exactement comme avant")
def boum(*a, **k): raise OSError("box absente")
FB._lire = boum; neuf(); v(T.adresse() == "192.0.2.11", "box muette : la recherche continue")
def casse(d): raise RuntimeError("réseau")
garde = R._parcourir; R._parcourir = casse; neuf(); v(T.adresse() is None, "recherche impossible : rien, pas de plantage"); R._parcourir = garde
# association : la liste, le choix, un mauvais numéro
import builtins
for rep, attendu in (("2", "192.0.2.11"), ("9", None), ("abc", None)):
    garde = builtins.input; builtins.input = lambda *_: rep
    with contextlib.redirect_stdout(io.StringIO()) as j: nom, ip = A._choisir_sur_le_reseau()
    builtins.input = garde; v(ip == attendu and "Télé du salon" in j.getvalue(), f"association, réponse « {rep} »", (nom, ip))
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
