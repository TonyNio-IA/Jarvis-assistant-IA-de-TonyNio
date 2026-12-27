"""Configuration locale de Home Assistant. Aucun ordre envoyé par les réglages."""
import json
import os
import queue
import re
import tempfile
import threading

import jarvis_maison as maison


def _profil():
    maison._verifier_contexte()
    import jarvis_enfant, jarvis_extras, jarvis_profils
    if jarvis_enfant.actif() or jarvis_extras.invite():
        raise PermissionError()
    return str(jarvis_profils.actif() or "")


def _empreinte(profil):
    try:
        return maison._empreinte_association(profil)
    except FileNotFoundError:
        return None


_INTERDIT = maison.INTERDIT                         # une seule liste, appliquée aussi à l'exécution


# Un jeton d'accès de longue durée de Home Assistant : trois blocs séparés par des points, qui commence par « eyJ ».
_JETON = re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}(?![A-Za-z0-9_-])")
_fenetre = {"fen": None}


def jeton_dans(texte):
    """Le jeton Home Assistant trouvé dans un texte copié (la ligne entière convient aussi), sinon une chaîne vide."""
    m = _JETON.search(str(texte or ""))
    return m.group(0) if m else ""


def _ouvrir_navigateur(adresse):
    import webbrowser
    webbrowser.open(adresse)


def _dire(texte):
    """Dit par Jarvis quand le guide tourne dans Jarvis ; sans effet ailleurs (essais, outil lancé seul)."""
    try:
        import sys
        file = getattr(sys.modules.get("jarvis_claude"), "point_pret", None)
        if file is not None:
            file.put((texte, None))
    except Exception:
        pass


_NOMS_LUS = {"humidite": "humidité", "batterie": "batterie", "mouvement": "mouvement", "presence": "présence", "porte": "porte", "fenetre": "fenêtre"}
_INTIMES = ("mouvement", "presence", "porte", "fenetre")


class NomRefuse(ValueError):
    """Une association déjà enregistrée porte un nom de pièce que la règle actuelle n'accepte plus."""
_TYPES = {d: noms[0] for d, noms in maison._TYPES.items()}
_TYPES.update(maison._AUTRES_TYPES, sensor="temperature", binary_sensor="capteur")


def _catalogue(etats):
    if not isinstance(etats, list):
        raise ValueError()
    choix = {}
    for e in etats:
        if not isinstance(e, dict) or e.get("state") in (None, "", "unknown", "unavailable"):
            continue
        ident = e.get("entity_id")
        if not isinstance(ident, str) or not re.fullmatch(r"[a-z_]+\.[a-z0-9_]{1,200}", ident):
            continue
        domaine = ident.split(".")[0]
        a = e.get("attributes") or {}
        if domaine not in _TYPES or not isinstance(a, dict):
            continue
        classe = a.get("device_class")
        lecture = maison.types_capteur(ident, a)     # 2.24 : humidité, batterie, mouvement, présence, porte, fenêtre
        if domaine == "binary_sensor" and not lecture:
            continue
        if domaine == "sensor" and not lecture and (classe != "temperature" or a.get("unit_of_measurement") not in ("°C", "°F")):
            continue
        if domaine == "cover" and classe not in ("blind", "shade", "shutter", "curtain"):
            continue
        if domaine == "switch" and classe not in (None, "switch", "outlet"):
            continue
        nom = " ".join(str(a.get("friendly_name") or "").split())[:100]
        if maison.interdit_lecture(ident, nom) if lecture else _INTERDIT.search(maison.normaliser(ident + " " + nom)):
            continue
        choix[ident] = nom
    return dict(sorted(choix.items()))


def _alias(ident, piece, genre=None):
    piece = maison.normaliser(piece)
    if (not re.fullmatch(r"[a-z][a-z0-9]*(?:[ '-][a-z0-9]+)*", piece) or len(piece) > 40
            or _INTERDIT.search(maison._sans_porte(piece) if genre in maison.CAPTEURS else piece) or re.search(r"\b(?:tous|tout|toutes|partout|maison|et|puis)\b", piece)):
        raise ValueError("Indiquez un nom de pièce simple et distinct, par exemple salon ou bureau.")
    return (genre or _TYPES[ident.split(".")[0]]) + " " + piece


