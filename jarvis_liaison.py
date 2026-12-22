"""Liaison facultative du PC à un compte Discord (2.19). Le code en clair reste dans la fenêtre.
Le membre a 30 minutes pour coller son code sur Discord ; l'empreinte reste 7 jours dans les rapports, pour que le
créateur puisse valider la demande même s'il n'ouvre son Centre qu'un ou deux jours après."""
import hashlib
import re
import secrets
import threading
import time
import unicodedata

ACTIF = True
ATTENTE = 7 * 86400      # durée pendant laquelle le créateur peut encore valider une demande
SALON = "https://discord.com/channels/1584357819082342513/1584596343865741323"
REFUS = "Passez sur un profil adulte et quittez le mode invité pour relier Discord."
ARRET = "Rapports désactivés. Pour retirer une liaison existante, utilisez Délier tous mes PC sur Discord."


def profil():
    import jarvis_discord as discord
    import jarvis_profils as p
    if not discord.autorise() or p.profil_enfant_actif():
        return None
    ident = p.actif()
    if ident and p._lire().get(ident, {}).get("enfant") is not False:
        return None
    return "profil:" + p.auteur_memoire(ident) if ident else "principal"


def exporter(liens):
    maintenant = int(time.time())
    resultat = []
    for x in liens.values():
        ligne = {"ref": x["ref"], "date": x["date"], "actif": x["actif"]}
        if x["actif"] and x.get("empreinte") and 0 <= maintenant - x["date"] < ATTENTE:
            ligne["empreinte"] = x["empreinte"]
        resultat.append(ligne)
    return resultat


def modifier(auteur, retrait):
    import jarvis_rapports as r
    with r._verrou:
        if not auteur or profil() != auteur:
            raise ValueError(REFUS)
        if r.niveau() not in ("complet", "technique"):
            raise ValueError(ARRET)
        liens = dict(r.valeur("liens219") or {})
        ancien = liens.get(auteur, {})
        date = int(time.time())
        if retrait and not ancien:
            raise ValueError("Aucune demande locale. Vérifiez aussi sur Discord.")
        if not retrait and 0 <= date - ancien.get("date", 0) < 10:
            raise ValueError("Attendez dix secondes avant de renouveler le code.")
        ligne = {"date": date, "ref": ancien.get("ref") or secrets.token_hex(16), "actif": not retrait}
        if retrait:
            ligne["retrait_en_attente"] = True
        code = ""
        if not retrait:
            code = f"{secrets.randbelow(1000000):06d}"
            ligne["empreinte"] = hashlib.sha256(("jarvis219:" + code).encode()).hexdigest()
        liens[auteur] = ligne
        r.regler("liens219", liens)
        return code


def profil_supprime(auteur):
    """Après suppression confirmée, retirer ce seul profil au prochain rapport."""
    import jarvis_rapports as r
    with r._verrou:
        liens = dict(r.valeur("liens219") or {})
        cle = "profil:" + auteur
        ancien = liens.get(cle)
        if not ancien or not ancien["actif"]:
            return
        liens[cle] = {"ref": ancien["ref"], "date": int(time.time()),
                      "actif": False, "retrait_en_attente": True}
        r.regler("liens219", liens)


def action(texte):
    t = unicodedata.normalize("NFKD", texte.lower()).encode("ascii", "ignore").decode()
    t = re.sub("[^a-z]+", " ", t).strip()
    m = re.fullmatch(r"(?:jarvis )?(?:peux tu |je veux |je voudrais |pourrais tu |tu peux |pouvez vous )?"
                     r"(reli|li|associ|connect|deli|oubli|dissoci|deconnect)(?:e|er|ez) "
                     r"(?:moi )?(?:(?:mon|ce|le) (?:pc|profil|ordinateur) )?(?:(a|de) )?(?:mon |le )?(?:compte )?discord"
                     r"(?: a (?:jarvis|mon pc))?(?: s il te plait| stp)?", t)
    if not m:
        return None
    retrait = m[1].startswith(("d", "oubli"))
    if m[2] == "de" and not retrait:
        return None
    return retrait


def commande(texte):
    retrait = action(texte)
    if retrait is None:
        return None
    if not profil():
        return REFUS
    import jarvis_rapports as r
    if r.niveau() not in ("complet", "technique"):
        return ARRET
    if not ACTIF:
        return "La liaison Discord n’est pas encore ouverte."
    import os
    if not os.environ.get("JARVIS_DONNEES_ESSAI"):           # pendant les essais : la phrase seulement, aucune fenêtre
        threading.Thread(target=fenetre, args=(None, retrait, profil()), daemon=True).start()
    if retrait:
        return "J’ouvre la fenêtre pour délier Discord : cliquez sur « Confirmer le retrait »."
    return ("J’ouvre la fenêtre pour relier Discord. Cliquez sur « J’accepte et je demande un code », puis sur « Copier le "
            "code », et collez-le sur Discord avec le bouton « Relier mon PC ».")


def effacer_copie(sequence, windows, essais=5):
    """La séquence change à chaque écriture. Ne jamais lire ou effacer une nouvelle copie."""
    if not sequence:
        return
    for _ in range(essais):
        if windows.OpenClipboard(None):
            try:
                if windows.GetClipboardSequenceNumber() == sequence:
                    windows.EmptyClipboard()
            finally:
                windows.CloseClipboard()
            return
        time.sleep(0.1)


