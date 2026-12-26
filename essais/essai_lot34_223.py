# -*- coding: utf-8 -*-
"""2.23, lot 34 : jeux Steam avec accord (385), aucune installation pour un enfant ou un invité (133), pages réservées (153).
Bibliothèque, catalogue et profils entièrement fictifs : rien n'est lancé, rien ne part sur Internet."""
import contextlib, io, os, sys, types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tkinter; VRAI_TK = tkinter.Tk
import bac_a_sable as b
c = b.c
import jarvis_steam as S, jarvis_demandes175 as D, jarvis_installation as I
ok = []
def v(cond, quoi):
    ok.append(bool(cond))
    if not cond: print("NON", quoi)
def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")
base = Path(b.DOSSIER) / "steam"; apps = base / "steamapps"
(apps / "common" / "Lune").mkdir(parents=True)
(apps / "appmanifest_515.acf").write_text('"appid" "515"\n"name" "Lune Rouge"\n"StateFlags" "4"\n"installdir" "Lune"\n', encoding="utf-8")
CATALOGUE = {"comete": ("Comète", "777", True), "comet": ("Comète", "777", False)}
with patch.object(c, "_dossier_steam", return_value=str(base)), patch.object(os, "startfile", create=True) as ouvrir, \
        patch.object(S, "_magasin", side_effect=lambda n: CATALOGUE.get(c._sans_accents(n.lower()))) as magasin, \
        patch.object(c.jarvis_enfant, "actif", return_value=False) as enfant, patch.object(c.jarvis_extras, "invite", return_value=False) as invite, \
        patch.object(D, "_premier_resultat", return_value=("Logiciel Fictif", "Fictif.Un")) as winget, patch.object(I, "installer") as installer, patch.object(I, "retirer") as retirer:
    def neuf():
        c._annuler_confirmation(); D._installation["id"] = None
        for m in (ouvrir, magasin, winget, installer, retirer): m.reset_mock()
    for phrase, mot, adresse in (
            ("installe Comète sur Steam", "installer Comète", "steam://install/777"),
            ("télécharge le jeu Comète sur steam", "installer Comète", "steam://install/777"),
            ("tu peux m'installer Comète avec Steam", "installer Comète", "steam://install/777"),
            ("installe comet sur steam", "plus proche", "steam://install/777"),
            ("désinstalle Lune Rouge de Steam", "désinstaller Lune Rouge", "steam://uninstall/515"),
            ("désinstalle Lune Rouge", "désinstaller Lune Rouge", "steam://uninstall/515"),
            ("je veux désinstaller le jeu lune rouge", "désinstaller Lune Rouge", "steam://uninstall/515"),
            ("mets à jour Lune Rouge sur Steam", "Lune Rouge", "steam://nav/games/details/515"),
            ("mets à jour le jeu Lune Rouge", "Lune Rouge", "steam://nav/games/details/515"),
            ("lance Lune Rouge", "lance Lune Rouge", "steam://rungameid/515"),
            ("lance Lune Rouge sur Steam", "lance Lune Rouge", "steam://rungameid/515")):
        neuf(); r = dit(phrase)
        v(mot in r and "?" in r and not ouvrir.called, phrase + " -> question : " + r)
        r = dit("oui")
        v([a.args[0] for a in ouvrir.call_args_list] == [adresse], phrase + " -> oui : " + str(ouvrir.call_args_list) + r)
        v(not any(m in r.lower() for m in ("est installé", "est désinstallé", "c'est fait", "est à jour")), "succès non vérifié : " + r)
        neuf(); dit(phrase); dit("non")
        v(not ouvrir.called, phrase + " -> non")
        neuf(); dit(phrase); enfant.return_value = True; dit("oui"); enfant.return_value = False
        v(not ouvrir.called, phrase + " -> le profil change avant le oui")
    neuf(); r = dit("installe Lune Rouge sur Steam"); v("déjà" in r and not c.confirmation_en_attente(), "déjà installé : " + r)
    neuf(); r = dit("installe Inconnu sur Steam"); v("titre exact" in r and not ouvrir.called, "inconnu : " + r)
    neuf(); r = dit("désinstalle Inconnu de Steam"); v("titre exact" in r and not ouvrir.called, "inconnu à retirer : " + r)
    neuf(); magasin.side_effect = OSError("sans Internet"); r = dit("installe Comète sur Steam"); v("bibliothèque" in r and not ouvrir.called, "sans Internet : " + r)
    dit("oui"); v([a.args[0] for a in ouvrir.call_args_list] == ["steam://nav/games"], "sans Internet, oui")
    for phrase in ("ouvre mes jeux steam", "mets à jour jarvis", "mets à jour windows", "mets-toi à jour", "désinstalle steam", "installe steam", "désinstalle jarvis"):
        neuf(); v(S.repondre(phrase) is None, "pas un jeu : " + phrase)
    # raccourci de jeu Steam sur le Bureau
    url = Path(b.DOSSIER) / "Lune.url"; url.write_text("[InternetShortcut]\nURL=steam://rungameid/515\n", encoding="utf-8")
    v(S.raccourci_steam(str(url)) == "515", "raccourci de jeu reconnu")
    url.write_text("[InternetShortcut]\nURL=https://exemple.fr/\n", encoding="utf-8"); v(S.raccourci_steam(str(url)) is None and S.raccourci_steam("C:\\x\\a.lnk") is None, "autres raccourcis laissés")
    # enfant et invité : aucune installation, ni avant ni après le « oui »
    for profil, nom in ((enfant, "enfant"), (invite, "invité")):
        profil.return_value = True
        for phrase in ("installe Comète sur Steam", "désinstalle Lune Rouge", "installe roblox", "installe-moi VLC", "tu peux installer discord", "je veux que tu installes minecraft", "désinstalle VLC", "installe chatgpt",
                       "télécharge le jeu Comète sur steam", "mets à jour Lune Rouge sur Steam"):
            neuf(); r = dit(phrase); r2 = dit("oui")
            v(not c.confirmation_en_attente() and not any(m.called for m in (ouvrir, magasin, winget, installer, retirer)), f"{nom} : {phrase} -> {r} / {r2}")
            v("profil" in r, f"{nom} : refus expliqué : {phrase} -> {r}")
        profil.return_value = False
    neuf(); r = dit("installe logiciel fictif"); v("?" in r, "adulte : la question est posée : " + r)
    enfant.return_value = True; r = dit("oui"); enfant.return_value = False
    v(not installer.called, "question à l'adulte, « oui » de l'enfant : " + r)
    neuf(); dit("installe logiciel fictif"); dit("oui")
    import time; time.sleep(0.3); v(installer.called, "adulte : l'installation marche toujours")
    # pages Rapports et Système
    import tkinter as tk, jarvis_reglages_pages as P
    racine = VRAI_TK(); racine.withdraw(); page = tk.Frame(racine)
    def vider():
        for w in page.winfo_children(): w.destroy()
    ui = types.SimpleNamespace(tk=tk, page=page, vider=vider, titre=lambda *a: tk.Label(page, text=a[0]).pack(), px=lambda n: n, jarvis_extras=c.jarvis_extras)
    textes = lambda: " ".join(str(w.cget("text")) for w in page.winfo_children() if w.winfo_class() == "Label")
    v(P.reserve_aux_adultes(ui, "Rapports") is False, "adulte : page ouverte")
    tk.Label(page, text="réglages visibles").pack()
    fin = time.time() + 1.9
    while time.time() < fin: racine.update(); time.sleep(0.02)
    v("réglages visibles" in textes(), "adulte : la page reste")
    enfant.return_value = True
    fin = time.time() + 2.2
    while time.time() < fin: racine.update(); time.sleep(0.02)
    v("réglages visibles" not in textes() and "mode enfant" in textes(), "la page déjà ouverte se ferme : " + textes())
    for f in (P.page_rapports,): f(ui); v("adulte" in textes() and len(page.winfo_children()) == 2, "page Rapports, enfant")
    enfant.return_value = False; invite.return_value = True; P.page_rapports(ui); v("adulte" in textes(), "page Rapports, invité"); invite.return_value = False
    with patch.object(c.jarvis_enfant, "actif", side_effect=OSError): v(P.reserve_aux_adultes(ui, "Système") is True, "dans le doute, fermée")
    racine.destroy()
    source = open(os.path.join(os.path.dirname(c.__file__), "jarvis_reglages_ui.py"), encoding="utf-8").read()
    i = source.index("    def page_systeme():"); v("reserve_aux_adultes" in source[i:i + 160], "page Système gardée")
print(sum(ok), "/", len(ok)); assert all(ok)
