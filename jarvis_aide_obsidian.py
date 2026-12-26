# -*- coding: utf-8 -*-
"""Jarvis : « Comment utiliser Obsidian » (demandé le 30/11/2026).

Une fenêtre d'aide, à lire à son rythme, pour ceux qui ont fini de relier leurs notes : les deux notes de Jarvis, les
phrases à dire, les bases d'Obsidian, et comment modifier la mémoire de Jarvis et ses thèmes. Le texte défile, il tient
donc sur les petits écrans. S'ouvre depuis Réglages > Personnes > Comptes (bouton « Comment ça marche »), depuis la
dernière étape du guide, ou par la voix (« comment utiliser Obsidian »)."""
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TITRE_FENETRE = "Jarvis - comment utiliser Obsidian"

# (genre, texte) : "titre", "texte", "phrase" (ce qu'on dit à Jarvis), "point" (une étape, une astuce)
CONTENU = (
    ("titre", "Vos notes et le cerveau de Jarvis"),
    ("texte", "Dans votre coffre Obsidian, Jarvis s'occupe de deux choses :"),
    ("point", "La note du jour (une par jour, avec la date pour nom, par exemple « 2026-11-30 ») : ce que tu lui demandes "
              "de noter. Chaque ligne commence par l'heure."),
    ("point", "Le dossier « Mémoire de Jarvis » : son cerveau. Une note par thème (Famille et proches, Maison, Santé…), "
              "une note par personne ou chose dont il se souvient, et un journal de ce qu'il apprend chaque jour. C'est sa "
              "vraie mémoire : ce que vous y changez, il le sait aussitôt."),
    ("texte", "Vos autres notes vous appartiennent : Jarvis peut y chercher, mais il ne les modifie jamais."),

    ("titre", "Ce que vous pouvez dire à Jarvis"),
    ("phrase", "« Jarvis, note dans mes notes : rappeler le garage »"),
    ("phrase", "« Jarvis, cherche dans mes notes le garage »"),
    ("phrase", "« Jarvis, lis-moi ma note du jour »   ·   « Jarvis, ouvre ma note du jour »"),
    ("phrase", "« Jarvis, retiens que ma voiture est une Clio »   ·   « Jarvis, oublie que… »"),
    ("phrase", "« Jarvis, qu'est-ce que tu as retenu sur ma voiture ? »"),
    ("phrase", "« Jarvis, ouvre ta mémoire dans Obsidian »"),

    ("titre", "Les bases d'Obsidian"),
    ("point", "À gauche, la liste de vos notes et dossiers : cliquez sur une note pour l'ouvrir."),
    ("point", "Écrivez directement dans la note : Obsidian enregistre tout seul, il n'y a pas de bouton « Enregistrer »."),
    ("point", "Une ligne qui commence par « - » est un élément de liste. Un mot entre [[ ]] est un lien vers une autre "
              "note : cliquez dessus pour y aller."),
    ("point", "Ctrl+N : nouvelle note.   Ctrl+O : ouvrir une note par son nom.   Ctrl+Maj+F : chercher dans toutes les notes."),
    ("point", "Ctrl+E : passer de la lecture à l'écriture (et l'inverse)."),

    ("titre", "Voir le cerveau de Jarvis"),
    ("texte", "Ouvrez sa mémoire (bouton ci-dessous) : la page d'accueil liste ses thèmes, les personnes et choses qu'il "
              "connaît, et son journal."),
    ("point", "Vue graphique : cliquez sur « Ouvrir la vue graphique » dans la barre à gauche d'Obsidian. Chaque note est un "
              "point, chaque lien un trait : vous voyez toute la toile de ses souvenirs."),
    ("point", "Son cerveau grandit tout seul : chaque nouveau souvenir s'ajoute à son thème, reliez les personnes citées "
              "(« mon fils [[Léo]] ») et s'inscrit dans le journal du jour."),
    ("point", "Note d'une personne ou d'une chose : tout ce que Jarvis sait sur elle, avec le thème de chaque souvenir."),

    ("titre", "Modifier la mémoire de Jarvis"),
    ("texte", "Ouvrez une note de thème dans le dossier « Mémoire de Jarvis » :"),
    ("point", "Pour qu'il oublie quelque chose : effacez la ligne."),
    ("point", "Pour qu'il retienne quelque chose : ajoutez une ligne qui commence par « - », par exemple « - le plombier "
              "s'appelle Marc »."),
    ("point", "Pour corriger : modifiez la ligne. Jarvis oublie l'ancienne version et retient la nouvelle."),
    ("point", "Les notes des personnes et choses, la page d'accueil et le journal sont tenus par Jarvis : modifiez plutôt "
              "les notes de thème."),
    ("texte", "Jarvis attend quelques secondes après votre dernière modification avant de la lire : prenez votre temps."),

    ("titre", "Les thèmes"),
    ("texte", "Chaque note de thème est un thème. Jarvis range tout seul chaque souvenir dans le bon (une vingtaine : Moi, "
              "Santé, Famille, Animaux, Maison, Jardin, Véhicules, Argent et papiers, Courses, Voyages, Sport…)."),
    ("point", "Changer le thème d'un souvenir : coupez la ligne (Ctrl+X) et collez-la (Ctrl+V) dans une autre note de thème."),
    ("point", "Créer votre propre thème : créez une note dans le dossier « Mémoire de Jarvis », par exemple « Quartier », et "
              "mettez des lignes « - … » dedans."),
    ("point", "Renommer un thème : renommez simplement la note. Les souvenirs suivent."),
    ("point", "Thèmes créés par Jarvis : quand au moins trois souvenirs parlent de la même chose (par exemple la chorale), "
              "Jarvis crée tout seul une note « Chorale »."),
    ("point", "« Autre » : ce qui ne rentre dans aucun thème. Vous pouvez le déplacer où vous voulez."),

    ("titre", "Les prudences"),
    ("point", "Si une note de thème est supprimée par erreur, ou si beaucoup de lignes disparaissent d'un coup, Jarvis "
              "n'oublie rien : il réécrit les notes. Pour vraiment tout effacer, dites : « Jarvis, efface toute ta mémoire » "
              "(il demande confirmation)."),
    ("point", "Jarvis ne supprime jamais une note qu'il n'a pas créée. Ce qu'il retire va dans la corbeille d'Obsidian."),
    ("point", "Chaque profil de la maison a son propre dossier de mémoire. Rien n'est accessible en mode enfant ni en mode invité."),
    ("point", "Tout reste sur votre PC, dans votre coffre : rien n'est envoyé sur Internet."),
)


