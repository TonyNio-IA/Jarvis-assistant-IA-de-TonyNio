# -*- coding: utf-8 -*-
"""2.23, lot 38 : le filtre qui retire la voix de Jarvis du micro (11) et les phrases courtes mal entendues (285).
Sons fabriqués par calcul : aucun micro, aucun haut-parleur, aucun enregistrement."""
import contextlib, io, os, sys, types
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import numpy as np
import jarvis_claude as J, jarvis_voix as V, jarvis_echo
ok = []
def v(cond, quoi, detail=""):
    ok.append(bool(cond)); print("ok  " if cond else "NON ", quoi, "|", detail)
def parole(graine, secondes, freq):
    """Un son qui change comme une voix : des syllabes, des hauteurs, des silences."""
    g = np.random.default_rng(graine); n = int(secondes * freq); t = np.arange(n) / freq; s = np.zeros(n)
    f0 = np.interp(t, np.arange(0, secondes + 1, .3), g.uniform(90, 230, len(np.arange(0, secondes + 1, .3)))); ph = np.cumsum(2 * np.pi * f0 / freq)
    for k in range(1, 28): s += np.sin(k * ph) * np.interp(t, np.arange(0, secondes + 1, .17), g.uniform(0, 1, len(np.arange(0, secondes + 1, .17))) ** 2) / k ** .6
    s += .3 * g.normal(size=n) * np.interp(t, np.arange(0, secondes + 1, .21), g.uniform(0, 1, len(np.arange(0, secondes + 1, .21))) ** 4)
    return s / np.abs(s).max() * np.interp(t, np.arange(0, secondes + 1, .25), g.choice([0, .4, 1, 1], len(np.arange(0, secondes + 1, .25))))
def scene(classe, niveau, retard, graine, voix=True):
    g = np.random.default_rng(graine); D = 8.0; joue = (parole(graine, D + 1, 24000) * 9000).astype(np.int16); h = np.zeros(2400); h[0] = 1; q = g.integers(30, 2400, 40); np.add.at(h, q, .4 * np.exp(-q / 700) * g.choice([-1, 1], 40))
    n = int(D * 16000); echo = np.convolve(np.interp(np.arange(n) * 1.5, np.arange(len(joue)), joue), h)[:n] * niveau; mic = np.concatenate((np.zeros(int(retard * 16)), echo))[:n] + g.normal(0, 20, n)
    moi = np.zeros(n); a = 5 * 16000
    if voix: moi[a:a + 16000] = parole(500 + graine, 1, 16000) * 6000
    mic = np.clip(mic + moi, -32768, 32767).astype(np.int16); R = classe(); t = [0.0]; vrai = V.time; V.time = types.SimpleNamespace(monotonic=lambda: t[0]); lu = 0; y = []
    try:
        for i in range(0, n, 1600):
            for k in (.03, .06, .09): t[0] = i / 16000 + k; fin = int((t[0] + .05) * 24000); R.ajouter(joue[lu:fin]); lu = fin
            t[0] = (i + 1600) / 16000; r = R.filtrer(mic[i:i + 1600].tobytes()); y.append(np.frombuffer(r, np.int16))
    finally: V.time = vrai
    y = np.concatenate(y).astype(float); return y, mic.astype(float), moi, a
Echo = jarvis_echo.ameliorer(V.ReferenceParole)
v(type(V._reference).__name__ == "Echo" and all(hasattr(V._reference, k) for k in ("blocs", "confirme", "indice", "ajouter", "filtrer")), "Jarvis utilise le nouveau filtre, avec la même interface")
gains = []
for k in range(5):
    y, m, moi, a = scene(Echo, .8, 60 + 45 * k, k); y0, *_ = scene(V.ReferenceParole, .8, 60 + 45 * k, k)
    z = slice(32000, a); d = lambda s: 10 * np.log10((s[z] ** 2).sum() / (m[z] ** 2).sum()); gains.append((d(y0), d(y)))
    p = slice(a, a + 16000); c0, c1 = np.corrcoef(moi[p], m[p])[0, 1], np.corrcoef(moi[p], y[p])[0, 1]
    v(len(y) == len(m) and d(y) < -4 and d(y) < d(y0) + .1, f"retard {60 + 45 * k} ms : la voix de Jarvis est retirée", f"avant {d(y0):.1f} dB, maintenant {d(y):.1f} dB")
    v(c1 > c0 - .02 and c1 > .7, f"retard {60 + 45 * k} ms : la voix de la personne reste", f"{c0:.2f} -> {c1:.2f}")
