# -*- coding: utf-8 -*-
"""Essai du Tchat de Jarvis (créateur) v3 sur le FAUX relais (127.0.0.1:8768, vrai code du dépôt Google) : brouillon par PC,
compteur et limite de 1500 caractères, bulles, liste qui ne se redessine pas pour rien, envoi, raccourcis, petit écran.
Rien ne part vers le vrai dépôt."""
import importlib.machinery, importlib.util, os, shutil, subprocess, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")

dossier = tempfile.mkdtemp(prefix="chat_v3_")
rapports = os.path.join(dossier, "rapports")
os.makedirs(rapports)
os.environ.update(JARVIS_CHAT_RELAIS="http://127.0.0.1:8768/", JARVIS_CHAT_DOSSIER=dossier, JARVIS_CHAT_RAPPORTS=rapports)
node = subprocess.Popen(["node", r"C:\Jarvis\tests\faux_relais\serveur_tous.js", "8768", "graine"], cwd=r"C:\Jarvis\tests\faux_relais",
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
bons = ratés = 0


def verifie(nom, ok, detail=""):
    global bons, ratés
    if ok:
        bons += 1
        print("OK   ", nom)
    else:
        ratés += 1
        print("ECHEC", nom, detail)


try:
    ld = importlib.machinery.SourceFileLoader("cc", r"C:\Jarvis-Createur\chat_createur.pyw")
    sp = importlib.util.spec_from_loader("cc", ld)
    m = importlib.util.module_from_spec(sp)
    ld.exec_module(m)
    import tkinter as tk
    racine = tk.Tk()
    ma_cle, _ = m.cle()
    m.poster({"genre": "admin_init", "cle": ma_cle})            # la graine du faux relais se crée ici
    fen = m.Fenetre(racine, ma_cle)

    def pomper(secondes, jusqua=None):
        fin = time.time() + secondes
        while time.time() < fin:
            racine.update()
            time.sleep(0.03)
            if jusqua and jusqua():
                return True
        return bool(jusqua and jusqua())

    verifie("la liste arrive du dépôt", pomper(15, lambda: len(fen.conversations) >= 2), str(len(fen.conversations)))
    vis = fen.visibles()
    verifie("au moins 2 conversations visibles", len(vis) >= 2, str(len(vis)))
    a, b = vis[0]["pc"], vis[1]["pc"]

    # ----- un brouillon par PC : jamais le texte d'un PC dans un autre -----
    fen.selectionner(a)
    pomper(2)
    fen.reponse.insert("1.0", "brouillon pour A")
    fen.selectionner(b)
    pomper(2)
    verifie("PC B : la zone de réponse est vide (pas le texte de A)", fen.reponse.get("1.0", "end").strip() == "")
    fen.reponse.insert("1.0", "brouillon pour B")
    fen.selectionner(a)
    verifie("retour sur A : son brouillon est revenu", fen.reponse.get("1.0", "end").strip() == "brouillon pour A")
    fen.selectionner(b)
    verifie("retour sur B : son brouillon est revenu", fen.reponse.get("1.0", "end").strip() == "brouillon pour B")

    # ----- compteur et limite -----
    fen.reponse.delete("1.0", "end")
    fen.reponse.insert("1.0", "x" * 1600)
    fen.maj_compteur()
    verifie("compteur : « 1600 / 1500 »", "1600" in fen.compteur.cget("text") and "1500" in fen.compteur.cget("text"), fen.compteur.cget("text"))
    fen.envoyer()
    verifie("trop long : l'envoi est refusé et le texte gardé", "trop longue" in fen.etat.cget("text")
            and len(fen.reponse.get("1.0", "end").strip()) == 1600, fen.etat.cget("text"))
    fen.reponse.delete("1.0", "end")
    fen.maj_compteur()
    verifie("compteur vide quand rien n'est écrit", fen.compteur.cget("text") == "")

    # ----- bulles -----
    fen.selectionner(a)
    pomper(8, lambda: len(fen.messages) >= 1)
    verifie("une bulle par message", len(fen.bulles) == len(fen.messages) >= 1, f"{len(fen.bulles)} / {len(fen.messages)}")
    verifie("messages reçus alignés à gauche", bool(fen.fil.tag_ranges("G")))

    # ----- envoi d'une réponse -----
    avant = len(fen.messages)
    fen.reponse.delete("1.0", "end")
    fen.reponse.insert("1.0", "Réponse d'essai v3")
    fen.envoyer()
    verifie("envoi : « Réponse envoyée »", pomper(10, lambda: "Réponse envoyée" in fen.etat.cget("text")), fen.etat.cget("text"))
    pomper(6, lambda: len(fen.messages) > avant)
    verifie("ma réponse apparaît (+1 bulle, alignée à droite)", len(fen.messages) == avant + 1 and bool(fen.fil.tag_ranges("D")),
            f"{avant} -> {len(fen.messages)}")
    verifie("la zone de réponse est vidée après l'envoi", fen.reponse.get("1.0", "end").strip() == "")
    verifie("plus de brouillon gardé pour ce PC", a not in fen.brouillons)

    # ----- changer de PC pendant un envoi : le brouillon de l'autre PC n'est pas effacé -----
    fen.selectionner(b)
    fen.reponse.insert("1.0", "texte pour B")
    fen.brouillons.pop(b, None)
    fen.selectionner(a)
    fen.reponse.insert("1.0", "à envoyer à A")
    fen.envoyer()
    fen.selectionner(b)                                           # on change de PC tout de suite
    pomper(8, lambda: "Réponse envoyée" in fen.etat.cget("text"))
    verifie("envoi à A fini pendant qu'on est sur B : le texte de B est intact", fen.reponse.get("1.0", "end").strip() == "texte pour B",
            fen.reponse.get("1.0", "end").strip())

    # ----- la liste ne se redessine pas si rien n'a changé -----
    compte = {"n": 0}
    vrai = fen.remplir_liste

    def compteur_liste():
        compte["n"] += 1
        vrai()
    fen.remplir_liste = compteur_liste
    fen.liste_recue({"ok": True, "conversations": fen.conversations}, None)
    fen.liste_recue({"ok": True, "conversations": fen.conversations}, None)
    verifie("2 actualisations identiques : aucun redessin de la liste", compte["n"] == 0, str(compte["n"]))
    fen.conversations[0] = dict(fen.conversations[0], non_lus=(fen.conversations[0].get("non_lus") or 0) + 1)
    fen.liste_recue({"ok": True, "conversations": fen.conversations}, None)
    verifie("un changement : la liste est redessinée une fois", compte["n"] == 1, str(compte["n"]))
    fen.remplir_liste = vrai

    # ----- raccourcis -----
    fen.selectionner(a)
    fen.voisin(1)
    verifie("Ctrl+Bas : PC suivant", fen.choisi != a)
    fen.voisin(-1)
    verifie("Ctrl+Haut : retour au PC d'avant", fen.choisi == a)
    fen.recherche.set("zzzzzzz")
    verifie("recherche sans résultat : liste vide", fen.visibles() == [])
    champ_ok = fen.champ_recherche.bind("<Escape>") != ""
    verifie("Échap vide la recherche (raccourci présent)", champ_ok)
    fen.recherche.set("")

    # ----- en-tête et petit écran -----
    verifie("en-tête : nom du PC", fen.entete.cget("text").startswith("PC ") or bool(fen.entete.cget("text")))
    verifie("pastille d'état affichée", bool(fen.puce.cget("text").strip()))
    racine.geometry("760x520")
    pomper(1.5)
    verifie("petit écran 760×520 : bulles refaites à la bonne largeur",
            all(b_.winfo_reqwidth() <= racine.winfo_width() for b_ in fen.bulles), str(racine.winfo_width()))
    verifie("petit écran : bouton Envoyer visible", fen.b_envoyer.winfo_ismapped() and fen.b_envoyer.winfo_rooty() < racine.winfo_rooty() + racine.winfo_height())
    racine.destroy()
finally:
    node.terminate()
    shutil.rmtree(dossier, ignore_errors=True)

print(f"\nRÉSULTAT : {bons} bons, {ratés} ratés")
sys.exit(1 if ratés else 0)
