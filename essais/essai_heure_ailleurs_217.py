# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : l'heure d'une grande ville calculée sur le PC, sans Internet (heure d'été comprise) ; formes
nouvelles (« l'heure à Londres », « il est quelle heure à … »). Internet est COUPÉ pour l'essai (urlopen refusé). Les dates
de changement d'heure de référence sont celles publiées (2026 : Europe 29 mars / 25 oct. ; États-Unis 8 mars / 1er nov.)."""
import calendar, contextlib, io, os, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_extras as X
RESEAU = []
def coupe(*a, **k):
    url = str(getattr(a[0], "full_url", a[0]))
    if "open-meteo" in url:          # seuls les appels de l'heure ailleurs comptent (la détection de la box, en fond, en fait d'autres)
        RESEAU.append(url)
    raise OSError("Internet coupé (essai)")
urllib.request.urlopen = coupe
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def utc(a, m, j, h=12, mn=0):
    return calendar.timegm((a, m, j, h, mn, 0))

cas = (("londres", utc(2026, 1, 15), 0), ("londres", utc(2026, 7, 15), 3600),
       ("paris", utc(2026, 3, 29, 0, 59), 3600), ("paris", utc(2026, 3, 29, 1, 0), 7200),
       ("paris", utc(2026, 10, 25, 0, 59), 7200), ("paris", utc(2026, 10, 25, 1, 0), 3600),
       ("new york", utc(2026, 3, 8, 6, 59), -5 * 3600), ("new york", utc(2026, 3, 8, 7, 0), -4 * 3600),
       ("new york", utc(2026, 11, 1, 5, 59), -4 * 3600), ("new york", utc(2026, 11, 1, 6, 0), -5 * 3600),
       ("sydney", utc(2026, 1, 15), 11 * 3600), ("sydney", utc(2026, 7, 15), 10 * 3600),
       ("tokyo", utc(2026, 7, 15), 9 * 3600), ("bombay", utc(2026, 7, 15), int(5.5 * 3600)),
       ("La Réunion", utc(2026, 7, 15), 4 * 3600))
for lieu, quand, attendu in cas:
    r = X.decalage_local(lieu, quand)
    verifier(r and r[1] == attendu, f"{lieu} le {time.strftime('%d/%m %H:%M', time.gmtime(quand))} UTC : {attendu // 3600 if attendu % 3600 == 0 else attendu / 3600} h", r)
verifier(X.decalage_local("Ouagadougou-sur-Mer") is None, "ville inconnue : pas de calcul local (Internet comme avant)")

def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""

for p, ville in (("l'heure à Londres", "Londres"), ("il est quelle heure à Tokyo", "Tokyo"),
                 ("quelle heure sera-t-il à Montréal", "Montréal"), ("donne-moi l'heure à Sydney", "Sydney")):
    del RESEAU[:]
    r = dit(p)
    verifier((f"{ville}, il est" in r) and not RESEAU, f"« {p} » sans Internet", (r, len(RESEAU)))
r = dit("quelle heure est-il à Ouagadougou-sur-Mer")
verifier("pour le moment" in r, "ville inconnue sans Internet : dit qu'il n'y arrive pas", r)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