class Association:
    """Le serveur testé et le jeton forment une paire immuable pour cet enregistrement."""
    def __init__(self):
        self.profil = _profil()
        self.empreinte = _empreinte(self.profil)
        self.initial = {}
        self.cfg = None
        self.catalogue = {}
        self.choix = {}
        self.genres = {}                             # 2.24 : « tele » ou « enceinte » (media_player), ou le type d'un capteur
        self.classes = {}
        self.lectures = {}                           # types possibles des capteurs en lecture seule
        if self.empreinte:
            self.verifier()
            try:
                self.initial = maison.charger(self.profil)
                maison.origine(self.initial["url"])
                if not isinstance(self.initial["appareils"], dict) or not self.initial["jeton"]:
                    raise ValueError()
            except Exception:
                self.initial = {}  # retrait encore possible, jamais de remplacement automatique
        self.verifier()

    def verifier(self):
        if _profil() != self.profil or _empreinte(self.profil) != self.empreinte:
            raise PermissionError()

    def tester(self, url, jeton):
        self.verifier()
        self.cfg = None
        url, jeton = url.strip(), jeton.strip()
        maison.origine(url)
        if not jeton:
            if url != self.initial.get("url"):
                raise ValueError("Nouveau serveur, nouveau jeton requis.")
            jeton = self.initial["jeton"]
        if not jeton or not jeton.isascii() or not jeton.isprintable() or " " in jeton:
            raise ValueError()
        cfg = {"url": url, "jeton": jeton}
        self.verifier()
        etats = maison.appel(cfg, "states")
        catalogue = _catalogue(etats)
        self.verifier()
        self.catalogue = catalogue
        self.classes = {e["entity_id"]: (e.get("attributes") or {}).get("device_class") for e in etats
                        if isinstance(e, dict) and e.get("entity_id") in catalogue}
        self.lectures = {e["entity_id"]: types for e in etats if isinstance(e, dict) and e.get("entity_id") in catalogue
                         and (types := maison.types_capteur(e["entity_id"], e.get("attributes") or {}))}
        self.choix, self.genres = {}, {}
        if url == self.initial.get("url"):
            for alias, ident in self.initial["appareils"].items():
                if ident in catalogue and isinstance(alias, str):
                    self.choix[ident] = alias.partition(" ")[2]
                    if ident.startswith("media_player."):    # une ancienne association garde le nom qu'elle avait
                        self.genres[ident] = "enceinte" if alias.startswith("enceinte ") else "tele"
                    elif alias.partition(" ")[0] in maison.CAPTEURS:
                        self.genres[ident] = alias.partition(" ")[0]
        self.cfg = cfg

    def nom(self, ident, piece=None):
        """Le nom vocal d'un appareil choisi. ValueError si la pièce n'est pas acceptée."""
        return _alias(ident, self.choix[ident] if piece is None else piece, self.genres.get(ident))

    def autoriser(self, ident, piece):
        self.verifier()
        if not self.cfg or ident not in self.catalogue:
            raise ValueError("Teste la connexion et sélectionne un appareil disponible.")
        genre = None
        if ident.startswith("media_player."):
            genre, piece = maison.nom_media(self.classes.get(ident), maison.normaliser(piece),
                                            self.genres.get(ident) if ident in self.choix else None)
        elif ident in self.lectures:
            genre, piece = maison.nom_capteur(self.lectures[ident], maison.normaliser(piece),
                                              self.genres.get(ident) if ident in self.choix else None)
        nom = _alias(ident, piece, genre)

        def autre(i):                               # une ancienne association au nom refusé ne bloque pas les autres
            try:
                return self.nom(i)
            except ValueError:
                return None
        pris = next((i for i in self.choix if i != ident and autre(i) == nom), None)
        if pris:
            if genre == "tele" and self.classes.get(pris) in maison._ENCEINTES:
                raise ValueError("Ce nom vocal est déjà pris par une enceinte. Sélectionnez-la et autorisez-la de nouveau : "
                                 f"elle s’appellera « enceinte {self.choix[pris]} ».")
            raise ValueError("Ce nom vocal est déjà pris pour ce type d’appareil.")
        self.choix[ident] = nom.partition(" ")[2]
        if genre:
            self.genres[ident] = genre

    def enregistrer(self):
        self.verifier()
        if not self.cfg or not self.choix or not self.choix.keys() <= self.catalogue.keys():
            raise ValueError()
        appareils = {}
        for i, p in self.choix.items():
            try:
                appareils[self.nom(i)] = i
            except ValueError:
                raise NomRefuse(f"Le nom « {p} » ({i}) n’est plus accepté. Retirez cet appareil ou renommez-le.") from None
        if len(appareils) != len(self.choix):
            raise ValueError()
        import jarvis_assistants
        chiffre = jarvis_assistants.chiffrer_cle(json.dumps(dict(self.cfg, appareils=appareils)))
        if not chiffre:
            raise ValueError()
        cible = maison.fichier(self.profil)
        cible.parent.mkdir(parents=True, exist_ok=True)
        temporaire = None
        try:
            with tempfile.NamedTemporaryFile(dir=cible.parent, delete=False) as f:
                temporaire = f.name
                f.write(chiffre.encode("ascii"))
            self.verifier()
            os.replace(temporaire, cible)
            temporaire = None
        finally:
            if temporaire:
                os.unlink(temporaire)

    def deconnecter(self):
        self.verifier()
        if self.empreinte:
            maison.fichier(self.profil).unlink()
        self.effacer()

    def effacer(self):
        self.cfg = None
        self.initial = {}
        self.catalogue.clear()
        self.choix.clear()
        self.genres.clear()
        self.classes.clear()
        self.lectures.clear()


