# -*- coding: utf-8 -*-
"""2.17 (objectif 11) : « lance la série Lucifer sur Netflix » ouvre la recherche de Netflix (avant : rien, une recherche
Google, ou une proposition YouTube) ; jamais en mode enfant ; Spotify, Deezer et « lance Netflix » inchangés. Bac à sable :
le navigateur n'est pas ouvert (l'adresse est notée)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_web, jarvis_enfant
OUVERTES = []
jarvis_web.ouvrir_devant = lambda adresse, *a, **k: OUVERTES.append(adresse)
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del OUVERTES[:]
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", c.DERNIER_MODULE.get("nom", ""), list(OUVERTES)

CAS = [("Lance-moi la série Lucifer sur Netflix", "netflix.com/search?q=lucifer"),
       ("mets Lucifer sur Netflix", "netflix.com/search?q=lucifer"),
       ("regarde Stranger Things sur Netflix", "netflix.com/search?q=stranger%20things"),
       ("mets le film Inception sur Prime Video", "primevideo.com/search/?phrase=inception"),
       ("cherche Lucifer sur Netflix", "netflix.com/search?q=lucifer"),
       ("mets la Reine des neiges sur Disney plus", "disneyplus.com"),
       # inédites
       ("Jarvis, trouve-moi le documentaire Our Planet sur Netflix", "netflix.com/search?q=our%20planet"),
       ("lance l'épisode 3 de Wednesday sur Netflix", "netflix.com/search?q=3%20de%20wednesday"),
       ("mets The Boys sur amazon prime", "primevideo.com/search/?phrase=the%20boys")]
for p, adresse in CAS:
    r, m, o = dit(p)
    verifier(m == "service_video" and o and adresse in o[0] and ("tapez le titre" if "disney" in adresse else "choisissez") in r.replace("tape le", "tapez le"), f"« {p} » → {adresse}", (m, o, r))
r, m, o = dit("mets Daft Punk sur Spotify")
verifier(m == "musique" and o and "spotify.com/search" in o[0], "Spotify inchangé", (m, o))
r, m, o = dit("lance Netflix")
verifier(m != "service_video" and "Netflix" in r, "« lance Netflix » ouvre toujours Netflix", (m, r))
for p in ("regarde ça sur netflix", "mets netflix", "il y a quoi sur netflix"):
    r, m, o = dit(p)
    verifier(m != "service_video", f"« {p} » : pas une recherche de titre ({m or '-'})")
avant = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
try:
    r, m, o = dit("mets Lucifer sur Netflix")
    verifier(m != "service_video" and not any("netflix.com" in x for x in o),
             "mode enfant : jamais Netflix (le mode enfant garde YouTube Kids)", (m, o))
finally:
    jarvis_enfant.actif = avant
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
