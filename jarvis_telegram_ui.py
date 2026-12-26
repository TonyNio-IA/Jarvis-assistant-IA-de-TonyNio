# -*- coding: utf-8 -*-
"""Jarvis 2.05 : le guide « Parler à Jarvis depuis ton téléphone (Telegram) », une étape par écran.

Ouvrir BotFather, créer son robot, copier la clé, la coller (Jarvis repère tout seul une clé copiée), envoyer le code de
liaison, puis le mode d'emploi. La clé va directement dans le coffre de Windows ; elle n'est jamais affichée en clair
par défaut, ni écrite dans un fichier. Se lance par la voix (« connecte Telegram ») ou depuis les Réglages."""
import os
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
import jarvis_telegram as T  # noqa: E402

_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_MOTIF_CLE = re.compile(r"\b\d{5,15}:[A-Za-z0-9_-]{30,}\b")
TITRE_FENETRE = "Jarvis - Telegram, parler à Jarvis depuis votre téléphone"
PAGES = ("accueil", "botfather", "creer", "copier", "coller", "relier", "fin")
NB_ETAPES = 5

TEXTES = {
    "accueil": ("Parler à Jarvis depuis votre téléphone",
                "Avec Telegram, vous pouvez écrire à Jarvis ou lui envoyer un vocal de n'importe où, même loin de la maison. "
                "Il vous répond par écrit.\n\n"
                "Ce qu'il faut :\n"
                "  • l'application Telegram sur votre téléphone (gratuite, sur l'App Store ou Google Play), avec un compte ;\n"
                "  • ce PC allumé, avec Jarvis lancé : c'est lui qui répond.\n\n"
                "Vous allez créer votre propre petit robot Telegram (2 minutes, gratuit). Jarvis n'obéira qu'à votre compte, et "
                "avant de faire quoi que ce soit, il vous demandera toujours de confirmer."),
    "botfather": ("Étape 1 sur 5 : ouvrez BotFather",
                  "Sur votre téléphone, ouvrez Telegram.\n\n"
                  "1. Touchez la loupe (recherche) et écrivez : BotFather\n"
                  "2. Choisissez « BotFather » avec la coche bleue ✔ à côté du nom. C'est le compte officiel de Telegram : "
                  "méfiez-vous des imitations sans coche.\n"
                  "3. Touchez « Démarrer » (ou « Start ») en bas de la conversation.\n\n"
                  "BotFather écrit en anglais : je vous traduis ses messages à l'étape suivante."),
    "creer": ("Étape 2 sur 5 : créez votre robot",
              "Dans la conversation avec BotFather :\n\n"
              "1. Écrivez /newbot et envoyez-le.\n"
              "2. Il demande « How are we going to call it? » (comment l'appeler ?) : écrivez un nom, par exemple "
              "Jarvis de Marie, et envoyez.\n"
              "3. Il demande un « username » : un identifiant sans espace qui doit finir par bot, par exemple "
              "JarvisDeMarie_bot. Envoyez-le.\n"
              "   S'il répond « Sorry, this username is already taken » (déjà pris), essayez une variante, par exemple "
              "JarvisMarie2026_bot.\n\n"
              "Quand il répond « Done! Congratulations… », c'est gagné : passez à l'étape suivante."),
    "copier": ("Étape 3 sur 5 : copiez la clé de votre robot",
               "Dans le message « Done! » de BotFather, il y a une longue ligne qui ressemble à :\n"
               "    123456789:AAHk3…(des lettres et des chiffres)\n"
               "C'est la clé de votre robot. Ne la donnez jamais à personne : elle permet de commander votre robot.\n\n"
               "Il faut l'amener sur ce PC. Le plus simple :\n"
               "  • si vous avez Telegram sur ce PC (application ou web.telegram.org) : ouvrez la conversation avec "
               "BotFather et cliquez une fois sur la clé, elle est copiée ;\n"
               "  • sinon, sur le téléphone, touchez la clé pour la copier, puis envoyez-la-vous par mail et copiez-la "
               "sur ce PC (supprimez ce mail ensuite).\n\n"
               "Dès qu'elle est copiée (Ctrl+C), passez à l'étape suivante : je la repère toute seule."),
    "coller": ("Étape 4 sur 5 : donnez la clé à Jarvis",
               "Collez la clé ici (bouton « Coller la clé », ou Ctrl+V dans le champ), puis cliquez sur « Vérifier ».\n"
               "Jarvis la vérifie auprès de Telegram et la range dans le coffre de Windows : elle reste sur ce PC."),
    "relier": ("Étape 5 sur 5 : reliez votre compte",
               "Dernière chose : dire à Jarvis que c'est TON compte Telegram qui commande.\n\n"
               "Sur ton téléphone, dans Telegram, ouvrez votre robot (cherchez son identifiant ci-dessous, ou touchez le lien "
               "t.me/… dans le message de BotFather), touchez « Démarrer », puis envoyez-lui ce code :"),
    "fin": ("C'est prêt !",
            "Jarvis est relié à ton Telegram. Pour lui parler, ouvre la conversation avec ton robot :\n\n"
            "  • écris ta demande, comme tu me la dirais à la maison (« quelle heure est-il », « mets le volume à 30 % ») ;\n"
            "  • ou envoie un vocal : je l'écoute sur ce PC et je t'écris ce que j'ai compris.\n\n"
            "Avant de faire quoi que ce soit, je te demande toujours de confirmer (bouton ✅ Confirmer ou « oui » écrit). "
            "Je te réponds par écrit, et je ne parle pas à la maison pendant ce temps.\n\n"
            "Ce PC doit rester allumé avec Jarvis lancé. Pour tout arrêter : Réglages, rubrique Personnes, page "
            "Comptes, carte Telegram (ou dis « Jarvis, déconnecte Telegram »)."),
    "deja": ("Telegram est déjà relié",
             "Jarvis répond déjà à votre compte Telegram{robot}.\n\n"
             "Vous pouvez le laisser comme ça, le déconnecter (la clé est retirée du coffre de Windows), ou relier un "
             "autre robot ou un autre compte (on refait les étapes)."),
}