def copier_code(w, code, fin):
    import ctypes
    windows = ctypes.WinDLL("user32")
    w.clipboard_clear()
    w.clipboard_append(code)
    # Demander le rendu Tk avant d'enregistrer la séquence Windows.
    if w.clipboard_get() != code:
        return
    sequence = windows.GetClipboardSequenceNumber()
    if sequence and w.clipboard_get() == code:
        timer = threading.Timer(max(0, fin-time.time()), effacer_copie, (sequence,windows))
        timer.daemon = True
        timer.start()
        return sequence, windows


def fenetre(parent=None, retrait=False, origine=None):
    import tkinter as tk
    from tkinter import messagebox
    import webbrowser
    import jarvis_rapports as r
    auteur = profil()
    refus = (REFUS if not auteur or (origine and auteur != origine) else
             ARRET if r.niveau() not in ("complet", "technique") else
             "La liaison Discord n’est pas encore ouverte." if not ACTIF else "")
    if refus:
        return messagebox.showinfo("Discord", refus, parent=parent)
    w = tk.Toplevel(parent) if parent else tk.Tk()
    w.title("Délier mon Discord" if retrait else "Relier mon Discord")
    largeur = min(420, w.winfo_screenwidth()-70)
    zone = tk.Canvas(w, width=largeur, highlightthickness=0)
    barre = tk.Scrollbar(w, command=zone.yview)
    barre.pack(side="right", fill="y")
    zone.configure(yscrollcommand=barre.set)
    zone.pack(fill="both", expand=True)
    f = tk.Frame(zone)
    zone.create_window(0, 0, window=f, anchor="nw", width=largeur)
    def ajuster(e):
        zone.configure(scrollregion=zone.bbox("all"), height=min(e.height, w.winfo_screenheight()-110))
    f.bind("<Configure>", ajuster)
    w.bind("<MouseWheel>", lambda e: zone.yview_scroll(-int(e.delta/120), "units"))
    avis = ("Effacer le lien de ce profil dans le Centre par un rapport immédiat ?" if retrait else
            "1. Cliquez sur « J’accepte et je demande un code » : Jarvis envoie un rapport pour que le créateur puisse associer "
            "votre pseudo et votre identifiant Discord à ce PC.\n2. Cliquez sur « Copier le code » (il est valable 30 minutes).\n"
            "3. Cliquez sur « Ouvrir le salon Discord », puis sur le bouton « Relier mon PC », et collez le code dans la case, "
            "jamais dans le salon.\nLe créateur valide ensuite la liaison, parfois un jour ou deux plus tard.")
    tk.Label(f, text=avis, wraplength=largeur-30).pack(pady=8)
    etat = tk.Label(f, wraplength=largeur-30)
    etat.pack()
    affichage = tk.Label(f, font=("Segoe UI", 18))
    affichage.pack()
    copie_active = []
    def nettoyer():
        if copie_active:
            effacer_copie(*copie_active.pop(), essais=1)
    def verifier():
        if profil() != auteur or r.niveau() == "aucun":
            nettoyer()
            w.destroy()
            return
        if time.time() >= expiration[0]:
            nettoyer()
            affichage.config(text="")
            copier.config(state="disabled")
        w.after(500, verifier)
    expiration = [0]
    def envoyer():
        try:
            code = modifier(auteur, retrait)
        except ValueError as exc:
            etat.config(text=str(exc))
            return
        nettoyer()
        lancement.config(state="disabled")
        etat.config(text="Envoi du rapport en cours…")
        affichage.config(text="")
        copier.config(state="disabled")
        expiration[0] = r.valeur("liens219")[auteur]["date"]+1800
        resultat = []
        def travail():
            try:
                resultat.append(bool(r.envoyer_rapport(force=True)))
            except Exception:
                resultat.append(False)
        def attendre():
            if not resultat:
                return w.after(200, attendre)
            if not resultat[0]:
                etat.config(text="Retrait en attente. Jarvis réessaiera avec les rapports. Vous pouvez aussi délier sur Discord."
                          if retrait else "Envoi non confirmé. Réessayez.")
            elif retrait:
                etat.config(text="Retrait envoyé au Centre.")
                return
            elif profil() == auteur and time.time() < expiration[0]:
                etat.config(text="Code prêt. Copiez-le, puis collez-le sur Discord dans les 30 minutes. Le créateur validera ensuite la liaison.")
                affichage.config(text=code)
                copier.config(state="normal")
            lancement.config(state="normal", text="Réessayer" if retrait else "Nouveau code")
        threading.Thread(target=travail, daemon=True).start()
        attendre()
    def copie():
        if auteur == profil() and time.time() < expiration[0] and r.niveau() != "aucun":
            try:
                suivi = copier_code(w, affichage.cget("text"), expiration[0])
                if suivi:
                    copie_active[:] = [suivi]
            except (tk.TclError, OSError):
                etat.config(text="Copie indisponible. Réessayez.")
    lancement = tk.Button(f, text="Confirmer le retrait" if retrait else "J’accepte et je demande un code", command=envoyer)
    lancement.pack(fill="x")
    copier = tk.Button(f, text="Copier le code", command=copie, state="disabled")
    if not retrait:
        copier.pack(fill="x")
        tk.Button(f, text="Ouvrir le salon Discord", command=lambda: profil() == auteur and webbrowser.open(SALON)).pack(fill="x")
    tk.Button(f, text="Fermer", command=w.destroy).pack(fill="x")
    verifier()
    if not parent:
        w.mainloop()