def fenetre(boucle=True):
    import tkinter as tk
    f = tk.Tk()
    import jarvis_theme_fenetre
    T = jarvis_theme_fenetre.appliquer(f)
    jarvis_theme_fenetre.bandeau(f, T, "J A R V I S    /    MÉMOIRE")
    import jarvis_fenetre_adaptee as A
    f.title(TITRE_FENETRE)
    A.geometrie(f, 720, 640, (440, 360))
    titre = tk.Label(f, text="Comment utiliser Obsidian avec Jarvis", font=("Segoe UI", 14, "bold"), anchor="w",
                     justify="left")
    titre.pack(fill="x", padx=16, pady=(14, 6))
    barre = tk.Frame(f)
    barre.pack(fill="x", padx=12, pady=12, side="bottom")
    message = tk.Label(f, text="", font=("Segoe UI", 10), fg=T["DISCRET"], anchor="w", justify="left", wraplength=400)
    message.pack(side="bottom", fill="x", padx=16)

    def ajuster(_evenement):
        for w in (titre, message):
            w.config(wraplength=max(300, f.winfo_width() - 40))
    f.bind("<Configure>", ajuster, add="+")
    cadre = tk.Frame(f)
    cadre.pack(fill="both", expand=True, padx=(16, 4))
    defil = A.ascenseur(cadre, T, None)
    defil.pack(side="right", fill="y")
    zone = tk.Text(cadre, wrap="word", width=1, height=1, bd=0, highlightthickness=0, padx=6, pady=4, cursor="arrow",
                   bg=T["FOND"], fg=T["TEXTE"], font=("Segoe UI", 11), yscrollcommand=defil.set, spacing1=2, spacing3=2)
    zone.pack(side="left", fill="both", expand=True)
    defil.config(command=zone.yview)
    zone.tag_configure("titre", font=("Segoe UI Semibold", 12), foreground=T["ACCENT"], spacing1=14, spacing3=4)
    zone.tag_configure("texte", lmargin1=0, lmargin2=0)
    zone.tag_configure("point", lmargin1=8, lmargin2=24)
    zone.tag_configure("phrase", lmargin1=8, lmargin2=8, foreground=T["ACCENT"])
    for genre, ligne in CONTENU:
        zone.insert("end", ("•  " if genre == "point" else "") + ligne + "\n", genre)
    zone.config(state="disabled")                  # à lire seulement
    f.bind_all("<MouseWheel>", lambda e: zone.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units"))

    def bouton(nom, action, principal=False):
        return tk.Button(barre, text=nom, font=("Segoe UI", 10), command=action, padx=10, relief="flat", cursor="hand2",
                         bg=T["ACCENT"] if principal else T["PANNEAU2"], fg=T["ENCRE"] if principal else T["TEXTE"],
                         activebackground=T["SURVOL"], activeforeground=T["TEXTE"])

    def ouvrir_memoire():
        """Ouvre simplement la note (cette fenêtre ne touche jamais à la mémoire : c'est le travail du Jarvis principal)."""
        try:
            import jarvis_obsidian as O
            import jarvis_obsidian_memoire as OM
            r = O.reglages()
            note = OM.chemin_note(r["dossier"]) if r["dossier"] else ""
            if r["actif"] and O.obsidian_installe() and note and os.path.exists(note):
                O.ouvrir_note(r["dossier"], note)
                message.config(text="")
                return
        except Exception as erreur:
            print("Aide Obsidian :", erreur)
        message.config(text="La mémoire va dans Obsidian seulement quand Obsidian est installé et relié à Jarvis.")

    def ouvrir_jour():
        try:
            import jarvis_obsidian as O
            r = O.reglages()
            if r["actif"] and os.path.isdir(r["dossier"]):
                chemin = O.note_du_jour(r["dossier"])
                os.makedirs(os.path.dirname(chemin), exist_ok=True)
                if O._dans(r["dossier"], chemin) and not os.path.exists(chemin):
                    open(chemin, "a", encoding="utf-8").close()
                O.ouvrir_note(r["dossier"], chemin)
                message.config(text="")
                return
        except Exception as erreur:
            print("Aide Obsidian :", erreur)
        message.config(text="Vos notes ne sont pas encore reliées : Réglages > Personnes > Comptes.")

    A.boutons(barre, gauche=(bouton("Ouvrir ma mémoire", ouvrir_memoire), bouton("Ouvrir ma note du jour", ouvrir_jour)),
              droite=(bouton("Fermer", f.destroy, True),))
    f.bind("<Prior>", lambda e: zone.yview_scroll(-1, "pages"))
    f.bind("<Next>", lambda e: zone.yview_scroll(1, "pages"))
    if not boucle:
        return f, zone
    f.mainloop()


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


def ouvrir():
    """Pour les Réglages, le guide et la voix : l'aide dans sa propre fenêtre."""
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, os.path.abspath(__file__)],
                     creationflags=_SANS_FENETRE, cwd=DOSSIER)


if __name__ == "__main__":
    if not _deja_ouvert():
        fenetre()
