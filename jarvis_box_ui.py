# -*- coding: utf-8 -*-
"""JARVIS 2.19 : le guide « Relier ma box à Jarvis », pas à pas (box SFR, Livebox, Bbox).

Il explique où trouver le mot de passe d'administration de la box, le vérifie auprès de la box (une seule tentative
par clic) et le range dans le coffre de Windows. Le mot de passe n'est jamais affiché par défaut, jamais écrit dans un
fichier, jamais envoyé ailleurs qu'à la box. Se lance par la voix (« connecte-toi à la box »)."""
import os
import queue
import sys
import threading

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
import jarvis_box_locale as B  # noqa: E402

TITRE_FENETRE = "Jarvis - relier ma box"
OU_TROUVER = {
    "sfr": ("ÉTAPE 1 — Trouve le mot de passe de ta box SFR.\n"
            "Retourne la box : sur l'étiquette, cherche la « clé de sécurité » ou « clé Wi-Fi » (une longue suite de lettres "
            "et de chiffres). C'est aussi le mot de passe de la box, sauf si quelqu'un l'a changé.\n"
            "Si tu l'as changé : c'est celui que tu tapes sur la page http://monmodem (identifiant admin)."),
    "orange": ("ÉTAPE 1 — Trouve le mot de passe de ta Livebox.\n"
               "Regarde l'étiquette au dos ou sous la Livebox : cherche la « clé de sécurité » (clé Wi-Fi). Le mot de passe "
               "est fait de ses 8 PREMIERS caractères, sans espace, sauf si quelqu'un l'a changé.\n"
               "Si tu l'as changé : c'est celui que tu tapes sur la page http://livebox (identifiant admin)."),
    "bouygues": ("ÉTAPE 1 — Trouve le mot de passe de ta Bbox.\n"
                 "C'est le mot de passe d'administration que tu as choisi la première fois que tu as ouvert la page "
                 "https://mabbox.bytel.fr dans ton navigateur.\n"
                 "Si tu ne l'as jamais fait ou si tu l'as oublié : ouvre cette page, elle te propose de le créer ou de le "
                 "retrouver en appuyant sur un bouton de la Bbox."),
}
ETAPE_2 = ("ÉTAPE 2 — Tape ce mot de passe dans la case ci-dessous (attention aux majuscules), puis clique sur "
           "« Vérifier et enregistrer ». Je l'essaie une seule fois auprès de ta box, et s'il est bon je le range dans le "
           "coffre de Windows. Tu n'auras plus jamais à le redonner.")
REUSSI = ("C'est enregistré. Tu peux fermer cette fenêtre.\n\nTu peux maintenant me dire, par exemple :\n"
          "  • « Jarvis, redémarre la box » (je te demanderai de confirmer)\n"
          "  • « Jarvis, quels appareils sont connectés ? »\n"
          "  • « Jarvis, oublie le mot de passe de la box »")
ECHEC = ("La box n'a pas accepté ce mot de passe, ou elle ne répond pas. Vérifie trois choses :\n"
         "  1. ce PC est bien branché à ta box (Wi-Fi ou câble), pas à un partage de connexion ;\n"
         "  2. le mot de passe est tapé exactement comme sur l'étiquette (majuscules, pas d'espace) ;\n"
         "  3. si tu l'as changé un jour, c'est le nouveau qu'il faut.\n"
         "Attends une minute avant de réessayer : après plusieurs erreurs, une box se bloque quelques minutes.")


