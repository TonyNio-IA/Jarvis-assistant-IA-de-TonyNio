# -*- coding: utf-8 -*-
"""2.23, lot 25 : réglages à la voix dans les deux sens (26, 41), demande écrite pendant qu'il parle (11), onglets de Vivaldi (89), mode enfant (157), onglet YouTube resté derrière (236). Bac à sable, rien ne s'ouvre."""
import contextlib, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_reglages_ui as R, jarvis_reglages_voix as V, jarvis_navigateur_voix as N, jarvis_pratique as P, jarvis_affichage as AF, jarvis_enfant as E, jarvis_fenetres as F, jarvis_voix
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))

# --- 26, 41 : chaque réglage oui/non, dans les deux sens, et vérifié pour de vrai
for q, cle, a in (("désactive la danse avec la musique", "danse", False), ("réactive la danse avec la musique", "danse", True), ("désactive le halo lumineux", "halo", False), ("active le halo lumineux", "halo", True), ("enlève les icônes des jauges", "icones", False), ("remets les icônes des jauges", "icones", True),
                  ("coupe les histoires à deux voix", "deux_voix", False), ("active les histoires à deux voix", "deux_voix", True)):
    r = dire(q); v(R.choix_actuel(cle) is a, f"« {q} »", r)
b = jarvis_voix.VOLUME_BIP; r = dire("baisse le volume du bip"); m = R.choix_actuel("volume_bip"); r2 = dire("augmente le volume du bip"); v(m < b and R.choix_actuel("volume_bip") > m, "le volume du bip, dans les deux sens", (b, m, R.choix_actuel("volume_bip"), r, r2))
r = dire("active le halo lumineux"); v("déjà" in r, "déjà activé : dit", r)
dire("désactive le halo lumineux"); r = dire("annule ta dernière action"); v(R.choix_actuel("halo") is True, "« annule ta dernière action »", r)
for q in ("ouvre Chrome", "mets de la musique", "arrête la musique", "baisse le son", "coupe la musique", "active le mode nuit", "baisse la luminosité", "coupe le micro", "active le mode enfant", "désactive les bips", "enlève le lait de la liste", "arrête la vidéo", "coupe internet", "active les rapports", "désactive l'envoi des rapports", "remets la musique", "baisse la voix",
          "coupe le son de la vidéo", "augmente le volume", "supprime mon rappel", "active le wifi", "enlève la note sur les piles", "arrête de me prévenir", "retire Paul de la liste", "allume la lumière du salon"):
    x = V.trouver(q); v(x is None, f"« {q} » : laissé", x)
v("gère ce PC" in V.commande("désactive le halo lumineux", enfant=True) and "gère ce PC" in V.commande("désactive le halo lumineux", invite=True), "ni enfant ni invité")
vus = []; R.demarrage_windows = lambda oui: vus.append(oui) or oui; r = dire("désactive le lancement avec windows"); r2 = dire("active le lancement avec windows"); v(vus == [False, True], "lancement avec Windows, dans les deux sens (simulé)", (vus, r, r2))

# --- 11
import importlib
S = open(os.path.join(bac.SOURCE, "jarvis_claude.py"), encoding="utf-8").read(); i = S.index("def _interruption_corps"); v(S.index("demandes_ecrites.empty()", i) < S.index("if rec_stop is None", i), "une demande écrite passe avant l'écoute du micro")

# --- 89
env = []; P.touches = lambda *k: env.append(k) or 2 * len(k); P._premiere_fenetre = lambda: 5
for nav, prec, suiv in (("vivaldi", (N.CTRL, 0x21), (N.CTRL, 0x22)), ("chrome", (N.CTRL, N.MAJ, 0x09), (N.CTRL, 0x09))):
    N._navigateur_devant = lambda nav=nav: nav; env.clear(); N._envoyer((N.CTRL, N.MAJ, 0x09), "x"); N._envoyer((N.CTRL, 0x09), "x"); v(env == [prec, suiv], f"onglets voisins dans {nav}", env)

# --- 157
E.actif = lambda: True; R._fenetre["ouverte"] = False; v(not AF._reglages_ouverts(), "réglages fermés : grand réacteur gardé"); R._fenetre["ouverte"] = True; v(AF._reglages_ouverts(), "réglages ouverts : vu"); R._fenetre["ouverte"] = False
c._pour_qui = lambda: "Zoé"; q = time.time() + 3600; c._lire_rappels = lambda strict=False: [{"quand": q, "message": "Rappel : appeler le garage"}, {"quand": q + 60, "message": "Rappel : cartable", "pour": "Zoé"}]
x = c.prochain_rappel(); v(x and "cartable" in x[2], "enfant : seulement ses rappels", x); E.actif = lambda: False; x = c.prochain_rappel(); v(x and "garage" in x[2], "adulte : comme avant", x)

# --- 236
class U:
    def __getattr__(s, n): return getattr(vrai, n)
    def IsWindow(s, h): return 1
    def GetForegroundWindow(s): return 7
vrai = F.user32; F.user32 = U(); F.premier_plan = lambda h: None; F._constate = lambda f, attente=1.5: True; F._touche = lambda *k: touches.append(k); touches = []; F.time.sleep, dodo = lambda s: None, F.time.sleep
F.fenetres = lambda: [(7, "motos - YouTube - Google Chrome", "chrome")]; F._programme = lambda h: "chrome"
F._texte = lambda h: "recettes - YouTube - Google Chrome"; c._annuler_confirmation(); x = F._fermer_onglet_nomme("youtube"); v("autre onglet" in x and c.confirmation_en_attente() and touches == [(0x11, 0x57)], "il en reste un : demandé", (x, touches)); c._annuler_confirmation()
F._texte = lambda h: "Google - Google Chrome"; x = F._fermer_onglet_nomme("youtube"); v(x == "Je ferme l'onglet youtube." and not c.confirmation_en_attente(), "plus aucun : rien demandé", x); F.time.sleep = dodo
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