y, m, moi, a = scene(Echo, 0, 80, 9); v(np.array_equal(y, m), "au casque : le son du micro n'est pas touché")
R = Echo(); x = (parole(3, .1, 16000) * 5000).astype(np.int16).tobytes(); v(R.filtrer(x) == x, "Jarvis ne parle pas : son inchangé")
for d in (b"", b"\x00\x00", x[:500], bytes(3200)):
    R.ajouter(np.zeros(720, np.int16)); r = R.filtrer(d); v(len(r) == len(d), f"morceau de {len(d)} octets : ni erreur, ni perte")
R = Echo(); g = np.random.default_rng(1); erreurs = 0
for i in range(200):
    try:
        if i % 37 == 0: R.blocs.clear(); R.confirme = False; R.indice = None
        R.ajouter(g.integers(-32768, 32767, int(g.integers(0, 3000)), dtype=np.int16)); r = R.filtrer(g.integers(-32768, 32767, 1600, dtype=np.int16).tobytes()); erreurs += len(r) != 3200
    except Exception: erreurs += 1
v(not erreurs, "bruit au hasard, 200 morceaux : aucune erreur")
# ---- 285
def essai(deux, demande=None, derniere="", attente=False, ecrite=False):
    J.deux_ecoutes, J.derniere_reponse, J._demande_ecrite = list(deux), derniere, ecrite
    with patch.object(J.jarvis_commandes, "confirmation_en_attente", return_value=attente), patch.object(J.jarvis_accueil, "en_attente_de_reponse", return_value=False): return J._courte_incertaine(demande or deux[0])
v(essai(("Ferme Steam.", "on a dormi")), "aucun mot commun : Jarvis demande de répéter"); v(not essai(("Ferme Steam.", "on a dormi")), "la même phrase redite : acceptée")
J._courte_redite.update(texte="", quand=0)
for deux in (("Ouvre Spotify.", "ouvre spot y faille"), ("YouTube.", "you tube"), ("Stop.", "top"), ("Tais-toi.", "été"), ("Mets la musique douce ce soir.", "abricot"), ("Volume 50.", "allume"), ("Netflix.", "net fixe"), ("Au secours !", "eau")): v(not essai(deux), "laissée passer : " + deux[0])
for kw, quoi in (({"attente": True}, "une confirmation attendue"), ({"derniere": "Quel jeu ?"}, "une réponse à une question"), ({"ecrite": True}, "une demande écrite")): J._courte_redite.update(texte=""); v(not essai(("Violet.", "on a dormi"), **kw), quoi)
v(not essai(("Ferme Steam.",)), "une seule écoute : comme avant"); v(not essai(("Ferme Steam.", "on a dormi"), demande="autre phrase"), "les écoutes d'une autre demande ne comptent pas")
with contextlib.redirect_stdout(io.StringIO()) as s, patch.object(J, "parler", side_effect=lambda t, *a, **k: dites.append(t) or False), patch.object(J, "preparer_ecoute"), patch.object(J, "etat"), patch.object(J, "sous_titre"), patch.object(J, "rapport"), patch.object(J.jarvis_commandes, "commande_instantanee", side_effect=lambda *a, **k: faites.append(a) or "fait"):
    dites, faites = [], []; J._courte_redite.update(texte=""); J._demande_ecrite = False; J.derniere_reponse = ""; J.deux_ecoutes = ["Ferme Steam.", "on a dormi"]; J.derniers_textes = ["Ferme Steam."]; J._traiter_corps("Ferme Steam.", None)
v(not faites and dites and "répéter" in dites[0], "dans le vrai déroulement : rien n'est fait, Jarvis demande de répéter", str(dites))
print(sum(ok), "/", len(ok)); assert all(ok)