def _aux_couleurs(fen, ui):
    """2.23 (n° 200) : la fenêtre prend les couleurs de Jarvis. Styles à part (« JM. ») : le thème des autres fenêtres ne change pas."""
    from tkinter import TclError, ttk
    import jarvis_theme_fenetre
    T = jarvis_theme_fenetre.couleurs()
    s = ttk.Style(fen)
    for element in ("Button.border", "Entry.field", "Treeheading.cell", "Treeview.field"):
        try:
            s.element_create("JM." + element, "from", "clam")
        except TclError:                              # déjà créé par une ouverture précédente
            pass
    s.layout("JM.TButton", [("JM.Button.border", {"sticky": "nswe", "border": "1", "children": [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
    s.layout("JM.TEntry", [("JM.Entry.field", {"sticky": "nswe", "border": "1", "children": [("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
    s.layout("JM.Treeview.Heading", [("JM.Treeheading.cell", {"sticky": "nswe"}), ("Treeheading.padding", {"sticky": "nswe", "children": [("Treeheading.text", {"sticky": "we"})]})])
    s.layout("JM.Treeview", [("JM.Treeview.field", {"sticky": "nswe", "border": "1", "children": [("Treeview.padding", {"sticky": "nswe", "children": [("Treeview.treearea", {"sticky": "nswe"})]})]})])
    police = ("Segoe UI", 10)
    s.configure("JM.TFrame", background=T["FOND"])
    s.configure("JM.TLabel", background=T["FOND"], foreground=T["TEXTE"], font=police)
    s.configure("JM.TButton", background=T["PANNEAU2"], foreground=T["TEXTE"], bordercolor=T["BORD"], lightcolor=T["PANNEAU2"], darkcolor=T["PANNEAU2"], font=("Segoe UI Semibold", 10), padding=(ui.px(8), ui.px(4)))
    s.map("JM.TButton", background=[("disabled", T["FOND"]), ("active", T["SURVOL"])], foreground=[("disabled", T["DISCRET"])], bordercolor=[("focus", T["ACCENT"])])
    s.configure("JM.TEntry", fieldbackground=T["CREUX"], foreground=T["TEXTE"], insertcolor=T["ACCENT"], bordercolor=T["BORD"], lightcolor=T["CREUX"], darkcolor=T["CREUX"], padding=ui.px(3))
    s.map("JM.TEntry", fieldbackground=[("disabled", T["PANNEAU"])], foreground=[("disabled", T["DISCRET"])], bordercolor=[("focus", T["ACCENT"])])
    s.configure("JM.Treeview", bordercolor=T["BORD"], lightcolor=T["CREUX"], darkcolor=T["CREUX"], background=T["CREUX"], fieldbackground=T["CREUX"], foreground=T["TEXTE"], font=police, rowheight=ui.px(24))
    s.map("JM.Treeview", background=[("selected", T["SURVOL"])], foreground=[("selected", T["TEXTE"])])
    s.configure("JM.Treeview.Heading", background=T["PANNEAU2"], foreground=T["TEXTE"], bordercolor=T["BORD"], lightcolor=T["PANNEAU2"], darkcolor=T["PANNEAU2"], font=("Segoe UI Semibold", 10))
    s.map("JM.Treeview.Heading", background=[("active", T["SURVOL"])])
    fen.configure(bg=T["FOND"])

    def passer(parent):
        for w in parent.winfo_children():
            if w.winfo_class() in ("TFrame", "TLabel", "TButton", "TEntry", "Treeview"):
                w.configure(style="JM." + w.winfo_class())
                if w.winfo_class() == "TEntry":
                    w.configure(font=police)
            passer(w)
    passer(fen)
    try:
        jarvis_theme_fenetre.habiller(fen, T)
    except Exception:
        pass


def ouvrir(ui):
    from tkinter import ttk, messagebox
    tk = ui.tk
    try:
        association = Association()
    except Exception:
        messagebox.showwarning("Home Assistant", "Accès indisponible. Un profil adulte actif est nécessaire.",
                               parent=ui.racine)
        return
    ancienne = _fenetre["fen"]
    try:
        if ancienne is not None and ancienne.winfo_exists():     # déjà ouverte : on la ramène devant
            association.effacer()
            ancienne.lift()
            ancienne.focus_force()
            return ancienne
    except Exception:
        pass
    fen = tk.Toplevel(ui.racine)
    _fenetre["fen"] = fen
    fen.title("Home Assistant • Jarvis")
    fen.transient(ui.racine)
    fen.columnconfigure(0, weight=1)
    fen.rowconfigure(0, weight=1)
    cadre = ttk.Frame(fen, padding=14)
    cadre.grid(sticky="nsew")
    cadre.columnconfigure(1, weight=1)
    cadre.rowconfigure(5, weight=1)
    etat = tk.StringVar(fen)
    adresse = tk.StringVar(fen, value=association.initial.get("url", ""))
    piece = tk.StringVar(fen)
    def note(i, texte):
        ttk.Label(cadre, text=texte, wraplength=ui.px(640), justify="left").grid(
            row=i, column=0, columnspan=3, sticky="ew", pady=(2, 6))

    note(0, "Je vous guide pas à pas. Il faut déjà avoir Home Assistant chez vous (un petit boîtier ou un programme qui "
            "regroupe vos appareils connectés : lampes, prises, volets, y compris Tuya).\n"
            "ÉTAPE 1 — L’adresse. C’est celle que vous tapez dans votre navigateur pour ouvrir Home Assistant, par exemple "
            "http://homeassistant.local:8123. Écrivez-la dans « Serveur ».\n"
            "ÉTAPE 2 — Le jeton (une clé secrète). Cliquez sur « Créer un jeton » : Home Assistant s’ouvre. Tout en bas "
            "de la page, dans « Jetons d’accès de longue durée », cliquez sur « Créer un jeton », appelez-le Jarvis, puis "
            "copiez le long texte affiché (Ctrl+C). Je le repère tout seul et je le place dans « Jeton ». "
            "Ne le donnez à personne.\n"
            "ÉTAPE 3 — Cliquez sur « Tester la connexion ». Rien n’est allumé ni éteint pendant le test.")
    ttk.Label(cadre, text="Serveur").grid(row=1, column=0, sticky="w")
    serveur = ttk.Entry(cadre, textvariable=adresse)
    serveur.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=3)
    ttk.Label(cadre, text="Jeton").grid(row=2, column=0, sticky="w")
    secret = ttk.Entry(cadre, show="•", exportselection=False)
    secret.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=3)
    barre = ttk.Frame(cadre)
    barre.grid(row=3, column=0, columnspan=3, sticky="ew", pady=6)
    note(4, "ÉTAPE 4 — Cliquez sur un appareil de la liste, écrivez la pièce où il se trouve (salon, bureau…) dans "
            "« Pièce », puis cliquez sur « Autoriser ». Recommencez pour chaque appareil voulu.\n"
            "ÉTAPE 5 — Cliquez sur « Enregistrer ». Ensuite tout se fait à la voix : « Jarvis, allume la lampe du bureau ». "
            "Par sécurité, ni chauffage, ni serrure, ni alarme, ni prise critique. Les capteurs (température, humidité, "
            "batterie, mouvement, présence, porte, fenêtre) sont en lecture seule.")
    tableau = ttk.Treeview(cadre, columns=("appareil", "voix"), show="headings", selectmode="browse", height=5)
    tableau.heading("appareil", text="Appareil disponible")
    tableau.heading("voix", text="Nom vocal autorisé")
    tableau.column("appareil", width=ui.px(350), minwidth=110)
    tableau.column("voix", width=ui.px(175), minwidth=90)
    tableau.grid(row=5, column=0, columnspan=2, sticky="nsew")
    defile = ttk.Scrollbar(cadre, orient="vertical", command=tableau.yview)
    defile.grid(row=5, column=2, sticky="ns")
    tableau.configure(yscrollcommand=defile.set)
    ligne = ttk.Frame(cadre)
    ligne.grid(row=6, column=0, columnspan=3, sticky="ew", pady=8)
    ligne.columnconfigure(1, weight=1)
    ttk.Label(ligne, text="Pièce").grid(row=0, column=0)
    entree = ttk.Entry(ligne, textvariable=piece, width=15)
    entree.grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Label(cadre, textvariable=etat, wraplength=ui.px(550), justify="left").grid(
        row=7, column=0, columnspan=3, sticky="ew", pady=(0, 6))
    bas = ttk.Frame(cadre)
    bas.grid(row=8, column=0, columnspan=3, sticky="ew")
    resultats = queue.Queue()
    actif = False
    ferme = threading.Event()

    def fermer():
        ferme.set()
        association.effacer()
        fen.destroy()

    def controle():
        try:
            association.verifier()
            return True
        except Exception:
            fermer()
            return False

    def coller(auto=False):
        """Place dans « Jeton » le jeton copié. auto : appelé tout seul, sans message si rien n'est trouvé."""
        if actif or str(secret.cget("state")) == "disabled":
            return
        try:
            copie = fen.clipboard_get()
        except Exception:
            copie = ""
        jeton = jeton_dans(copie)
        if not jeton:
            if not auto:
                etat.set("Je ne vois pas de jeton dans ce que vous avez copié. Dans Home Assistant, sélectionnez tout le long "
                         "texte du jeton, faites Ctrl+C, puis recliquez sur « Coller le jeton ».")
            return
        if secret.get() == jeton or (auto and secret.get()):
            return
        secret.delete(0, "end")
        secret.insert(0, jeton)
        etat.set("Jeton repéré et placé dans la case. Cliquez maintenant sur « Tester la connexion ».")

    def page_jeton():
        if actif or not controle():
            return
        url = adresse.get().strip()
        try:
            maison.origine(url)
        except Exception:
            etat.set("Écrivez d’abord l’adresse de votre Home Assistant dans « Serveur », par exemple "
                     "http://homeassistant.local:8123, puis recliquez sur « Créer un jeton ».")
            return
        try:
            _ouvrir_navigateur(url.rstrip("/") + "/profile/security")
        except Exception:
            etat.set("Je n’ai pas pu ouvrir le navigateur. Ouvrez Home Assistant, cliquez sur votre nom en bas à gauche, "
                     "puis sur l’onglet Sécurité.")
            return
        etat.set("Home Assistant s’ouvre dans votre navigateur (connectez-vous si besoin). Tout en bas de la page, créez un "
                 "jeton nommé Jarvis, puis copiez-le (Ctrl+C) : je le repère tout seul.")

    tours = [0]

    def surveiller():
        if controle():
            tours[0] += 1
            if tours[0] % 2 == 0:                     # une fois par seconde : un jeton vient-il d'être copié ?
                coller(auto=True)
            fen.after(500, surveiller)

    def selection(event=None):
        choix = tableau.selection()
        piece.set(association.choix.get(choix[0], "") if choix else "")

    def repeindre():
        tableau.delete(*tableau.get_children())
        for ident, nom in association.catalogue.items():
            voix = association.choix.get(ident)
            libelle = ((association.genres.get(ident) or _TYPES[ident.split(".")[0]]) + " " + voix) if voix else "—"
            types = [_NOMS_LUS[g] for g in association.lectures.get(ident, ())]
            tableau.insert("", "end", iid=ident, values=((f"{nom} · {ident}" if nom else ident)
                                                         + (f" ({' ou '.join(types)}, lecture seule)" if types else ""), libelle))
        enregistrer_btn.configure(state="normal" if association.choix else "disabled")
        etat.set(f"{len(association.catalogue)} appareil(s) disponible(s), {len(association.choix)} autorisé(s). "
                 "Les changements prennent effet après enregistrement.")

    def modifier(retirer=False):
        if actif or not controle():
            return
        choix = tableau.selection()
        if not choix:
            etat.set("Sélectionnez un appareil dans la liste.")
            return
        ident = choix[0]
        if retirer:
            association.choix.pop(ident, None)
        else:
            if ident.startswith("switch.") and not messagebox.askyesno(
                    "Prise ou interrupteur", "Confirmer que cet appareil ne commande aucun chauffage, serrure, "
                    "équipement médical ou autre appareil critique ?", parent=fen, default="no"):
                return
            if set(association.lectures.get(ident, ())) & set(_INTIMES) and not messagebox.askyesno(
                    "Capteur en lecture seule", "Ce capteur renseigne sur les personnes ou les ouvertures de la maison. Autoriser "
                    "Jarvis à lire son état et à le dire à voix haute, pour ce profil ?", parent=fen, default="no"):
                return
            try:
                association.autoriser(ident, piece.get())
            except ValueError as exc:
                etat.set(str(exc))
                return
            except Exception:
                fermer()
                return
        repeindre()
        tableau.selection_set(ident)
        tableau.see(ident)

    def tester():
        nonlocal actif
        if actif or not controle():
            return
        url, jeton = adresse.get().strip(), secret.get().strip()
        try:
            maison.origine(url)
        except Exception:
            etat.set("Indiquez https://… ou, sur votre réseau local, http://adresse:8123, sans chemin ni identifiants.")
            return
        if url.lower().startswith("http://") and not messagebox.askyesno(
                "Adresse locale en http", "En http, le jeton circule en clair sur votre réseau local. À n’utiliser que "
                "sur votre réseau domestique, jamais sur un Wi-Fi public. Continuer ?", parent=fen, default="no"):
            return
        if not jeton and url != association.initial.get("url"):
            etat.set("Collez un jeton créé sur ce serveur. Le jeton enregistré ne sera jamais envoyé ailleurs.")
            return
        actif = True
        secret.delete(0, "end")
        serveur.configure(state="disabled")
        secret.configure(state="disabled")
        tester_btn.configure(state="disabled")
        tableau.delete(*tableau.get_children())
        enregistrer_btn.configure(state="disabled")
        etat.set("Vérification en lecture seule…")

        def travail():
            ok = False
            try:
                association.tester(url, jeton)
                ok = True
            except Exception:
                pass  # jamais de détail HTTP, d’adresse ni de jeton dans le journal
            if ferme.is_set():
                association.effacer()
            resultats.put(ok)

        def fin():
            nonlocal actif
            try:
                ok = resultats.get_nowait()
            except queue.Empty:
                fen.after(100, fin)
                return
            if not controle():
                return
            actif = False
            tester_btn.configure(state="normal")
            if ok:
                repeindre()
                _dire("Connexion réussie. Clique sur un appareil, écris sa pièce, puis clique sur Autoriser. "
                      "À la fin, clique sur Enregistrer.")
                tester_btn.configure(text="Modifier la connexion", command=modifier_serveur)
            else:
                modifier_serveur()
                etat.set("Connexion impossible. Vérifiez trois choses : Home Assistant est allumé et s’ouvre dans votre "
                         "navigateur avec cette adresse ; l’adresse est écrite en entier (http:// ou https://, et :8123 "
                         "si besoin) ; le jeton a été copié en entier. Puis retestez.")
                _dire("La connexion à Home Assistant n'a pas marché. Regarde les trois vérifications affichées, puis reteste.")
        threading.Thread(target=travail, daemon=True).start()
        fen.after(100, fin)

    def modifier_serveur():
        association.cfg = None
        association.choix.clear()
        association.catalogue.clear()
        repeindre()
        serveur.configure(state="normal")
        secret.configure(state="normal")
        tester_btn.configure(text="Tester la connexion", command=tester)
        etat.set("Teste la connexion avant de choisir les appareils.")

    def enregistrer():
        if actif or not controle():
            return
        n = len(association.choix)
        retires = len(set(association.initial.get("appareils", {}).values()) - set(association.choix))
        texte = f"Enregistrer les {n} autorisation(s) affichées pour ce profil ?"
        if retires:
            texte += f"\n{retires} ancienne(s) association(s), y compris celles hors ligne, seront retirées."
        if association.empreinte and not association.initial:
            texte += "\nL’ancienne configuration illisible sera remplacée."
        if not messagebox.askyesno("Home Assistant", texte, parent=fen, default="no"):
            return
        try:
            association.enregistrer()
        except NomRefuse as refus:
            etat.set(str(refus))
            return
        except Exception:
            etat.set("Enregistrement impossible. Vérifiez le profil et les droits d’accès de Windows.")
            return
        fermer()
        _dire("C'est enregistré. Tu peux maintenant me dire, par exemple : allume la lampe du salon.")
        messagebox.showinfo("Home Assistant", "Autorisations enregistrées pour ce profil.\n\nVous pouvez maintenant dire, par "
                            "exemple :\n« Jarvis, allume la lampe du salon »\n« Jarvis, éteins la prise du bureau »\n"
                            "« Jarvis, quels appareils sont associés ? »", parent=ui.racine)

    def retirer():
        if actif or not controle():
            return
        if not messagebox.askyesno("Déconnecter Home Assistant",
                "Retirer la connexion et les appareils de ce profil uniquement ? Pour révoquer le jeton, "
                "supprimez-le aussi dans Home Assistant.", parent=fen, default="no"):
            return
        try:
            association.deconnecter()
        except Exception:
            etat.set("Déconnexion impossible. Vérifiez le profil et les droits d’accès de Windows.")
            return
        fermer()
        messagebox.showinfo("Home Assistant", "Connexion retirée de ce profil.", parent=ui.racine)

    tableau.bind("<<TreeviewSelect>>", selection)
    tester_btn = ttk.Button(barre, text="Tester la connexion", command=tester)
    tester_btn.pack(side="left")
    ttk.Button(barre, text="Créer un jeton", command=page_jeton).pack(side="left", padx=(6, 0))
    ttk.Button(barre, text="Coller le jeton", command=coller).pack(side="left", padx=(6, 0))
    ttk.Button(barre, text="Guide en images", command=lambda: __import__("jarvis_guide_maison").ouvrir(ui, "maison")).pack(side="left", padx=(6, 0))
    ttk.Button(ligne, text="Autoriser", command=modifier).grid(row=0, column=2)
    ttk.Button(ligne, text="Retirer", command=lambda: modifier(True)).grid(row=0, column=3, padx=(6, 0))
    if association.empreinte:
        ttk.Button(bas, text="Déconnecter", command=retirer).pack(side="left")
    ttk.Button(bas, text="Annuler", command=fermer).pack(side="right")
    enregistrer_btn = ttk.Button(bas, text="Enregistrer", command=enregistrer, state="disabled")
    enregistrer_btn.pack(side="right", padx=6)
    etat.set("Jeton enregistré. Laissez ce champ vide pour le conserver sur ce serveur." if association.initial
             else "Aucun ordre ne sera envoyé pendant le test.")
    try:
        _aux_couleurs(fen, ui)
        fen.update_idletasks()
        if fen.winfo_reqheight() + ui.px(60) <= fen.winfo_screenheight() - ui.px(90):      # de la place : les étapes sont séparées
            for w in cadre.winfo_children():
                if w.winfo_class() == "TLabel" and "\nÉTAPE" in str(w.cget("text")):
                    w.configure(text=str(w.cget("text")).replace("\nÉTAPE", "\n\nÉTAPE"))
        elif fen.winfo_reqheight() > fen.winfo_screenheight() - ui.px(90):                 # petit écran : écriture d'avant
            ttk.Style(fen).configure("JM.TLabel", font=("Segoe UI", 9))
    except Exception as erreur:
        print("Fenêtre Home Assistant :", type(erreur).__name__)
    try:                                # petits écrans et échelles Windows : la fenêtre ne dépasse jamais de l'écran
        fen.update_idletasks()
        ecran_l, ecran_h = fen.winfo_screenwidth(), fen.winfo_screenheight()
        fen.maxsize(max(ui.px(300), ecran_l - ui.px(40)), max(ui.px(300), ecran_h - ui.px(90)))
        large = min(max(fen.winfo_reqwidth(), ui.px(600)), ecran_l - ui.px(40))
        fen.geometry(f"+{max(0, (ecran_l - large) // 2)}+{ui.px(10)}")      # position seule : la taille reste libre
    except Exception:
        pass
    fen.protocol("WM_DELETE_WINDOW", fermer)
    fen.bind("<Escape>", lambda e: fermer())
    fen.grab_set()
    serveur.focus_set()
    surveiller()
    return fen