def fenetre(cle, boucle=True):
    import tkinter as tk
    f = tk.Tk()
    try:
        import jarvis_theme_fenetre
        C = jarvis_theme_fenetre.appliquer(f)
        jarvis_theme_fenetre.bandeau(f, C, "J A R V I S    /    BOX INTERNET")
    except Exception:
        C = {"FOND": "#14121c", "PANNEAU2": "#2a2638", "CREUX": "#0e0c14", "ENCRE": "#ffffff", "ACCENT": "#8b7cf6",
             "TEXTE": "#ece9f5", "DISCRET": "#9a94ad", "SURVOL": "#3a3550"}
        f.configure(bg=C["FOND"])
    f.title(TITRE_FENETRE)
    try:
        import jarvis_fenetre_adaptee as A
        A.geometrie(f, 680, 660, (420, 380))
    except Exception:
        f.geometry("680x660")
    police = ("Segoe UI", 11)
    nom = B.NOMS[cle]
    titre = tk.Label(f, text="Relier " + nom + " à Jarvis", font=("Segoe UI", 14, "bold"), anchor="w", justify="left",
                     bg=C["FOND"], fg=C["TEXTE"])
    titre.pack(fill="x", padx=16, pady=(14, 6))
    texte = tk.Label(f, text=OU_TROUVER[cle] + "\n\n" + ETAPE_2, font=police, anchor="nw", justify="left",
                     bg=C["FOND"], fg=C["TEXTE"], wraplength=620)
    texte.pack(fill="x", padx=16)
    f.bind("<Configure>", lambda e: texte.config(wraplength=max(300, f.winfo_width() - 40)))
    valeur = tk.StringVar()
    champ = tk.Entry(f, textvariable=valeur, font=police, show="•", bg=C["CREUX"], fg=C["TEXTE"],
                     insertbackground=C["TEXTE"], relief="flat")
    champ.pack(fill="x", padx=16, pady=(10, 6), ipady=4)
    statut = tk.Label(f, font=("Segoe UI", 10), anchor="nw", justify="left", bg=C["FOND"], fg=C["DISCRET"], wraplength=620,
                      text="Rien n'est modifié sur ta box pendant la vérification.")
    statut.pack(fill="both", expand=True, padx=16, pady=(4, 6))
    barre = tk.Frame(f, bg=C["FOND"])
    barre.pack(fill="x", padx=12, pady=12, side="bottom")
    resultats = queue.Queue()
    etat = {"occupe": False, "visible": False}

    def bouton(libelle, action, principal=False):
        return tk.Button(barre, text=libelle, font=police, command=action, padx=12, relief="flat", cursor="hand2",
                         bg=C["ACCENT"] if principal else C["PANNEAU2"], fg=C["ENCRE"] if principal else C["TEXTE"],
                         activebackground=C["SURVOL"], activeforeground=C["TEXTE"], disabledforeground=C["DISCRET"])

    def basculer():
        etat["visible"] = not etat["visible"]
        champ.config(show="" if etat["visible"] else "•")
        voir.config(text="Masquer" if etat["visible"] else "Afficher")

    def verifier():
        mot = valeur.get().strip()
        if etat["occupe"]:
            return
        if not mot:
            statut.config(text="Tape d'abord le mot de passe de la box dans la case.", fg=C["TEXTE"])
            return
        etat["occupe"] = True
        valider.config(state="disabled")
        statut.config(text="Je vérifie auprès de " + nom + "…", fg=C["DISCRET"])

        def travail():
            bon = B.verifier(cle, mot)
            range_ = False
            if bon:
                try:
                    import jarvis_coffre
                    range_ = jarvis_coffre.ranger(B.CIBLE, cle, mot)
                except Exception:
                    range_ = False
            resultats.put((bon, range_))
        threading.Thread(target=travail, daemon=True).start()
        f.after(150, fin)

    def fin():
        try:
            bon, range_ = resultats.get_nowait()
        except queue.Empty:
            f.after(150, fin)
            return
        etat["occupe"] = False
        valider.config(state="normal")
        valeur.set("")
        if bon and range_:
            statut.config(text=REUSSI, fg=C["TEXTE"])
        elif bon:
            statut.config(text="Le mot de passe est bon, mais Windows a refusé de le ranger dans son coffre. Réessaie.", fg=C["TEXTE"])
        else:
            statut.config(text=ECHEC, fg=C["TEXTE"])

    def oublier():
        try:
            import jarvis_coffre
            jarvis_coffre.retirer(B.CIBLE)
            statut.config(text="C'est fait : le mot de passe de la box n'est plus enregistré.", fg=C["TEXTE"])
        except Exception:
            statut.config(text="Je n'ai pas pu retirer le mot de passe du coffre de Windows.", fg=C["TEXTE"])

    bouton("Fermer", f.destroy).pack(side="left")
    bouton("Oublier le mot de passe", oublier).pack(side="left", padx=(8, 0))
    valider = bouton("Vérifier et enregistrer", verifier, True)
    valider.pack(side="right")
    voir = bouton("Afficher", basculer)
    voir.pack(side="right", padx=(0, 8))
    champ.bind("<Return>", lambda e: verifier())
    champ.focus_set()
    if boucle:
        f.mainloop()
    return f


def _deja_ouvert():
    try:
        import ctypes
        h = ctypes.windll.user32.FindWindowW(None, TITRE_FENETRE)
        if h:
            ctypes.windll.user32.ShowWindow(h, 9)
            ctypes.windll.user32.SetForegroundWindow(h)
            return True
    except Exception:
        pass
    return False


if __name__ == "__main__":
    choisie = sys.argv[1] if len(sys.argv) > 1 else ""
    if choisie in B.NOMS and not _deja_ouvert():
        fenetre(choisie)