def _norm(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def cle_dans(texte):
    """La clé d'un robot Telegram trouvée dans un texte copié (le message entier de BotFather convient aussi)."""
    m = _MOTIF_CLE.search(str(texte or ""))
    return m.group(0) if m and T.cle_valide(m.group(0)) else ""


def deja_relie():
    try:
        return bool(T.proprietaire() and T.cle())
    except Exception:
        return False


class Guide:
    """L'état du guide, sans fenêtre (les essais le pilotent directement)."""

    def __init__(self):
        self.i = 0
        self.cle = ""
        self.message = ""
        self.robot = ""
        self.code = ""
        self.verification = False      # une vérification de la clé est en cours
        self.relie = False
        self.page_deja = deja_relie()

    @property
    def page(self):
        return "deja" if self.page_deja else PAGES[self.i]

    def peut_avancer(self):
        if self.page == "coller":
            return T.cle_valide(self.cle) and not self.verification
        if self.page == "relier":
            return self.relie
        return True

    def suivant(self):
        if self.page_deja:
            return False
        if self.page in ("coller", "relier") and not self.peut_avancer():
            return False
        if self.i < len(PAGES) - 1:
            self.i += 1
            self.message = ""
            return True
        return False

    def retour(self):
        if self.page_deja or self.i == 0 or self.page in ("relier", "fin"):
            return False               # après la vérification, on ne revient pas en arrière (la clé est rangée)
        self.i -= 1
        self.message = ""
        return True

    def recommencer(self):
        """« Relier un autre robot ou un autre compte » : on repart de l'étape 1."""
        self.page_deja, self.i, self.cle, self.message = False, 1, "", ""

    def verifier(self):
        """Vérifie la clé auprès de Telegram (appel bloquant : à lancer dans un fil). Renvoie (bon, message)."""
        valeur = self.cle.strip()
        if not T.cle_valide(valeur):
            return False, ("Ce n'est pas une clé de BotFather : elle ressemble à 123456789:AAH… (des chiffres, "
                           "deux-points, puis une longue suite de lettres et de chiffres).")
        try:
            robot = T.appel("getMe", la_cle=valeur, delai=15) or {}
        except T.ErreurTelegram as e:
            if e.code in (401, 404):
                return False, "Telegram refuse cette clé : vérifiez que vous avez copié toute la ligne, sans rien d'autre."
            return False, "Telegram ne répond pas : vérifiez la connexion Internet de ce PC, puis réessayez."
        if not T.ranger_cle(valeur):
            return False, "Windows a refusé de ranger la clé dans son coffre. Réessayez, ou redémarrez le PC."
        self.robot = robot.get("username") or ""
        T._ecrire(actif=False, proprietaire=None, chat=None, offset=None, robot=self.robot)
        self.code = T.nouveau_code()
        return True, ""


def attendre_liaison(arret, quand_relie, quand_expire):
    """Lit les messages du robot jusqu'au bon code (ou l'expiration). Bloquant : à lancer dans un fil."""
    fin = time.time() + T.CODE_VALIDE_S
    while not arret.is_set() and time.time() < fin:
        params = {"timeout": 10, "allowed_updates": ["message"]}
        offset = T.reglages().get("offset")
        if offset:
            params["offset"] = int(offset)
        try:
            liste = T.appel("getUpdates", params, delai=20) or []
        except T.ErreurTelegram:
            arret.wait(3)                  # pas d'Internet, ou Jarvis lisait encore (il s'arrête tout seul)
            continue
        for maj in liste:
            T._ecrire(offset=int(maj.get("update_id", 0)) + 1)
            if T.lier_si_code(maj.get("message") or {}):
                T.envoyer("C'est relié ! Je n'obéirai qu'à ce compte Telegram.\n\n" + T.AIDE)
                quand_relie()
                return
    if not arret.is_set():
        quand_expire()


def fenetre(boucle=True):
    import tkinter as tk
    f = tk.Tk()
    try:
        import jarvis_theme_fenetre
        C = jarvis_theme_fenetre.appliquer(f)
        jarvis_theme_fenetre.bandeau(f, C, "J A R V I S    /    TELEGRAM")
    except Exception:
        C = {"FOND": "#14121c", "PANNEAU2": "#2a2638", "CREUX": "#0e0c14", "ENCRE": "#ffffff", "ACCENT": "#8b7cf6",
             "TEXTE": "#ece9f5", "DISCRET": "#9a94ad", "SURVOL": "#3a3550"}
    import jarvis_fenetre_adaptee as A
    f.title(TITRE_FENETRE)
    A.geometrie(f, 680, 600, (420, 400))
    g = Guide()
    police = ("Segoe UI", 11)
    titre = tk.Label(f, font=("Segoe UI", 14, "bold"), anchor="w", justify="left")
    titre.pack(fill="x", padx=16, pady=(14, 6))
    barre = tk.Frame(f)
    barre.pack(fill="x", padx=12, pady=14, side="bottom")
    defilant = A.Defilant(f, C)
    defilant.pack(fill="both", expand=True, padx=(16, 4))
    texte = tk.Label(defilant.contenu, font=police, anchor="nw", justify="left")
    texte.pack(fill="x")
    zone = tk.Frame(defilant.contenu)
    zone.pack(fill="x", pady=6)
    defilant.suivre(texte)
    f.bind("<Configure>", lambda e: titre.config(wraplength=max(300, f.winfo_width() - 40)))
    a_faire = queue.Queue()
    arret = threading.Event()
    var_cle = tk.StringVar()
    etat = {"visible": False, "dernier_presse_papiers": "", "attente_lancee": False, "page": None}
    widgets = {}

    def bouton(parent, nom, action, principal=False, etat_b="normal"):
        return tk.Button(parent, text=nom, font=police, command=action, padx=12, relief="flat", cursor="hand2", state=etat_b,
                         bg=C["ACCENT"] if principal else C["PANNEAU2"], fg=C["ENCRE"] if principal else C["TEXTE"],
                         activebackground=C["SURVOL"], activeforeground=C["TEXTE"], disabledforeground=C["DISCRET"])

    def fermer():
        arret.set()
        f.destroy()

    def dessiner():
        for w in list(zone.winfo_children()) + list(barre.winfo_children()):
            w.destroy()
        p = g.page
        t, corps = TEXTES[p]
        titre.config(text=t)
        if p == "deja":
            robot = T.reglages().get("robot")
            corps = corps.format(robot=f" (robot @{robot})" if robot else "")
        texte.config(text=corps + (("\n\n" + g.message) if g.message else ""))
        if p == "coller":
            widgets["champ"] = tk.Entry(zone, textvariable=var_cle, font=police, width=1,
                                        show="" if etat["visible"] else "•", bg=C["CREUX"], fg=C["TEXTE"],
                                        insertbackground=C["TEXTE"], relief="flat")
            widgets["champ"].pack(fill="x", ipady=4, pady=(2, 8))
            rang = tk.Frame(zone)
            rang.pack(fill="x")
            A.boutons(rang, gauche=(bouton(rang, "Coller la clé", coller, True),
                                    bouton(rang, "Masquer" if etat["visible"] else "Afficher", basculer_vue)))
            widgets["statut"] = tk.Label(zone, font=("Segoe UI", 10), fg=C["DISCRET"], anchor="w", justify="left")
            widgets["statut"].pack(fill="x", pady=(8, 0))
            defilant.suivre(widgets["statut"])
            majstatut()
        elif p == "relier":
            tk.Label(zone, text=" ".join(g.code), font=("Consolas", 24, "bold"), fg=C["ACCENT"]).pack(anchor="w", pady=(4, 2))
            if g.robot:
                tk.Label(zone, text=f"Votre robot : @{g.robot}", font=police, fg=C["TEXTE"]).pack(anchor="w")
            widgets["statut"] = tk.Label(zone, font=("Segoe UI", 10), fg=C["DISCRET"], anchor="w", justify="left",
                                         text="✔ C'est relié !" if g.relie else
                                         "J'attends votre message… (le code est valable 15 minutes)")
            widgets["statut"].pack(fill="x", pady=(8, 0))
            defilant.suivre(widgets["statut"])
            if not etat["attente_lancee"]:
                etat["attente_lancee"] = True
                threading.Thread(target=attendre_liaison, args=(arret, lambda: a_faire.put(relie),
                                                                lambda: a_faire.put(expire)), daemon=True).start()
        if etat["page"] != p:               # nouvelle étape : on la lit depuis le début
            etat["page"] = p
            defilant.haut()
        if p == "deja":
            A.boutons(barre, gauche=(bouton(barre, "Déconnecter Telegram", deconnecter),),
                      droite=(bouton(barre, "Fermer", fermer, True),
                              bouton(barre, "Relier un autre compte", lambda: (g.recommencer(), dessiner()))))
            return
        if p == "fin":
            A.boutons(barre, droite=(bouton(barre, "Fermer", fermer, True),))
            return
        libelle = {"accueil": "Commencer", "coller": "Vérifier"}.get(p, "Suivant")
        b = bouton(barre, libelle, avancer, True, "normal" if g.peut_avancer() else "disabled")
        widgets["suivant"] = b
        droite = [b]
        if g.i > 0 and p not in ("relier",):
            droite.append(bouton(barre, "Retour", reculer))
        A.boutons(barre, gauche=(bouton(barre, "Plus tard", fermer),), droite=droite)

    def majstatut():
        s = widgets.get("statut")
        if not s or not s.winfo_exists() or g.page != "coller":
            return
        n = var_cle.get().strip()
        s.config(text="Je vérifie la clé auprès de Telegram…" if g.verification else
                 "Clé reçue : cliquez sur « Vérifier »." if T.cle_valide(n) else
                 ("Ça ne ressemble pas à une clé de BotFather : copiez toute la ligne 123456789:AAH…" if n
                  else "Rien de collé pour l'instant. Copiez la clé (Ctrl+C) : je la repère toute seule."))
        b = widgets.get("suivant")
        if b and b.winfo_exists():
            b.config(state="normal" if g.peut_avancer() else "disabled")

    def coller():
        try:
            contenu = f.clipboard_get()
        except Exception:
            contenu = ""
        cle = cle_dans(contenu) or contenu.strip()
        if cle:
            var_cle.set(cle)
        else:
            g.message = "Je ne trouve rien à coller : copiez d'abord la clé (Ctrl+C)."
            dessiner()

    def basculer_vue():
        etat["visible"] = not etat["visible"]
        dessiner()

    def quand_cle_change(*_a):
        g.cle = var_cle.get().strip()
        majstatut()
    var_cle.trace_add("write", quand_cle_change)

    def avancer():
        if g.page == "coller":
            g.verification, g.message = True, ""
            majstatut()

            def travail():
                bon, message = g.verifier()

                def fini():
                    g.verification, g.message = False, message
                    if bon:
                        g.suivant()            # (avant d'effacer le champ : effacé, la clé ne serait plus valable)
                        var_cle.set("")
                    dessiner()
                a_faire.put(fini)
            threading.Thread(target=travail, daemon=True).start()
            return
        if g.suivant():
            dessiner()

    def reculer():
        if g.retour():
            dessiner()

    def relie():
        g.relie = True
        g.suivant()
        dessiner()

    def expire():
        g.message = "Le code a expiré (15 minutes). Fermez cette fenêtre et recommencez : « Jarvis, connecte Telegram »."
        dessiner()

    def deconnecter():
        try:
            from tkinter import messagebox
            import jarvis_theme_fenetre
            messagebox = jarvis_theme_fenetre.dialogue(messagebox)
            if not messagebox.askyesno("Jarvis", "Déconnecter Telegram ?\n\nJarvis ne répondra plus à votre robot, et la clé "
                                                 "sera retirée du coffre de Windows.", parent=f):
                return
        except Exception:
            pass
        T.oublier()
        g.page_deja = False
        g.i = 0
        g.message = "Telegram est déconnecté. Vous pouvez le relier de nouveau quand vous voulez."
        dessiner()

    def surveiller():
        """Toutes les 0,8 s : une clé de robot copiée est prise toute seule ; les fils passent la main à la fenêtre."""
        try:
            if g.page == "coller" and not g.cle and not g.verification:
                try:
                    contenu = f.clipboard_get()
                except Exception:
                    contenu = ""
                if contenu != etat["dernier_presse_papiers"]:
                    etat["dernier_presse_papiers"] = contenu
                    if cle_dans(contenu):
                        var_cle.set(cle_dans(contenu))
            while True:
                a_faire.get_nowait()()
        except queue.Empty:
            pass
        except tk.TclError:
            return
        f.after(800, surveiller)

    f.protocol("WM_DELETE_WINDOW", fermer)
    dessiner()
    f.after(800, surveiller)
    if not boucle:
        return f, g, var_cle, dessiner
    f.mainloop()


# ---------- par la voix ----------
# « Telegram » mal entendu : télégramme, tele gram, telegrame, télégram...
_OBJET = re.compile(r"\b(?:tele ?gra(?:m+e?s?|mme)|bot ?father|robot telegram)\b")
_DEPUIS_TEL = re.compile(r"\b(?:te|t|vous) (?:parler|ecrire|envoyer (?:un )?(?:vocal|message))\b.{0,40}\b(?:telephone|portable|"
                         r"iphone|smartphone|dehors|exterieur|loin|pas (?:a|chez) (?:la maison|moi))\b"
                         r"|\b(?:depuis|avec|sur) (?:mon|le) (?:telephone|portable|iphone|smartphone)\b.{0,40}\b(?:te|vous) "
                         r"(?:parler|ecrire|commander)\b")
_VERBE = re.compile(r"\b(?:connect\w*|branch\w*|reli\w*|lie[rsz]?|ajout\w*|configur\w*|install\w*|activ\w*|mett\w*|met|"
                    r"guid\w*|aid\w*|explique\w*|montre\w*|veux|voudrais|utilis\w*|associ\w*|parametr\w*|regl\w*)\b")
_RETIRER = re.compile(r"\b(?:deconnect\w*|debranch\w*|retir\w*|supprim\w*|enlev\w*|desactiv\w*|arret\w*|delie\w*|coupe\w*)\b")
_QUESTION_ETAT = re.compile(r"\b(?:est|es|deja)\b.{0,30}\b(?:connecte|relie|branche|configure|active)s?\b"
                            r"|\b(?:est ce que|tu es|t es) .{0,20}\btelegra")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def commande(t, ouvrir_guide=None):
    """Les phrases sur Telegram (« connecte Telegram », « déconnecte Telegram », « est-ce que Telegram est relié ? »,
    « je voudrais te parler depuis mon téléphone »). None : ce n'est pas pour ce module."""
    s = re.sub(r"\s+", " ", _norm(t).replace("'", " ").replace("-", " ")).strip()
    if not (_OBJET.search(s) or _DEPUIS_TEL.search(s)):
        return None
    vous = _vous()
    retirer = bool(_RETIRER.search(s))
    question = bool(_QUESTION_ETAT.search(s)) and not retirer
    if not (_VERBE.search(s) or retirer or question or _DEPUIS_TEL.search(s)):
        return None                                   # « Telegram » cité en passant : pas une demande pour ce module
    try:
        if T.en_traitement():                         # la demande vient de Telegram : rien à ouvrir à la maison
            return ("Vous me parlez déjà depuis Telegram. Pour le déconnecter, passez par les Réglages de Jarvis sur le PC."
                    if vous else "Tu me parles déjà depuis Telegram. Pour le déconnecter, passe par les Réglages de "
                                 "Jarvis sur le PC.")
    except Exception:
        pass
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Relier Telegram, c'est pour les adultes de la maison : demande à un parent."
    except Exception:
        pass
    relie = deja_relie()
    if question:
        if relie:
            return ("Oui, Telegram est relié : écrivez ou envoyez un vocal à votre robot." if vous
                    else "Oui, Telegram est relié : écris ou envoie un vocal à ton robot.")
        return ("Pas encore. Dites : connecte Telegram, et je vous guide pas à pas." if vous
                else "Pas encore. Dis : connecte Telegram, et je te guide pas à pas.")
    if retirer and not relie:
        return "Telegram n'est pas relié : il n'y a rien à déconnecter."
    (ouvrir_guide or ouvrir)()
    if retirer:
        return ("J'ouvre la fenêtre Telegram : cliquez sur « Déconnecter Telegram » pour confirmer." if vous
                else "J'ouvre la fenêtre Telegram : clique sur « Déconnecter Telegram » pour confirmer.")
    if relie:
        return ("Telegram est déjà relié. J'ouvre la fenêtre si vous voulez changer quelque chose." if vous
                else "Telegram est déjà relié. J'ouvre la fenêtre si tu veux changer quelque chose.")
    return ("J'ouvre le guide. En cinq étapes, vous pourrez m'écrire ou m'envoyer un vocal depuis votre téléphone." if vous
            else "J'ouvre le guide. En cinq étapes, tu pourras m'écrire ou m'envoyer un vocal depuis ton téléphone.")


def ouvrir():
    """Ouvre le guide dans sa propre fenêtre (pour la voix et le bouton des Réglages)."""
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, os.path.abspath(__file__)],
                     creationflags=_SANS_FENETRE)


def _deja_ouvert():
    """Si le guide est déjà ouvert, on le ramène devant (plutôt que d'en ouvrir un second)."""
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
    if not _deja_ouvert():
        fenetre()
