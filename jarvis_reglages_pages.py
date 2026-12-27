# -*- coding: utf-8 -*-
"""
JARVIS - pages des Réglages (15/12/2026, point 9 : découpage de jarvis_reglages_ui._construire).

Ces pages étaient des fonctions internes de _construire (3 730 lignes à elles seules) : elles sont ici, à l'identique.
Ce qu'elles prenaient à _construire (racine, section, ligne, bouton, px...) leur arrive par « ui » (un Contexte créé à
la fin de _construire) ; les constantes et fonctions du module des Réglages (couleurs, polices, _lire...) sont lues
dans « R » (jarvis_reglages_ui) au moment où elles servent, comme avant. Rien d'autre n'a changé.
"""
import jarvis_reglages_ui as R


class Contexte:
    """Les noms de _construire, pour les pages. « page » (la page affichée) change à chaque onglet : il est lu en direct."""

    def __init__(self, noms, lire_page):
        self.__dict__.update({k: v for k, v in noms.items() if k != "page"})
        self._lire_page = lire_page

    @property
    def page(self):
        return self._lire_page()


def page_assistants(ui):
    """Connecter d'autres assistants IA (secours quand Claude n'est pas là ou a atteint sa limite)."""
    import webbrowser
    import time as _t
    import jarvis_assistants as ja
    ui.vider()
    vue_autres = ui.assistants_etat.get("vue_autres", False)
    if vue_autres:
        ui.titre("Autres assistants IA", "Des assistants en ligne, gratuits ou payants, qui prennent le relais quand "
                                      "Claude, Gemini ou votre IA locale ne sont pas là.")
        ui.bouton(ui.page, "← Retour aux assistants",
               lambda: (ui.assistants_etat.update(vue_autres=False, fournisseur=None, message="", aller=True),
                        ui.page_assistants())).pack(anchor="w", padx=22, pady=(0, 6))
    else:
      ui.titre("Assistants IA",
          "Pas de Claude ? Branchez Gemini : c'est un assistant IA gratuit mais limité, et je vous guide pas à pas. "
          "Si vous avez Claude (abonnement Pro), il reste le premier ; les autres prennent le relais quand il n'est "
          "pas disponible.")
    if ui.assistants_etat["message"]:               # résultat de la dernière action, bien visible tout en haut
        ui.tk.Label(ui.page, text=ui.assistants_etat["message"], bg=R.PANNEAU2, fg=ui.accent["c"],
                 font=("Segoe UI Semibold", 10), wraplength=ui.px(500), justify="left", padx=12, pady=8
                 ).pack(anchor="w", padx=22, pady=(4, 6))
    try:
        import jarvis_enfant
        if jarvis_enfant.actif() or ui.jarvis_extras.invite():
            ui.tk.Label(ui.page, text="Ces réglages sont réservés aux parents : ils ne s'ouvrent pas en mode enfant ni "
                                "en mode invité.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520),
                     justify="left").pack(anchor="w", padx=22, pady=12)
            return
    except Exception:
        pass

    def texte(parent, contenu, fort=False, couleur=None, haut=0):
        ui.tk.Label(parent, text=contenu, bg=R.PANNEAU2, fg=couleur or (R.TEXTE if fort else R.DISCRET),
                 font=("Segoe UI Semibold", 10) if fort else R.POLICE, wraplength=ui.px(480),
                 justify="left").pack(anchor="w", pady=(haut, 0))

    def maj():
        """Redessine la page, seulement si on est encore dessus."""
        try:
            if ui.courant.get("nom") == "Assistants":
                ui.page_assistants()
        except Exception:
            pass

    def plus_tard(f):
        try:
            ui.racine.after(0, f)
        except Exception:
            pass

    d = ja.charger()

    if not vue_autres:
        gemini_ok = any(c.get("fournisseur") == "gemini" for c in d.get("comptes", []))
        ui.lueur["gemini_affiche"] = gemini_ok  # indépendant du témoin, masqué aussi quand Claude est relié
        ui.section("Gemini : l'assistant gratuit pour commencer")
        if gemini_ok:
            cg = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
            cg.pack(fill="x", padx=12, pady=9)
        else:
            cg = ui.carte_lumineuse()
        ui.tk.Label(cg, text="Gemini (Google)", bg=R.PANNEAU2, fg=R.TEXTE, font=("Segoe UI Semibold", 14)).pack(anchor="w")
        if gemini_ok:
            texte(cg, "✓ Connecté", fort=True, couleur="#5FBF7F", haut=2)
        else:
            texte(cg, "Pas encore connecté : c'est le plus simple pour donner un cerveau à Jarvis.", fort=True, haut=2)
        texte(cg, "Gratuit, mais limité : Google fixe un nombre de questions par minute et par jour (cela peut "
                  "changer). Quand la limite est atteinte, Jarvis continue avec ce qu'il sait faire tout seul (heure, "
                  "météo, minuteurs, musique, applications) et réessaie plus tard.", haut=4)
        rg = ui.tk.Frame(cg, bg=R.PANNEAU2)
        rg.pack(anchor="w", pady=(10, 0))
        ui.bouton(rg, "Me guider pas à pas", lambda: __import__("jarvis_guide_ia").ouvrir(), fort=True
               ).pack(side="left", padx=(0, 8))

        def ajouter_gemini():
            ui.assistants_etat.update(fournisseur="gemini", message="", cle="", nom="", adresse="", modele="",
                                   avance=False, vers_etape2=True)
            maj()
        ui.bouton(rg, "Ajouter un autre compte Gemini" if gemini_ok else "J'ai déjà ma clé : l'ajouter",
               ajouter_gemini).pack(side="left")

        try:                                         # Claude en second (ancien onglet « Claude », rangé ici)
            ui.bloc_claude()
        except Exception as erreur:
            print("Réglages (Claude) :", erreur)
        ui.tk.Label(ui.page, text="Pour profiter de tout le potentiel de Claude, il faut l'abonnement Claude Pro. Jarvis a "
                            "été développé à la base pour Claude.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE,
                 wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=(2, 8))

        # --- 1.86 (demandé par TonyNio) : l'IA locale a sa propre carte, juste sous Claude
        ui.carte_ia_locale(texte, maj, plus_tard)

        # --- 1.86 : les autres assistants s'ouvrent sur une page à eux (sans Gemini ni Claude)
        autres_ids = [f for f in ja.FOURNISSEURS if f["id"] not in ("gemini", "ollama")]
        branches_autres = sum(1 for f in autres_ids for c in d.get("comptes", []) if c.get("fournisseur") == f["id"])
        ui.section("Autres assistants IA")
        ca = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        ca.pack(fill="x", padx=12, pady=9)
        texte(ca, "Groq, Mistral, OpenRouter, Nova, ChatGPT (payant à l'usage) et d'autres, gratuits ou payants selon "
                  "l'assistant." + (f" {branches_autres} déjà ajouté(s) chez vous." if branches_autres else ""))
        ui.bouton(ca, "Voir les autres assistants IA",
               lambda: (ui.assistants_etat.update(vue_autres=True, fournisseur=None, message="", aller=True), maj()),
               fort=True).pack(anchor="w", pady=(6, 0))

        ui.section("Comment ça marche")
        cc = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        cc.pack(fill="x", padx=12, pady=9)
        texte(cc, "Claude reste l'assistant principal : Jarvis lui pose toujours la question en premier.")
        texte(cc, "Si Claude n'est pas installé, pas connecté, ou a atteint sa limite d'utilisation, Jarvis pose la "
                  "question au premier assistant de votre liste. S'il est lui aussi à court, il passe au suivant.",
              haut=4)
        texte(cc, "Ces assistants répondent par du texte. Ils ne peuvent pas agir sur votre PC (ouvrir, modifier, "
                  "chercher sur votre ordinateur) : cela reste réservé à Claude.", haut=4)
        texte(cc, "Ils ne se connectent pas avec votre mot de passe, mais avec une « clé » que vous créez vous-même sur "
                  "le site de l'assistant : c'est expliqué quand vous l'ajoutez.", haut=4)
        texte(cc, "Votre accord est demandé au moment de brancher un assistant.", haut=4)

    # --- ajouter un assistant (Gemini, avec sa clé)
    if ui.assistants_etat["fournisseur"]:
        ui.section("Ajouter un assistant")
    marqueur = ui.tk.Frame(ui.page, bg=R.PANNEAU, height=1)
    marqueur.pack(fill="x")
    if ui.assistants_etat.pop("aller", False):      # après un ajout : retour en haut de la page Assistants
        def _aller_haut():
            try:
                ui.page.update_idletasks()
                ui.toile.yview_moveto(0)
            except Exception:
                pass
        ui.racine.after(60, _aller_haut)
        ui.racine.after(300, _aller_haut)
    if ui.assistants_etat.pop("vers_etape2", False):    # on vient de choisir : on descend jusqu'au formulaire
        def _vers_form():
            try:
                ui.page.update_idletasks()
                ui.toile.yview_moveto(max(0.0, (marqueur.winfo_y() - ui.px(30)) / max(1, ui.page.winfo_reqheight())))
            except Exception:
                pass
        ui.racine.after(60, _vers_form)
        ui.racine.after(300, _vers_form)
    f_choisi = ja.PAR_ID.get(ui.assistants_etat["fournisseur"])
    def liste_autres():
        """Tous les autres assistants (Groq, Mistral, OpenRouter, Nova, Ollama, payants…) : repliés, tout en bas."""
        autres = [f for f in ja.FOURNISSEURS if f["id"] not in ("gemini", "ollama")]
        payants = [f for f in autres if f.get("groupe") == "payant"]
        gratuits = [f for f in autres if f.get("groupe") == "gratuit"]
        ouverts = ui.assistants_etat.get("payants_ouverts", False)
        ouv = True
        branches = sum(1 for f in autres for c in d.get("comptes", []) if c.get("fournisseur") == f["id"])
        ui.section("Autres assistants")
        c2 = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        c2.pack(fill="x", padx=12, pady=9)
        texte(c2, "Choisissez un assistant, puis suivez les étapes : vous créez une clé sur son site, vous la collez "
                  "ici, Jarvis l'essaie." + (f" {branches} déjà ajouté(s) chez vous." if branches else ""))
        if not ouv:
            return
        texte(c2, "Les mentions « gratuit » et « payant » viennent des services eux-mêmes et peuvent changer : "
                  "vérifiez sur leur site avant de donner une carte bancaire.", haut=6)
        for f in autres:
            if f.get("groupe") == "gratuit" and f is gratuits[0]:
                ui.section("Gratuits")
            if f.get("groupe") == "payant" and f is payants[0]:
                connectes = sum(1 for p in payants for c in d.get("comptes", []) if c.get("fournisseur") == p["id"])
                ui.section("Payants (crédit ou abonnement nécessaire)")
                cp = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
                cp.pack(fill="x", padx=12, pady=9)
                texte(cp, f"{len(payants)} assistants qui demandent de payer pour marcher"
                          + (f", dont {connectes} déjà ajouté(s) chez vous" if connectes else "") + ".")
                ui.bouton(cp, "Masquer" if ouverts else "Voir les assistants payants",
                       lambda: (ui.assistants_etat.update(payants_ouverts=not ouverts), maj())).pack(anchor="w", pady=(6, 0))
            if f.get("groupe") == "autre" and (not payants or f is autres[-1]):
                ui.section("Autre service")
            if f.get("groupe") == "payant" and not ouverts:
                continue
            cadre = ui.ligne()
            g = ui.tk.Frame(cadre, bg=R.PANNEAU2)
            g.pack(side="left", padx=12, pady=8)
            ui.tk.Label(g, text=f["nom"], bg=R.PANNEAU2, fg=R.TEXTE, font=("Segoe UI Semibold", 10),
                     wraplength=ui.px(290), justify="left").pack(anchor="w")
            ui.tk.Label(g, text=f["gratuit"], bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(290),
                     justify="left").pack(anchor="w")
            deja = [c for c in d.get("comptes", []) if c.get("fournisseur") == f["id"]]
            if deja:
                prets = sum(1 for c in deja if c.get("actif", True))
                ui.tk.Label(g, text=("✓ Connecté" if len(deja) == 1 else f"✓ Connecté ({len(deja)} comptes)")
                         + ("" if prets == len(deja) else " (à vérifier dans la liste)"),
                         bg=R.PANNEAU2, fg="#5FBF7F", font=("Segoe UI Semibold", 10)).pack(anchor="w", pady=(2, 0))

            def choisir(i=f["id"]):
                ui.assistants_etat.update(fournisseur=i, message="", cle="", nom="", adresse="", modele="",
                                       avance=(i == "autre"), vers_etape2=True)
                maj()
            ui.bouton(cadre, "Ajouter un autre compte" if deja else "Choisir", choisir).pack(side="right", padx=12, pady=8)
    if f_choisi:
        c2 = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        c2.pack(fill="x", padx=12, pady=9)
        texte(c2, "Assistant choisi : " + f_choisi["nom"], fort=True)
        ui.bouton(c2, "Changer d'assistant",
               lambda: (ui.assistants_etat.update(fournisseur=None, message=""), maj())).pack(anchor="w", pady=(6, 0))

        sans_cle = bool(f_choisi.get("sans_cle"))
        c3 = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        c3.pack(fill="x", padx=12, pady=9)
        if sans_cle:
            texte(c3, "B. Prépare Ollama sur ce PC.", fort=True)
            texte(c3, f_choisi["aide"], haut=2)
            texte(c3, "Ollama n'a pas besoin de clé. Quand c'est prêt, passez à l'étape D.", haut=4)
        else:
            texte(c3, "B. Créez votre clé sur le site de l'assistant.", fort=True)
            texte(c3, "Une « clé API » est une longue suite de lettres et de chiffres, comme un mot de passe "
                      "spécial réservé aux programmes. Vous la créez vous-même, gratuitement, dans votre compte sur "
                      "le site de l'assistant. Votre vrai mot de passe ne sert qu'à vous connecter là-bas : "
                      "Jarvis ne le demande jamais.", haut=2)
            texte(c3, f_choisi["aide"], haut=4)
            texte(c3, "Gardez la clé secrète : ne la montrez à personne. Le site ne vous la montre souvent qu'une "
                      "seule fois, copiez-la tout de suite.", haut=4)
        if f_choisi.get("cle_url"):
            ui.bouton(c3, "Ouvrir le site de " + f_choisi["nom"].split(" (")[0],
                   lambda: webbrowser.open(f_choisi["cle_url"])).pack(anchor="w", pady=(8, 0))

        v_cle = ui.tk.StringVar(value=ui.assistants_etat["cle"])
        v_nom = ui.tk.StringVar(value=ui.assistants_etat["nom"])
        v_adr = ui.tk.StringVar(value=ui.assistants_etat["adresse"] or f_choisi["adresse"])
        v_mod = ui.tk.StringVar(value=ui.assistants_etat["modele"] or f_choisi["modele"])
        for var, cle_etat in ((v_cle, "cle"), (v_nom, "nom"), (v_adr, "adresse"), (v_mod, "modele")):
            var.trace_add("write", lambda *a, v=var, k=cle_etat: ui.assistants_etat.__setitem__(k, v.get()))

        def champ(parent, var, secret=False):
            e = ui.tk.Entry(parent, textvariable=var, bg=R.BORD, fg=R.TEXTE, insertbackground=R.TEXTE, relief="flat",
                         font=R.POLICE, width=44, show="•" if secret and not ui.assistants_etat["cle_visible"] else "")
            e.pack(anchor="w", pady=(4, 0), ipady=4)
            return e

        if not sans_cle:
            c4 = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
            c4.pack(fill="x", padx=12, pady=9)
            texte(c4, "C. Collez votre clé ici.", fort=True)
            texte(c4, "Dans votre navigateur, copiez la clé (Ctrl+C), puis cliquez sur « Coller » ci-dessous.", haut=2)
            e_cle = champ(c4, v_cle, secret=True)
            rang = ui.tk.Frame(c4, bg=R.PANNEAU2)
            rang.pack(anchor="w", pady=(6, 0))

            def coller():
                try:
                    v_cle.set(ui.racine.clipboard_get().strip())
                except Exception:
                    ui.assistants_etat["message"] = "Je ne trouve rien à coller : copiez d'abord la clé (Ctrl+C)."
                    maj()
            ui.bouton(rang, "Coller", coller, fort=True).pack(side="left", padx=(0, 8))
            ui.bouton(rang, "Masquer" if ui.assistants_etat["cle_visible"] else "Afficher",
                   lambda: (ui.assistants_etat.update(cle_visible=not ui.assistants_etat["cle_visible"]), maj())
                   ).pack(side="left")

        c5 = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        c5.pack(fill="x", padx=12, pady=9)
        texte(c5, "Réglages avancés (facultatif)", fort=True)
        texte(c5, "Vous pouvez ignorer cette partie : Jarvis choisit tout seul le bon modèle.", haut=2)
        if ui.assistants_etat["avance"]:
            texte(c5, "Nom pour vous y retrouver (par exemple « compte perso ») :", haut=6)
            champ(c5, v_nom)
            texte(c5, "Adresse du service :", haut=6)
            champ(c5, v_adr)
            texte(c5, "Modèle (laisse vide pour un choix automatique) :", haut=6)
            champ(c5, v_mod)
            ui.bouton(c5, "Masquer les réglages avancés",
                   lambda: (ui.assistants_etat.update(avance=False), maj())).pack(anchor="w", pady=(8, 0))
        else:
            ui.bouton(c5, "Afficher les réglages avancés",
                   lambda: (ui.assistants_etat.update(avance=True), maj())).pack(anchor="w", pady=(6, 0))

        def ajouter():
            if ui.assistants_etat["occupe"]:
                return
            if not ja.charger().get("consentement"):        # 1.86 : l'accord, au moment de brancher
                if not ui.accord_en_ligne(f_choisi["nom"].split(" (")[0]):
                    return
                ja.accepter_consentement(True)
            ok, msg, cid = ja.ajouter_compte(f_choisi["id"], v_cle.get(), v_mod.get(), v_adr.get(), v_nom.get())
            if not ok:
                ui.assistants_etat["message"] = msg
                ui.assistants_etat["aller"] = True
                return maj()
            ui.assistants_etat.update(occupe=True, message="Je teste votre assistant, quelques secondes…")

            def travail():
                try:
                    ok2, m2, genre = ja.tester_detail(cid)
                    if ok2:
                        ui.assistants_etat.update(fournisseur=None, cle="", nom="", adresse="", modele="")
                        m2 += " Il est dans votre liste, tout en bas. Vous pouvez en ajouter un autre juste ci-dessous."
                    elif genre in ("cle", "adresse", "modele", "autre"):
                        ja.supprimer_compte(cid)
                        m2 += " Je n'ai pas gardé ce compte : corrigez puis réessayez."
                    else:
                        ui.assistants_etat.update(fournisseur=None, cle="", nom="", adresse="", modele="")
                        m2 += " Je garde le compte : réessayez plus tard avec « Tester »."
                except Exception as erreur:
                    m2 = f"Le test a échoué ({erreur})."
                ui.assistants_etat.update(occupe=False, message=m2, aller=True)
                plus_tard(maj)
            R.threading.Thread(target=travail, daemon=True).start()
            ui.assistants_etat["aller"] = True
            maj()

        c6 = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        c6.pack(fill="x", padx=12, pady=9)
        texte(c6, "D. Ajoutez et testez." if not sans_cle else "D. Ajoutez et testez Ollama.", fort=True)
        texte(c6, "Jarvis enregistre votre clé (chiffrée par Windows, elle ne quitte pas ce PC) puis fait un petit "
                  "essai pour vérifier que tout fonctionne. Votre accord vous est demandé juste avant.", haut=2)
        ui.bouton(c6, "Ajouter et tester", ajouter, fort=True).pack(anchor="w", pady=(8, 0))

    # (le message est affiché juste sous le titre de l'étape 2, voir plus haut)

    if not vue_autres:
        # --- la liste
        ui.section("Mes assistants (dans l'ordre d'essai)")
        comptes = d.get("comptes", [])
        if not comptes:
            ui.tk.Label(ui.page, text="Aucun assistant ajouté pour l'instant.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE
                     ).pack(anchor="w", padx=22, pady=4)
        for rang_c, c in enumerate(comptes, 1):
            cc = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
            cc.pack(fill="x", padx=12, pady=9)
            texte(cc, f"{rang_c}. {ja.nom_affiche(c)}", fort=True)
            cle_claire = ja.dechiffrer_cle(c.get("cle", "")) if c.get("cle") else ""
            texte(cc, ("Clé " + ja.masquer(cle_claire) if cle_claire else "Sans clé") + " · modèle : "
                  + (c.get("modele") or "choisi automatiquement"), haut=2)
            if not c.get("actif", True):
                etat_txt, coul = "✖ Mis de côté" + (" : " + c["derniere_erreur"] if c.get("derniere_erreur") else ""), "#E06060"
            elif c.get("pause_jusqua", 0) > _t.time():
                etat_txt, coul = ("⏸ En pause (limite atteinte ou service en panne), reprise vers "
                                  + _t.strftime("%H:%M", _t.localtime(c["pause_jusqua"]))), "#E8A33D"
            else:
                etat_txt, coul = "✓ Prêt", "#5FBF7F"
            texte(cc, etat_txt, haut=2, couleur=coul)

            def tester_c(cid=c["id"]):
                if ui.assistants_etat["occupe"]:
                    return
                ui.assistants_etat.update(occupe=True, message="Je teste cet assistant, quelques secondes…")

                def travail():
                    try:
                        ok2, m2 = ja.tester(cid)
                    except Exception as erreur:
                        m2 = f"Le test a échoué ({erreur})."
                    ui.assistants_etat.update(occupe=False, message=m2)
                    plus_tard(maj)
                R.threading.Thread(target=travail, daemon=True).start()
                maj()

            def basculer(cid=c["id"], actif_now=c.get("actif", True)):
                ja.modifier_compte(cid, actif=not actif_now, pause_jusqua=0)
                maj()

            def retirer(cid=c["id"], nom=ja.nom_affiche(c)):
                if ui.messagebox.askyesno("Jarvis", f"Retirer {nom} de la liste ? La clé enregistrée sur ce PC sera "
                                                 "effacée. (Vous pourrez la rajouter plus tard.)", parent=ui.racine):
                    ja.supprimer_compte(cid)
                    maj()

            def deplacer(cid=c["id"], sens=0):
                ja.deplacer_compte(cid, sens)
                maj()
            r1 = ui.tk.Frame(cc, bg=R.PANNEAU2)
            r1.pack(anchor="w", pady=(8, 0))
            ui.bouton(r1, "Tester", tester_c).pack(side="left", padx=(0, 8))
            ui.bouton(r1, "Remettre en service" if not c.get("actif", True) else "Mettre de côté", basculer
                   ).pack(side="left", padx=(0, 8))
            ui.bouton(r1, "Retirer", retirer).pack(side="left")
            if len(comptes) > 1:
                r2 = ui.tk.Frame(cc, bg=R.PANNEAU2)
                r2.pack(anchor="w", pady=(6, 0))
                if rang_c > 1:
                    ui.bouton(r2, "Monter", lambda cid=c["id"]: deplacer(cid, -1)).pack(side="left", padx=(0, 8))
                if rang_c < len(comptes):
                    ui.bouton(r2, "Descendre", lambda cid=c["id"]: deplacer(cid, 1)).pack(side="left")

        # --- l'aide
        ui.section("En cas de problème")
        ch = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
        ch.pack(fill="x", padx=12, pady=9)
        texte(ch, "« La clé est refusée » : la clé est mal copiée, ou elle a expiré. Retirez l'assistant, recréez "
                  "une clé sur le site et recommencez. Copiez-la en entier, sans espace.")
        texte(ch, "« Limite atteinte » : vous avez utilisé tout votre quota (ou votre crédit) chez cet assistant. Jarvis le "
                  "met de côté une heure et passe au suivant.", haut=4)
        texte(ch, "« Impossible de joindre le service » : vérifiez votre connexion Internet. Pour l'IA locale (Ollama), "
                  "vérifiez qu'Ollama est bien ouvert sur ce PC (son icône près de l'horloge).", haut=4)
        texte(ch, "Tes clés sont chiffrées par Windows et restent sur ce PC : elles ne sont jamais envoyées sur "
                  "GitHub, ni dans les rapports de Jarvis.", haut=4)
        texte(ch, "Les prix et les offres gratuites sont ceux des entreprises : ils peuvent changer. Regardez "
                  "toujours sur leur site avant de donner une carte bancaire.", haut=4)
    if vue_autres and not f_choisi:
        liste_autres()

def page_son(ui):
    ui.vider()
    ui.titre("Son", "Le bip, la voix et l'écoute.")
    ui.section("Bips")
    for c in ("volume_bip", "volume_fin"):
        r = next(x for x in R.REGLAGES if x[0] == c)
        ui.reglage(c, r[2], r[3], r[6], "Son")
    cadre = ui.ligne()
    ui.tk.Label(cadre, text="Écouter les sons", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)

    def essayer():
        import jarvis_voix

        def jouer():
            jarvis_voix.bip()
            R.time.sleep(0.6)
            jarvis_voix.bip_fin_ecoute()
        R.threading.Thread(target=jouer, daemon=True).start()
    ui.bouton(cadre, "Essayer", essayer).pack(side="right", padx=12, pady=5)
    ui.section("Voix")
    import jarvis_voix
    cadre = ui.ligne()
    ui.tk.Label(cadre, text="Voix de Jarvis", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)
    actuelle = "Denise (femme)" if jarvis_voix.VOIX == jarvis_voix.VOIXS["denise"] else "Henri (homme)"
    ui.choix(cadre, actuelle, ["Henri (homme)", "Denise (femme)"],
          lambda n: jarvis_voix.regler_voix("denise" if n.startswith("Denise") else "henri")).pack(side="right", padx=12, pady=4)
    cadre = ui.ligne()
    ui.tk.Label(cadre, text="Vitesse de la voix", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)
    ui.curseur(cadre, int(jarvis_voix.VITESSE.rstrip("%")), -30, 50, 1,
            lambda v: jarvis_voix.regler_voix(vitesse=int(v)), "%").pack(side="right", padx=12)
    for c in ("variation",):
        r = next(x for x in R.REGLAGES if x[0] == c)
        ui.reglage(c, r[2], r[3], r[6], "Son")
    ui.section("Micro")
    cadre = ui.ligne()
    gauche = ui.tk.Frame(cadre, bg=R.PANNEAU2)
    gauche.pack(side="left", padx=12, pady=9)
    try:
        import jarvis_rapports
        import sounddevice as sd
        nom_micro = str(jarvis_rapports._nom_complet_micro(sd))
    except Exception:
        nom_micro = "Aucun micro trouvé"
    ui.tk.Label(gauche, text=nom_micro, bg=R.PANNEAU2, fg=R.TEXTE, font=("Segoe UI Semibold", 10), wraplength=ui.px(300),
             justify="left").pack(anchor="w")
    ui.tk.Label(gauche, text="Le micro qu'utilise Jarvis en ce moment. Pour en choisir un autre que celui de Windows : "
                          "« Choix des appareils », juste en dessous.",
             bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(300), justify="left").pack(anchor="w")
    ui.bouton(cadre, "Changer dans Windows", lambda: R.os.startfile("ms-settings:sound")).pack(side="right", padx=12, pady=8)
    ui.section("Choix des appareils")
    import jarvis_audio_choix as _ac
    WINDOWS_T, MEME_T = "Celui de Windows", "Comme la voix"
    etats = {}

    def _etat_texte():
        for cle_, lbl_ in list(etats.items()):
            try:
                lbl_.configure(text=_ac.texte_etat(cle_))
            except ui.tk.TclError:
                etats.pop(cle_, None)

    def appareil(libelle, cle_, noms, premier):
        """Une ligne : le nom de l'appareil choisi et la liste des appareils branchés."""
        cadre_ = ui.ligne()
        gauche_ = ui.tk.Frame(cadre_, bg=R.PANNEAU2)
        gauche_.pack(side="left", padx=12, pady=9)
        ui.tk.Label(gauche_, text=libelle, bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(anchor="w")
        etats[cle_] = ui.tk.Label(gauche_, text=_ac.texte_etat(cle_), bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE,
                               wraplength=ui.px(300), justify="left")
        etats[cle_].pack(anchor="w")
        valeur_ = _ac.choix(cle_)
        tous_ = list(noms)
        if valeur_ not in ("", _ac.MEME, _ac.WINDOWS) and valeur_ not in tous_:
            tous_.append(valeur_)                    # choisi mais plus branché : on le montre quand même
        court_ = {}                                  # le nom montré (court) -> le vrai nom
        for n_ in tous_:
            c_ = n_ if len(n_) <= 24 else n_[:23] + "…"
            while c_ in court_:
                c_ += "'"
            court_[c_] = n_
        options_ = list(premier) + list(court_)
        if valeur_ in ("", _ac.MEME):
            courant_ = options_[0]
        elif valeur_ == _ac.WINDOWS:
            courant_ = WINDOWS_T
        else:
            courant_ = next(c_ for c_, n_ in court_.items() if n_ == valeur_)

        def change_(nom_):
            if nom_ == MEME_T:
                _ac.regler(cle_, _ac.MEME)
            elif nom_ == WINDOWS_T:
                _ac.regler(cle_, "" if cle_ != "sons" else _ac.WINDOWS)
            else:
                _ac.regler(cle_, court_.get(nom_, nom_))
            _etat_texte()
            if cle_ == "voix":                       # le curseur de volume appartient au haut-parleur choisi
                ui.racine.after(80, ui.page_son)
        ui.choix(cadre_, courant_, options_, change_).pack(side="right", padx=12, pady=4)
        return cadre_

    try:
        micros_, parleurs_ = _ac.lister_micros(), _ac.lister_haut_parleurs()
    except Exception:
        micros_, parleurs_ = [], []

    # le micro : liste, bouton de test, barre de niveau
    cm_ = appareil("Micro", "micro", micros_, [WINDOWS_T])
    barre_ = ui.tk.Canvas(ui.page, height=1, bg=R.PANNEAU, highlightthickness=0)     # grandit au premier test (pas de vide avant)
    niveau_txt_ = ui.tk.Label(ui.page, text="", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left")

    def tester_micro_():
        if getattr(R.sys.modules.get("jarvis_claude"), "micro_coupe", False):      # 2.23 (n° 200)
            niveau_txt_.configure(text="Mon micro est coupé : rallumez-le d'abord (clic droit sur le réacteur), puis refaites le test.")
            return
        niveau_txt_.configure(text="Parlez un peu : j'écoute le micro pendant deux secondes...")
        barre_.delete("all")

        def mesurer():
            n_ = _ac.niveau_micro(2.0)
            try:
                ui.racine.after(0, lambda: montrer_niveau_(n_))
            except Exception:
                pass
        R.threading.Thread(target=mesurer, daemon=True).start()

    def montrer_niveau_(n_):
        try:
            barre_.delete("all")
            if n_ is None:
                niveau_txt_.configure(text="Ce micro ne répond pas. Essayez un autre, ou vérifiez qu'il est branché.")
                return
            barre_.configure(height=ui.px(12))
            largeur_ = max(ui.px(120), barre_.winfo_width() - 4)
            barre_.create_rectangle(2, 2, largeur_, ui.px(10), outline=R.DISCRET)
            barre_.create_rectangle(2, 2, 2 + int((largeur_ - 2) * n_ / 100), ui.px(10), fill=ui.accent["c"], outline="")
            niveau_txt_.configure(text=("Niveau du micro : %d %%. " % n_) + (
                "Je ne vous entends presque pas : parlez plus fort ou rapprochez-vous." if n_ < 8 else
                "C'est bon, je vous entends bien." if n_ < 85 else "Le son est très fort : éloignez-vous un peu."))
        except ui.tk.TclError:
            pass
    ui.bouton(cm_, "Tester", tester_micro_).pack(side="right", padx=4, pady=8)
    barre_.pack(anchor="w", fill="x", padx=22, pady=(2, 0))
    niveau_txt_.pack(anchor="w", padx=22, pady=(0, 2))

    # le haut-parleur de la voix : liste, test, volume de CE haut-parleur
    ch_ = appareil("Haut-parleur de la voix", "voix", parleurs_, [WINDOWS_T])
    retour_ = ui.tk.Label(ui.page, text="", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left")
    barres_ = {}

    def montrer_sortie_(cle__, phrase_, n_):
        try:
            barre__, texte__ = barres_[cle__]
            barre__.delete("all")
            if n_ is None:
                texte__.configure(text=phrase_ + " (Windows ne me dit pas le niveau de ce haut-parleur.)")
                return
            barre__.configure(height=ui.px(12))
            largeur_ = max(ui.px(120), barre__.winfo_width() - 4)
            barre__.create_rectangle(2, 2, largeur_, ui.px(10), outline=R.DISCRET)
            barre__.create_rectangle(2, 2, 2 + int((largeur_ - 2) * n_ / 100), ui.px(10), fill=ui.accent["c"], outline="")
            texte__.configure(text=phrase_ + (" Niveau du son sorti : %d %%. " % n_) + (
                "Aucun son n'est sorti : vérifiez que ce haut-parleur n'est pas coupé ou éteint." if n_ < 2 else
                "Le son sort bien de ce haut-parleur."))
        except (ui.tk.TclError, KeyError):
            pass

    def tester_sortie_(cle__):
        if cle__ in barres_:
            barres_[cle__][1].configure(text="Écoutez bien : je joue un petit son...")

        def jouer_():
            phrase_, n_ = _ac.tester_sortie_niveau(cle__)
            try:
                ui.racine.after(0, lambda: montrer_sortie_(cle__, phrase_, n_))
            except Exception:
                pass
        R.threading.Thread(target=jouer_, daemon=True).start()

    def barre_sortie_(cle__):
        barre__ = ui.tk.Canvas(ui.page, height=1, bg=R.PANNEAU, highlightthickness=0)
        texte__ = ui.tk.Label(ui.page, text="", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left")
        barre__.pack(anchor="w", fill="x", padx=22, pady=(2, 0))
        texte__.pack(anchor="w", padx=22, pady=(0, 2))
        barres_[cle__] = (barre__, texte__)
    ui.bouton(ch_, "Tester", lambda: tester_sortie_("voix")).pack(side="right", padx=4, pady=8)
    barre_sortie_("voix")
    cv_ = ui.ligne()
    ui.tk.Label(cv_, text="Volume de ce haut-parleur", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)
    ui.curseur(cv_, _ac.volume_actuel() or 50, 0, 100, 1, lambda v: _ac.regler_volume(v), "%").pack(side="right", padx=12)

    # les bips et les alertes
    cs_ = appareil("Bips et alertes", "sons", parleurs_, [MEME_T, WINDOWS_T])
    ui.bouton(cs_, "Tester", lambda: tester_sortie_("sons")).pack(side="right", padx=4, pady=8)
    barre_sortie_("sons")
    ui.tk.Label(ui.page, text="Le choix vaut pour tout le PC, tous les profils. Si l'appareil choisi n'est plus branché, "
                        "Jarvis reprend celui de Windows tout seul et vous le dit ; il reprend le vôtre dès qu'il est rebranché.",
             bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=(2, 6))
    ui.section("Écoute")
    for c in ("delai_suite",):
        r = next(x for x in R.REGLAGES if x[0] == c)
        ui.reglage(c, r[2], r[3], r[6], "Son")
    cadre = ui.ligne()
    ui.tk.Label(cadre, text="Pièce (sensibilité du micro)", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)
    ui.choix(cadre, R.choix_actuel("micro"), list(R.SENSIBILITE_MICRO), lambda n: R.regler("micro", n)).pack(side="right", padx=12, pady=4)
    cadre = ui.ligne()
    ui.tk.Label(cadre, text="Mot de réveil « Jarvis »", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)
    ui.choix(cadre, R.choix_actuel("reveil"), list(R.SENSIBILITE_REVEIL), lambda n: R.regler("reveil", n)).pack(side="right", padx=12, pady=4)
    ui.tk.Label(ui.page, text="« prudente » : il se réveille moins souvent par erreur quand on parle de lui ; "
                        "« sensible » : il répond plus facilement.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE,
             wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=6)
    ui.section("Mot d'appel")
    try:
        import jarvis_nom_appel
        import jarvis_enfant
        autre = jarvis_nom_appel.nom()

        def rafraichir_systeme():
            place = ui.toile.yview()[0]
            (ui.courant.get("f") or ui.page_son)()          # toute la catégorie « Voix et son » est redessinée
            ui.racine.update_idletasks()
            ui.toile.yview_moveto(place)

        def bascule_nom(v):
            if v:
                ui.plies["nom_appel_ouvert"] = True
            elif jarvis_nom_appel.nom() and not ui.messagebox.askyesno(
                    "Jarvis", f"Effacer votre nom d'appel « {jarvis_nom_appel.nom()} » ?\n\n"
                              "Jarvis ne répondra plus qu'à « Jarvis » (qui reste toujours actif).", parent=ui.racine):
                pass
            else:
                jarvis_nom_appel.effacer()
                ui.plies["nom_appel_ouvert"] = False
            rafraichir_systeme()

        cadre = ui.ligne()
        nom_perso = ui.tk.Label(cadre, text="Personnaliser le mot d'appel (en plus de « Jarvis »)", bg=R.PANNEAU2, fg=R.TEXTE,
                             font=R.POLICE, justify="left", anchor="w")
        ui.interrupteur(cadre, bool(autre) or ui.plies.get("nom_appel_ouvert", False), bascule_nom).pack(side="right", padx=12)
        nom_perso.pack(side="left", padx=12, pady=9, fill="x", expand=True)
        if autre or ui.plies.get("nom_appel_ouvert", False):
            cadre = ui.ligne()
            ui.tk.Label(cadre, text="Votre mot d'appel", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE).pack(side="left", padx=12, pady=9)
            nom_var = ui.tk.StringVar(value="")
            saisie = ui.tk.Entry(cadre, textvariable=nom_var, width=18, bg=R.BORD, fg=R.TEXTE, insertbackground=R.TEXTE,
                              relief="flat", font=R.POLICE, highlightthickness=1, highlightbackground=R.DISCRET,
                              highlightcolor=R.ACCENT)
            saisie.pack(side="right", padx=12, pady=6, ipady=4)

            def valider_nom(*_):
                ok, message = jarvis_nom_appel.demander_depuis_reglages(
                    nom_var.get(), jarvis_enfant.actif(), ui.jarvis_extras.invite())
                (ui.messagebox.showinfo if ok else ui.messagebox.showwarning)("Jarvis", message, parent=ui.racine)

            saisie.bind("<Return>", valider_nom)
            cadre = ui.tk.Frame(ui.page, bg=R.PANNEAU)
            cadre.pack(fill="x", padx=18, pady=(4, 0))
            ui.bouton(cadre, "Valider et lancer l'apprentissage", valider_nom, fort=True).pack(side="left", padx=(4, 6))
            if autre:
                ui.tk.Label(ui.page, text=f"Nom actuel : {autre}. Pour le changer, écrivez un autre nom et validez.",
                         bg=R.PANNEAU, fg=R.DISCRET, font=("Segoe UI", 9), wraplength=ui.px(420), justify="left",
                         anchor="w").pack(fill="x", padx=22, pady=(4, 0))
    except Exception as erreur:
        print("Réglages (mot d'appel) :", erreur)
    ui.remise_page("Son", ("micro", "reveil"), ui.page_son)

def bloc_claude(ui):
    """Claude, l'assistant principal : état, installation, connexion du compte. En haut de l'onglet Assistants."""
    import webbrowser
    import jarvis_claude_reglages as cr
    ui.section("Claude, l'assistant principal")
    ui.tk.Label(ui.page, text="Avec un abonnement Claude, Jarvis répond à n'importe quelle question et agit sur votre PC. "
                        "Ici, vous pouvez l'installer et relier votre compte, sans refaire l'installation.",
             bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22,
                                                                                           pady=(0, 4))
    carte_etat = ui.ligne()
    corps = ui.tk.Frame(carte_etat, bg=R.PANNEAU2)
    corps.pack(fill="x", padx=12, pady=9)
    t_titre = ui.tk.Label(corps, text="Je regarde où en est Claude…", bg=R.PANNEAU2, fg=R.TEXTE,
                       font=("Segoe UI Semibold", 10), wraplength=ui.px(480), justify="left")
    t_titre.pack(anchor="w")
    t_sous = ui.tk.Label(corps, text="", bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(480), justify="left")
    t_sous.pack(anchor="w", pady=(2, 0))
    t_message = ui.tk.Label(corps, text="", bg=R.PANNEAU2, fg=ui.accent["c"], font=R.POLICE, wraplength=ui.px(480), justify="left")
    t_message.pack(anchor="w", pady=(6, 0))
    boutons = ui.tk.Frame(ui.page, bg=R.PANNEAU)
    boutons.pack(fill="x", padx=18, pady=(6, 2))

    def vivante():
        try:
            return t_titre.winfo_exists()
        except Exception:
            return False

    def dans_fenetre(f):
        try:
            ui.racine.after(0, lambda: vivante() and f())
        except Exception:
            pass

    def afficher(etat_claude, message=""):
        if not vivante():
            return
        titre_txt, sous_txt = cr.TEXTES[etat_claude]
        t_titre.configure(text=titre_txt)
        t_sous.configure(text=sous_txt)
        t_message.configure(text=message)
        for w in boutons.winfo_children():
            w.destroy()
        if ui.claude_en_cours["v"]:
            return
        if etat_claude == "absent":
            ui.bouton(boutons, "Installer Claude", installer_claude, fort=True).pack(side="left", padx=2)
            ui.bouton(boutons, "Prendre un abonnement", lambda: webbrowser.open(cr.ADRESSE_ABONNEMENT)).pack(
                side="left", padx=8)
        elif etat_claude == "deconnecte":
            ui.bouton(boutons, "Connecter mon compte", connecter_claude, fort=True).pack(side="left", padx=2)
            ui.bouton(boutons, "Prendre un abonnement", lambda: webbrowser.open(cr.ADRESSE_ABONNEMENT)).pack(
                side="left", padx=8)
        else:
            ui.bouton(boutons, "Changer de compte", changer_compte).pack(side="left", padx=2)
        ui.bouton(boutons, "Actualiser", verifier).pack(side="left", padx=8)

    def verifier(message=""):
        t_titre.configure(text="Je regarde où en est Claude…")
        t_sous.configure(text="")

        def travail():
            e = cr.etat()
            cr.noter_session(e == "connecte")
            dans_fenetre(lambda: afficher(e, message))
        R.threading.Thread(target=travail, daemon=True).start()

    def occupe(texte):
        ui.claude_en_cours["v"] = True
        try:
            for w in boutons.winfo_children():
                w.destroy()
            t_message.configure(text=texte)
        except ui.tk.TclError:        # 14/12/2026 (PC b66ec1) : la page a été refermée entre-temps
            pass

    def fini(ok, message, redemarrer=False):
        ui.claude_en_cours["v"] = False
        if ok and redemarrer:
            def relancer():
                if ui.messagebox.askyesno("Jarvis", message + "\n\nJarvis doit redémarrer pour utiliser Claude. "
                                                  "Redémarrer maintenant ?", parent=ui.racine):
                    ui.racine.destroy()
                    ui.jarvis_claude.redemarrer()
                else:
                    verifier(message)
            dans_fenetre(relancer)
        else:
            dans_fenetre(lambda: verifier(message))

    def accord_claude():
        """1.86 : l'accord au moment de brancher Claude (plus de carte « Étape 1 » à part)."""
        return ui.messagebox.askyesno(
            "Jarvis", "Brancher Claude ?\n\nQuand Jarvis lui pose une question, le texte de ta question est envoyé "
                      "par Internet à Anthropic. Quand tu lui demandes d'agir sur ton PC (ouvrir, chercher, ranger), "
                      "Claude n'utilise que ce qu'il faut pour le faire.\n\nTu es d'accord ?", parent=ui.racine)

    def installer_claude():
        if not accord_claude():
            return
        if not ui.messagebox.askyesno("Jarvis", "Installer Claude Code (le programme officiel d'Anthropic, environ "
                                             "370 Mo) ? Cela prend plusieurs minutes.\n\nIl faut un abonnement "
                                             "Claude (Pro ou supérieur) pour l'utiliser.", parent=ui.racine):
            return
        occupe("Installation de Claude en cours, plusieurs minutes… Vous pouvez continuer à utiliser Jarvis.")

        def travail():
            ok, message = cr.installer()
            if not ok:
                return fini(False, message)
            dans_fenetre(lambda: t_message.configure(text="Claude est installé. Connexion de votre compte…"))
            ok2, message2 = cr.connecter()
            fini(ok2, message2 if ok2 else message + " " + message2, redemarrer=ok2)
        R.threading.Thread(target=travail, daemon=True).start()

    def connecter_claude():
        if not accord_claude():
            return
        occupe("Connexion demandée. Si une page s’ouvre, autorisez Claude Code avec votre compte existant.")
        annulation = R.threading.Event()
        termine = R.threading.Event()
        def secours():
            if termine.is_set():
                return
            t_message.configure(text="Aucune page ouverte ? Annulez cette tentative puis lancez "
                                "« claude auth login --claudeai » dans le Terminal Windows. "
                                "Une fois connecté, cliquez sur Actualiser. Aucun nouvel achat nécessaire.")
            ui.bouton(boutons, "Annuler la tentative", annulation.set).pack(side="left", padx=2)
        ui.racine.after(15000, lambda: vivante() and secours())

        def travail():
            try:
                ok, message = cr.connecter(annulation.is_set)
            except Exception:
                ok, message = False, "Connexion impossible. Vérifiez Claude Code puis cliquez sur Actualiser."
            termine.set()
            fini(ok, message, redemarrer=ok)
        R.threading.Thread(target=travail, daemon=True).start()

    def changer_compte():
        if not ui.messagebox.askyesno("Jarvis", "Délier le compte Claude de ce PC, puis en connecter un autre ?",
                                   parent=ui.racine):
            return
        occupe("Changement de compte…")

        def travail():
            cr.deconnecter()
            ok, message = cr.connecter()
            fini(ok, message, redemarrer=ok)
        R.threading.Thread(target=travail, daemon=True).start()

    if ui.claude_en_cours["v"]:
        afficher("absent" if not cr.installe() else "deconnecte", "Une opération est déjà en cours…")
        for w in boutons.winfo_children():
            w.destroy()
    else:
        verifier()
    ui.tk.Label(ui.page, text="À la voix : « premiers pas » rappelle ce que Claude apporte.", bg=R.PANNEAU, fg=R.DISCRET,
             font=R.POLICE, wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=8)

def bloc_chat(ui):
    """Tout en bas de l'onglet Assistance : la conversation avec le créateur, et une zone pour lui écrire."""
    import jarvis_chat
    ui.section("Discuter avec le créateur")
    ui.tk.Label(ui.page, text="Ne pas spammer, sinon vous serez bloqué et vous ne pourrez plus communiquer.", bg=R.PANNEAU,
             fg="#ff1a1a", font=("Segoe UI Semibold", 10), wraplength=ui.px(520), justify="left").pack(
        anchor="w", padx=22, pady=(0, 4))
    if not jarvis_chat.actif():
        ui.tk.Label(ui.page, text="Pas disponible en mode enfant ni en mode invité.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE,
                 wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=8)
        return
    ui.tk.Label(ui.page, text="Vos messages sont lus par le créateur de Jarvis, qui vous répond ici (en général dans la "
                        "journée). N'écrivez ni mot de passe ni information personnelle. Vous pouvez aussi dire : "
                        "« Jarvis, envoie un message à ton créateur ».", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE,
             wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 6))
    cadre = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
    cadre.pack(fill="both", expand=True, padx=12, pady=8)
    fil = ui.tk.Text(cadre, height=9, wrap="word", bg=R.PANNEAU2, fg=R.TEXTE, relief="flat", font=R.POLICE, bd=0,
                  highlightthickness=0, padx=4, pady=4, cursor="arrow")
    fil.pack(fill="both", expand=True)
    fil.tag_configure("date", foreground=R.DISCRET, font=("Segoe UI", 8))
    fil.tag_configure("moi", foreground=R.TEXTE, lmargin1=ui.px(70), lmargin2=ui.px(70))
    fil.tag_configure("lui", foreground=ui.accent["c"], lmargin1=ui.px(4), lmargin2=ui.px(4), rmargin=ui.px(60))
    fil.tag_configure("vide", foreground=R.DISCRET)
    fil.tag_configure("droite", justify="right")
    saisie = ui.tk.Text(cadre, height=3, wrap="word", bg=R.BORD, fg=R.TEXTE, insertbackground=R.TEXTE, relief="flat",
                     font=R.POLICE, highlightthickness=1, highlightbackground=R.SURVOL, highlightcolor=ui.accent["c"], padx=6, pady=4)
    saisie.pack(fill="x", pady=(8, 0))
    rang = ui.tk.Frame(cadre, bg=R.PANNEAU2)
    rang.pack(fill="x", pady=(6, 0))
    etat = ui.tk.Label(rang, text="", bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE, anchor="w", justify="left")

    def remplir():
        try:
            if not fil.winfo_exists():
                return
        except ui.tk.TclError:
            return
        fil.config(state="normal")
        fil.delete("1.0", "end")
        liste = jarvis_chat.messages()
        if not liste:
            fil.insert("end", "Aucun message pour l'instant. Écrivez ci-dessous, puis appuyez sur Envoyer.", "vide")
        for m in liste:
            qui = "Vous" if m["sens"] == "u" else "Le créateur de Jarvis"
            quand = R.time.strftime("%d/%m/%Y %H:%M", R.time.localtime(m.get("date") or 0))
            if m.get("attente"):
                quand += "  (pas encore parti : pas d'Internet)"
            cote = "moi" if m["sens"] == "u" else "lui"
            fil.insert("end", f"{qui}, {quand}\n", ("date", cote))
            fil.insert("end", m["texte"].strip() + "\n\n", (cote,))
        fil.config(state="disabled")
        fil.see("end")
        jarvis_chat.marquer_lu()

    def plus_tard():                 # appelé depuis le fil du tchat : on repasse par la boucle de la fenêtre
        try:
            ui.racine.after(0, remplir)
        except Exception:
            pass

    def envoyer_(*_):
        texte = saisie.get("1.0", "end").strip()
        if not texte:
            etat.config(text="Écrivez d'abord votre message.")
            return "break"
        if bouton_envoi_etat["occupe"]:          # un double clic n'envoie pas deux fois
            return "break"
        bouton_envoi_etat["occupe"] = True
        etat.config(text="Envoi en cours...")

        def tache():
            resultat, _ = jarvis_chat.envoyer(texte)

            def fin():
                bouton_envoi_etat["occupe"] = False
                try:
                    if resultat in ("envoye", "attente"):
                        saisie.delete("1.0", "end")
                    etat.config(text={"envoye": "Message envoyé. La réponse s'affichera ici.",
                                      "attente": "Pas d'Internet : le message partira tout seul plus tard.",
                                      "trop": "Trop de messages aujourd'hui. Réessayez demain.",
                                      "bloque": "Vous avez été bloqué : vos messages ne sont plus transmis.",
                                      "vide": "Le message est vide."}.get(resultat, "L'envoi n'a pas marché. Réessayez plus tard."))
                    remplir()
                except ui.tk.TclError:
                    pass
            ui.racine.after(0, fin)
        R.threading.Thread(target=tache, daemon=True).start()
        return "break"

    bouton_envoi_etat = {"occupe": False}

    def effacer_conv():
        if not jarvis_chat.messages():
            return
        if ui.messagebox.askyesno("Jarvis", "Effacer toute votre conversation avec le créateur, sur ce PC et chez lui ?",
                               parent=ui.racine):
            def tache():
                ok = jarvis_chat.effacer()
                ui.racine.after(0, lambda: (etat.config(text="Conversation effacée." if ok else
                                                     "Effacée sur ce PC. Pas d'Internet : effacez-la de nouveau plus tard."),
                                         remplir()))
            R.threading.Thread(target=tache, daemon=True).start()

    ui.bouton(rang, "Envoyer", envoyer_, fort=True).pack(side="right")
    ui.bouton(rang, "Effacer ma conversation", effacer_conv).pack(side="right", padx=(0, 8))
    etat.pack(side="left", fill="x", expand=True)
    saisie.bind("<Control-Return>", envoyer_)
    remplir()
    jarvis_chat.ecouter(plus_tard)
    jarvis_chat.onglet_ouvert(True)

    def fermeture(_e):
        jarvis_chat.oublier(plus_tard)
        jarvis_chat.onglet_ouvert(False)
    fil.bind("<Destroy>", fermeture, add="+")

def reserve_aux_adultes(ui, nom):
    """2.23 (n° 153) : la page remplacée par une phrase en mode enfant ou invité. Dans le doute, elle reste fermée."""
    try:
        import jarvis_enfant
        ferme = jarvis_enfant.actif() or ui.jarvis_extras.invite()
    except Exception as erreur:
        print("Réglages (profil) :", type(erreur).__name__)
        ferme = True
    if ferme:
        ui.vider()
        ui.titre(nom, "Ces réglages sont réservés aux adultes.")
        ui.tk.Label(ui.page, text="Cette page ne s'ouvre pas en mode enfant ni en mode invité. Pour la retrouver, il "
                            "faut revenir au profil d'un adulte.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE,
                 wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=12)
        return True
    ui.page.after_idle(lambda: _surveiller_profil(ui, nom))
    return False


def _surveiller_profil(ui, nom):
    """La page est ouverte et le mode enfant ou invité s'allume : elle se ferme toute seule."""
    try:
        temoin = ui.tk.Frame(ui.page, width=1, height=1)       # disparaît avec la page : la surveillance s'arrête alors
    except Exception:
        return

    def tour():
        try:
            if not temoin.winfo_exists():
                return
            if temoin.master is not ui.page:           # 2.24 : une autre page est à l'écran, elle ne doit pas être remplacée
                temoin.after(1500, tour)
                return
            import jarvis_enfant
            if jarvis_enfant.actif() or ui.jarvis_extras.invite():
                reserve_aux_adultes(ui, nom)
            else:
                temoin.after(1500, tour)
        except Exception as erreur:
            print("Réglages (profil) :", type(erreur).__name__)
    temoin.after(1500, tour)


def page_rapports(ui):
    if reserve_aux_adultes(ui, "Rapports"):
        return
    import jarvis_rapports
    import jarvis_rapports_ui
    ui.vider()
    ui.titre("Rapports", "Aider à améliorer Jarvis : ce que Jarvis envoie à son créateur, et quand. "
                      "Rien ne part sans votre accord, sauf un compteur anonyme que vous pouvez couper.")
    ui.section("Ce que j'accepte d'envoyer")
    # (l'élément de droite est placé AVANT le texte : il garde toujours sa place, et le texte passe à la ligne)
    cadre = ui.ligne()
    noms = list(jarvis_rapports.NIVEAUX.values())
    cles = list(jarvis_rapports.NIVEAUX)
    def encore_adulte():
        try:
            import jarvis_enfant
            return not jarvis_enfant.actif() and not ui.jarvis_extras.invite()
        except Exception:
            return False

    def niveau_choisi(n):
        if encore_adulte() and n in noms:
            jarvis_rapports.choisir_niveau(cles[noms.index(n)])
        page_rapports(ui)

    ui.choix(cadre, jarvis_rapports.NIVEAUX[jarvis_rapports.niveau()], noms,
             niveau_choisi).pack(side="right", padx=12, pady=4)
    R._texte_souple(ui.tk.Label(cadre, text="Rapport toutes les heures, s'il y a du nouveau (technique : seulement la phrase et la "
                                       "réponse des demandes confiées à une IA ou en erreur ; complet : toutes les conversations)",
                           wraplength=ui.px(330), justify="left", anchor="w", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE))
    # 2.20 (TonyNio) : la même ligne cliquable qu'à l'installation ; la page affichée, les conditions sont notées « vues »
    lien = ui.tk.Label(ui.page, text=jarvis_rapports_ui.LIEN_CONDITIONS, bg=R.PANNEAU, fg=R.TEXTE, cursor="hand2",
                       font=(R.POLICE[0], R.POLICE[1], "underline"), wraplength=ui.px(520), justify="left")
    lien.pack(anchor="w", padx=22, pady=(2, 6))
    lien.bind("<Button-1>", lambda e: jarvis_rapports_ui.ouvrir_conditions())
    ui.tk.Label(ui.page, text=jarvis_rapports_ui.NOUVEAU_CONDITIONS, bg=R.PANNEAU, fg=R.TEXTE, font=R.POLICE,
                wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 6))
    jarvis_rapports_ui.noter_conditions_vues()
    if jarvis_rapports.niveau() == "complet" and jarvis_rapports.gere_audio224(jarvis_rapports._version_en_cours()):
        long = jarvis_rapports.accord_long()
        decision = (jarvis_rapports.valeur("id"), jarvis_rapports.valeur("choisi_le"))

        def modifier_duree():
            if (jarvis_rapports.niveau() != "complet" or jarvis_rapports.accord_long() != long
                    or decision != (jarvis_rapports.valeur("id"), jarvis_rapports.valeur("choisi_le"))
                    or not encore_adulte()):
                page_rapports(ui)
                return
            jarvis_rapports.choisir_niveau("complet", accord_audio224=not long)
            page_rapports(ui)

        ui.bouton(ui.page, "Revenir à 10 secondes" if long else "Confirmer le rapport complet avec des extraits de 20 s",
                  modifier_duree).pack(anchor="w", padx=22, pady=(0, 6))
    cadre = ui.ligne()
    ui.interrupteur(cadre, jarvis_rapports.valeur("compteur", True),
                 lambda v: jarvis_rapports.regler("compteur", bool(v))).pack(side="right", padx=12)
    R._texte_souple(ui.tk.Label(cadre, text="Compteur anonyme (combien de personnes utilisent Jarvis, sur quel "
                                       "type de PC, et si l'écoute Parakeet s'est bien installée)",
                           wraplength=ui.px(400), justify="left", anchor="w", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE))
    cadre = ui.ligne()
    ui.interrupteur(cadre, jarvis_rapports.valeur("testeur", False),
                 lambda v: jarvis_rapports.regler("testeur", bool(v))).pack(side="right", padx=12)
    R._texte_souple(ui.tk.Label(cadre, text="Je veux tester les nouvelles versions en avance", wraplength=ui.px(400),
                           justify="left", anchor="w", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE))
    cadre = ui.ligne()
    ui.interrupteur(cadre, jarvis_rapports.valeur("annonces", True),
                 lambda v: jarvis_rapports.regler("annonces", bool(v))).pack(side="right", padx=12)
    R._texte_souple(ui.tk.Label(cadre, text="Annonces de Jarvis : une courte phrase signée du créateur, dite une seule fois "
                                       "(rien n'est envoyé)",
                           wraplength=ui.px(400), justify="left", anchor="w", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE))
    ui.tk.Label(ui.page, text="Pour signaler un problème ou proposer une amélioration : rubrique Aide.", bg=R.PANNEAU,
             fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=(6, 0))
    ui.section("Mes données")

    def voir():                                    # 2.23 (n° 205) : une petite fenêtre en français, plus un fichier .json à ouvrir
        jarvis_rapports_ui.ouvrir_apercu()

    def effacer():
        if not ui.messagebox.askyesno("Jarvis", "Effacer tout ce qui a été envoyé depuis ce PC, et le journal en "
                                             "attente sur ce PC ?", parent=ui.racine):
            return
        ok = jarvis_rapports.effacer_mes_donnees()
        ui.messagebox.showinfo("Jarvis", "C'est fait : vos données sont effacées." if ok else
                            "Le journal de ce PC est vidé, mais le dépôt n'a pas répondu (Internet ?). "
                            "Réessayez plus tard.", parent=ui.racine)
    cadre = ui.ligne()
    ui.bouton(cadre, "Voir ce qui partirait", voir).pack(side="left", padx=12, pady=8)
    ui.bouton(cadre, "Effacer mes données", effacer).pack(side="left", pady=8)
    ui.bouton(cadre, "Page d'information", jarvis_rapports_ui.ouvrir_page_info).pack(side="left", padx=12, pady=8)
    # Jarvis 2 : le détail (une vingtaine de lignes) se déplie d'un clic, au lieu de remplir la page
    bloc_detail = ui.tk.Frame(ui.page, bg=R.PANNEAU)
    bloc_detail.pack(anchor="w", fill="x", padx=22, pady=(8, 12))
    texte_detail = ui.tk.Label(bloc_detail, text=jarvis_rapports_ui.DETAIL, bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE,
                            wraplength=ui.px(520), justify="left")
    tete_detail = ui.tk.Label(bloc_detail, text="▸  Ce que contient chaque rapport", bg=R.PANNEAU, fg=R.ACCENT,
                           font=R.POLICE, cursor="hand2", anchor="w")
    tete_detail.pack(anchor="w")

    detail_ouvert = {"oui": False}

    def basculer_detail(_e=None):
        if detail_ouvert["oui"]:
            texte_detail.pack_forget()
            tete_detail.configure(text="▸  Ce que contient chaque rapport")
        else:
            texte_detail.pack(anchor="w", pady=(6, 0))
            tete_detail.configure(text="▾  Ce que contient chaque rapport")
        detail_ouvert["oui"] = not detail_ouvert["oui"]
    tete_detail.bind("<Button-1>", basculer_detail)

    # Les dernières demandes dites à voix haute sont gardées sur ce PC pour régler l'écoute (les extraits du rapport complet sont à part)
    ui.section("Mes enregistrements de voix")
    dossier_sons = R.jarvis_config.chemin("enregistrements")

    def nombre_sons():
        try:
            return sum(1 for f in R.os.listdir(dossier_sons) if f.endswith(".wav"))
        except OSError:
            return 0

    texte_sons = ui.tk.StringVar(ui.racine)

    def maj_sons():
        n = nombre_sons()
        texte_sons.set(f"Jarvis garde sur ce PC le son de vos dernières demandes ({n} en ce moment), avec ce qu'il "
                       "a compris. Ces enregistrements ne sont pas envoyés, et les plus anciens s'effacent tout seuls. "
                       + ("Avec le rapport « Complet », que vous avez choisi, un court extrait d'une demande ratée "
                          f"({20 if jarvis_rapports.accord_long() else 10} secondes au plus) peut partir à part." if jarvis_rapports.niveau() == "complet" else
                          "Avec votre choix actuel, aucun son de votre voix ne part."))

    def effacer_sons():
        if not ui.messagebox.askyesno("Jarvis", "Effacer tous les enregistrements de vos demandes gardés sur ce PC ?",
                                   parent=ui.racine):
            return
        restants = R.effacer_enregistrements_voix()
        maj_sons()
        ui.messagebox.showinfo("Jarvis", "C'est fait : les enregistrements sont effacés." if not restants else
                            "Une partie n'a pas pu être effacée (un fichier est en cours d'écriture). Réessayez.",
                            parent=ui.racine)
    maj_sons()
    cadre = ui.ligne()
    ui.bouton(cadre, "Effacer mes enregistrements", effacer_sons).pack(side="right", padx=12, pady=8)
    ui.tk.Label(cadre, textvariable=texte_sons, wraplength=ui.px(300), justify="left", bg=R.PANNEAU2, fg=R.TEXTE,
             font=R.POLICE).pack(side="left", padx=12, pady=9)

def bloc_obsidian(ui):
    carte = ui.carte_action
    try:
        import jarvis_enfant
        if jarvis_enfant.actif() or ui.jarvis_extras.invite():
            ui.section("Obsidian : le cerveau de Jarvis")
            ui.tk.Label(ui.page, text="Réservé aux parents : ne s'ouvre pas en mode enfant ni en mode invité.", bg=R.PANNEAU,
                     fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=6)
            return
    except Exception:
        pass
    ui.section("Réglages d'Obsidian")
    try:
        import jarvis_obsidian
        ob = jarvis_obsidian.reglages()

        def choisir_dossier():
            depart = ob["dossier"] if R.os.path.isdir(ob["dossier"]) else R.os.path.join(R.os.path.expanduser("~"), "Documents")
            chemin = ui.filedialog.askdirectory(parent=ui.racine, title="Choisir le dossier de mes notes (coffre Obsidian)",
                                             initialdir=depart if R.os.path.isdir(depart) else None, mustexist=True)
            if not chemin:
                return False
            chemin = R.os.path.normpath(chemin)
            refus = jarvis_obsidian.dossier_refuse(chemin)
            if refus:
                ui.messagebox.showwarning("Jarvis", refus, parent=ui.racine)
                return False
            if not jarvis_obsidian.est_coffre(chemin) and not ui.messagebox.askyesno(
                    "Jarvis", "Ce dossier n'est pas un coffre Obsidian (il n'a pas de dossier « .obsidian »).\n\n"
                              "Jarvis peut quand même y écrire et y chercher des notes (fichiers .md). Le garder ?",
                    parent=ui.racine):
                return False
            jarvis_obsidian.regler(dossier=chemin)
            return True

        def revenir():
            """La page est refaite : on reste sur le réglage Obsidian (sinon elle remonte tout en haut)."""
            try:
                ui.aller("Mémoire", "Notes Obsidian : Jarvis écrit et cherche dans mes notes")
            except Exception:
                ui.page_memoire()

        def guide_obsidian():
            """Le guide pas à pas (fenêtre à part) ; quand il active les notes, la page se met à jour toute seule."""
            avant = jarvis_obsidian.reglages()
            __import__("jarvis_guide_obsidian").ouvrir()
            fin = R.time.time() + 1800

            def guetter():
                try:
                    if not ui.racine.winfo_exists():
                        return
                except Exception:
                    return
                if jarvis_obsidian.reglages() != avant:
                    revenir()
                elif R.time.time() < fin:
                    ui.racine.after(1500, guetter)
            ui.racine.after(1500, guetter)

        def basculer_obsidian(v):
            if v and not R.os.path.isdir(jarvis_obsidian.reglages()["dossier"]):
                guide_obsidian()                 # première fois : le guide explique tout, pas à pas
                ui.racine.after(10, revenir)        # l'interrupteur reste éteint tant que le guide n'a pas fini
                return
            jarvis_obsidian.regler(actif=v)
            ui.racine.after(10, revenir)

        def changer_dossier():
            if choisir_dossier():
                ui.racine.after(10, revenir)

        cadre = ui.ligne()
        gauche = ui.tk.Frame(cadre, bg=R.PANNEAU2)
        gauche.pack(side="left", padx=12, pady=9)
        ui.tk.Label(gauche, text="Notes Obsidian : Jarvis écrit et cherche dans mes notes", bg=R.PANNEAU2, fg=R.TEXTE,
                 font=("Segoe UI Semibold", 10), wraplength=ui.px(300), justify="left").pack(anchor="w")
        ui.tk.Label(gauche, text=("« Note dans mes notes : … », « cherche dans mes notes … », « ouvre ma note du jour ». "
                               "Jarvis ajoute seulement à la fin de la note du jour : il n'efface jamais rien."
                               + (" Son cerveau est aussi dans le dossier « Mémoire de Jarvis » : une note par "
                                  "thème, reliées entre elles. Ce que vous y effacez, il l'oublie ; ce que vous y "
                                  "ajoutez, il le retient." if jarvis_obsidian.obsidian_installe()
                                  else ""))
                 if ob["actif"] else
                 "Éteint : « note dans mes notes » va dans les notes habituelles de Jarvis. Obsidian n'a pas besoin "
                 "d'être installé : un coffre est un simple dossier de notes.",
                 bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(300), justify="left").pack(anchor="w")
        ui.interrupteur(cadre, ob["actif"], basculer_obsidian).pack(side="right", padx=12)
        carte("Besoin d'aide ?", "Le guide explique tout, pas à pas : installer Obsidian, créer votre coffre, "
              "faire un essai.", "Me guider pas à pas", guide_obsidian, not ob["actif"])
        if ob["actif"] and R.os.path.isdir(ob["dossier"]):      # la configuration est finie : comment s'en servir
            carte("Comment utiliser Obsidian", "Vos notes, la mémoire de Jarvis, ses thèmes : comment les lire, les "
                  "modifier et les ranger.", "Comment ça marche", lambda: __import__("jarvis_aide_obsidian").ouvrir(),
                  True)
        if ob["dossier"]:
            present = R.os.path.isdir(ob["dossier"])
            carte("Dossier : " + (R.os.path.basename(ob["dossier"].rstrip("\\/")) or ob["dossier"]),
                  ob["dossier"] + ("" if present else "  (introuvable : disque débranché ?)"),
                  "Changer de dossier", changer_dossier, not present)
    except Exception as erreur:
        print("Réglages (Obsidian) :", erreur)

def page_accueil(ui):
    ui.vider()
    try:
        qui = ui.jarvis_profils.prenom_actif() or ""
    except Exception:
        qui = ""
    ui.titre("Bonjour" + (" " + qui if qui else ""),
          "Tous les réglages de Jarvis, rangés par thème. Commencez par les deux essentiels : son cerveau (les "
          "assistants IA) et sa mémoire.")
    try:
        import jarvis_enfant
        reserve = jarvis_enfant.actif() or ui.jarvis_extras.invite()
    except Exception:
        reserve = False
    ui.section("L'essentiel")
    try:
        import jarvis_assistants as ja_
        gemini_ok = any(c_.get("fournisseur") == "gemini" for c_ in ja_.charger().get("comptes", []))
    except Exception:
        gemini_ok = True
    claude_ok = R._claude_relie()          # Jarvis 2 : Claude relié -> Gemini n'est qu'un secours, sans carte qui brille
    ca = (ui.carte_lumineuse("gemini") if (not gemini_ok and not claude_ok and not reserve)
          else ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2))
    if gemini_ok or claude_ok or reserve:
        ca.pack(fill="x", padx=12, pady=9)
    ui.tk.Label(ca, text="Assistants IA : le cerveau de Jarvis", bg=R.PANNEAU2, fg=R.TEXTE, font=(ui.HUD, 14)).pack(anchor="w")
    ui.tk.Label(ca, text=("✓ Gemini est connecté. Claude, s'il est installé, reste le premier interrogé."
                       if gemini_ok else
                       "✓ Claude est relié : c'est lui qui répond. Gemini (gratuit) peut servir de secours "
                       "quand Claude atteint sa limite."
                       if claude_ok else
                       "Gemini n'est pas encore connecté : c'est gratuit, et je vous guide pas à pas. Sans assistant "
                       "IA, Jarvis ne fait que les commandes simples."),
             bg=R.PANNEAU2, fg="#5FBF7F" if (gemini_ok or claude_ok) else R.TEXTE,
             font=("Segoe UI Semibold", 10) if (gemini_ok or claude_ok) else R.POLICE,
             wraplength=ui.px(470), justify="left").pack(anchor="w", pady=(3, 0))
    ra = ui.tk.Frame(ca, bg=R.PANNEAU2)
    ra.pack(anchor="w", pady=(10, 0))
    if not gemini_ok and not reserve:
        ui.bouton(ra, "Connecter Gemini", lambda: __import__("jarvis_guide_ia").ouvrir(),
               fort=not claude_ok).pack(side="left", padx=(0, 8))
    ui.bouton(ra, "Ouvrir Assistants IA", lambda: ui.aller("Assistants"), fort=gemini_ok or claude_ok).pack(side="left")
    relie = ui.obsidian_relie()
    # Jarvis 2 : la mémoire marche toute seule ; Obsidian est une option pour la voir en notes (sans carte qui brille)
    co = ui.tk.Frame(ui.ligne(), bg=R.PANNEAU2)
    co.pack(fill="x", padx=12, pady=9)
    ui.tk.Label(co, text="Mémoire de Jarvis", bg=R.PANNEAU2, fg=R.TEXTE, font=(ui.HUD, 14)).pack(anchor="w")
    ui.tk.Label(co, text=("✓ Jarvis retient tout seul ce qui compte pour vous, et Obsidian est relié : vous lisez et "
                       "corrigez sa mémoire en notes." if relie else
                       "Jarvis retient tout seul ce qui compte pour vous. En option : reliez Obsidian (gratuit) "
                       "pour lire, corriger et voir sa mémoire en graphique."),
             bg=R.PANNEAU2, fg="#5FBF7F" if relie else R.TEXTE, font=("Segoe UI Semibold", 10) if relie else R.POLICE,
             wraplength=ui.px(470), justify="left").pack(anchor="w", pady=(3, 0))
    ro = ui.tk.Frame(co, bg=R.PANNEAU2)
    ro.pack(anchor="w", pady=(10, 0))
    ui.bouton(ro, "Ouvrir Mémoire", lambda: ui.aller("Mémoire"), fort=True).pack(side="left", padx=(0, 8))
    if relie:
        ui.bouton(ro, "Ouvrir dans Obsidian", ui.ouvrir_memoire_obsidian).pack(side="left")
    elif not reserve:
        ui.bouton(ro, "Relier Obsidian", lambda: __import__("jarvis_guide_obsidian").ouvrir()).pack(side="left")
    ui.section("Tous les réglages")
    grille = ui.tk.Frame(ui.page, bg=R.PANNEAU)
    grille.pack(fill="x", padx=ui.px(20), pady=(2, 10))
    for col_ in (0, 1):
        grille.columnconfigure(col_, weight=1, uniform="tuiles")
    RESUMES = (("Voix et son", "La voix de Jarvis, le micro, le mot d'appel, les bips, la conversation vocale."),
               ("Apparence", "Le thème du réacteur, ses couleurs, sa taille, le mode nuit, l'ancien ou le nouveau réacteur."),
               ("Comptes et maison", "L'agenda, les mails, Telegram sur le téléphone, Home Assistant."),
               ("Personnes", "Les profils de la famille et le mode enfant."),
               ("Vie privée", "L'historique des demandes, les rapports envoyés au créateur."),
               ("Mon PC", "Le démarrage, les alertes et automatismes, la vitesse (Mode léger), la sauvegarde, la santé du PC."),
               ("Aide", "Écrire au créateur, les commandes vocales, la version, les mises à jour, soutenir Jarvis."))
    for i_, (cat_, resume) in enumerate(RESUMES):
        tuile = ui.tk.Frame(grille, bg=R.PANNEAU2, highlightthickness=1, highlightbackground=R._hex(R._melange(R._rgb(R.BORD), R._rgb(ui.accent["c"]), 0.25)),
                         cursor="hand2")
        tuile.grid(row=i_ // 2, column=i_ % 2, sticky="nsew", padx=ui.px(4), pady=ui.px(4))
        haut_t = ui.tk.Frame(tuile, bg=R.PANNEAU2, cursor="hand2")
        haut_t.pack(fill="x", padx=12, pady=(10, 0))
        ic_t = ui.tk.Label(haut_t, text=ui.icones.get(cat_, ""), bg=R.PANNEAU2, fg=ui.accent["c"], font=("Segoe MDL2 Assets", 13), cursor="hand2")
        ic_t.pack(side="left")
        nom_t = ui.tk.Label(haut_t, text=ui.LIBELLES.get(cat_, cat_), bg=R.PANNEAU2, fg=R.TEXTE, font=(ui.HUD, 12), cursor="hand2")
        nom_t.pack(side="left", padx=(8, 0))
        fl_t = ui.tk.Label(haut_t, text="›", bg=R.PANNEAU2, fg=R.DISCRET, font=("Segoe UI", 14), cursor="hand2")
        fl_t.pack(side="right")
        res_t = ui.tk.Label(tuile, text=resume, bg=R.PANNEAU2, fg=R.DISCRET, font=("Segoe UI", 9), justify="left", anchor="w",
                         cursor="hand2")
        res_t.pack(fill="x", padx=12, pady=(3, 11))
        res_t.bind("<Configure>", lambda e, l_=res_t: R._plier(l_, max(ui.px(80), e.width - 4)), add="+")
        for w_ in (tuile, haut_t, ic_t, nom_t, fl_t, res_t):
            w_.bind("<Button-1>", lambda e, c_=cat_: ui.ouvrir_rubrique(c_))
            w_.bind("<Enter>", lambda e, tu_=tuile, f_=fl_t: (tu_.configure(highlightbackground=ui.accent["c"]), f_.configure(fg=ui.accent["c"])))
            w_.bind("<Leave>", lambda e, tu_=tuile, f_=fl_t: (tu_.configure(highlightbackground=R._hex(R._melange(R._rgb(R.BORD), R._rgb(ui.accent["c"]), 0.25))),
                                                              f_.configure(fg=R.DISCRET)))
    ui.tk.Label(ui.page, text="Astuce : tapez un mot dans « Rechercher un réglage », en haut à gauche, pour aller tout droit au "
                        "bon endroit. Tout s'applique tout de suite, sauf mention « au prochain démarrage ».",
             bg=R.PANNEAU, fg=R.DISCRET, font=("Segoe UI", 9), wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=(4, 14))

def page_comptes(ui):
    ui.vider()
    try:
        qui = ui.jarvis_profils.prenom_actif() or ""
    except Exception:
        qui = ""
    ui.titre("Comptes" + (f" de {qui}" if qui else ""),
          "Chaque profil a sa boîte mail et son agenda, et ne voit que les siens : ici, ceux du profil en cours. "
          "Les liens et les mots de "
          "passe restent sur ce PC, dans le coffre de Windows.")
    try:
        import jarvis_enfant
        reserve = jarvis_enfant.actif() or ui.jarvis_extras.invite()
    except Exception:
        reserve = False
    if reserve:
        ui.tk.Label(ui.page, text="Ces réglages sont réservés aux parents : ils ne s'ouvrent pas en mode enfant ni en "
                            "mode invité.", bg=R.PANNEAU, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(520),
                 justify="left").pack(anchor="w", padx=22, pady=12)
        return

    def carte(texte, sous, libelle, action, fort):
        cadre = ui.ligne()
        gauche = ui.tk.Frame(cadre, bg=R.PANNEAU2)
        gauche.pack(side="left", padx=12, pady=9)
        ui.tk.Label(gauche, text=texte, bg=R.PANNEAU2, fg=R.TEXTE, font=("Segoe UI Semibold", 10), wraplength=ui.px(300),
                 justify="left").pack(anchor="w")
        if sous:
            ui.tk.Label(gauche, text=sous, bg=R.PANNEAU2, fg=R.DISCRET, font=R.POLICE, wraplength=ui.px(300),
                     justify="left").pack(anchor="w")
        ui.bouton(cadre, libelle, action, fort=fort).pack(side="right", padx=12, pady=8)

    ui.section("Agenda")
    try:
        import jarvis_agenda_ui
        relie = jarvis_agenda_ui.relie()
        service = jarvis_agenda_ui.nom_service(jarvis_agenda_ui.service_relie())
        foyer = jarvis_agenda_ui.agenda_du_foyer()
        carte(("✓ Agenda " + service + " relié." if service else "✓ Un agenda est relié.") if relie
              else "Vous lisez l'agenda du foyer." if foyer else "Aucun agenda relié.",
              "« Qu'est-ce que j'ai demain ? », rappel la veille au soir." if relie else
              "Vous pouvez relier le vôtre : Google Agenda, Outlook, iCloud ou un autre." if foyer else
              "Google Agenda, Outlook, iCloud ou un autre.",
              "Changer ou retirer" if relie else "Relier mon agenda", jarvis_agenda_ui.ouvrir, not relie)
    except Exception as erreur:
        print("Réglages (agenda) :", erreur)
    ui.section("Boîte mail")
    try:
        import jarvis_mails
        import jarvis_mails_ui
        adresse = jarvis_mails_ui.compte_relie()
        nom = jarvis_mails.reglages(adresse)["nom"] if adresse else ""
        carte(("✓ " + adresse) if adresse else "Aucune boîte mail reliée.",
              (("Autre messagerie" if nom == "ta messagerie" else "Boîte mail " + nom)
               + " reliée. « Est-ce que j'ai des nouveaux mails ? »") if adresse else
              "Gmail, Orange, Free, La Poste, Yahoo, iCloud ou une autre.",
              "Changer ou retirer" if adresse else "Relier ma boîte mail", jarvis_mails_ui.ouvrir, not adresse)
    except Exception as erreur:
        print("Réglages (mails) :", erreur)
    ui.section("Téléphone (Telegram)")
    try:
        import jarvis_telegram
        import jarvis_telegram_ui
        if jarvis_telegram_ui.deja_relie():
            robot = jarvis_telegram.reglages().get("robot")

            def deconnecter_telegram():
                if ui.messagebox.askyesno("Jarvis", "Déconnecter Telegram ?\n\nJarvis ne répondra plus à votre robot, et "
                                                 "la clé sera retirée du coffre de Windows.", parent=ui.racine):
                    jarvis_telegram.oublier()
                    ui.page_comptes()
            carte("✓ Telegram relié" + (f" (robot @{robot})" if robot else "") + ".",
                  "Écrivez ou envoyez un vocal à votre robot, même loin de la maison : Jarvis vous demande toujours de "
                  "confirmer, et répond par écrit. Pour tout ce PC.",
                  "Déconnecter", deconnecter_telegram, False)
        else:
            carte("Telegram n'est pas relié.",
                  "Parlez à Jarvis depuis votre téléphone, même loin de la maison : par écrit ou en vocal. Gratuit.",
                  "Me guider pas à pas", jarvis_telegram_ui.ouvrir, True)
    except Exception as erreur:
        print("Réglages (Telegram) :", erreur)
    ui.section("Home Assistant")
    def maison():
        import jarvis_maison_ui
        jarvis_maison_ui.ouvrir(ui)
    carte("Appareils de la maison", "Associe les appareils autorisés pour ce profil. Les appareils Tuya doivent "
          "déjà apparaître dans Home Assistant.", "Configurer", maison, False)
    carte("Guide de la maison connectée", "Chaque étape en images, avant de relier Home Assistant.", "Me guider pas à pas",
          lambda: __import__("jarvis_guide_maison").ouvrir(ui, "maison"), False)
    ui.section("Télé")
    carte("Relier ma télé", "Samsung, LG, Android TV, Google TV, Freebox Player ou Apple TV : le guide en images, selon la marque.",
          "Me guider pas à pas", lambda: __import__("jarvis_guide_maison").ouvrir(ui, "tele"), False)
    ui.section("Navigateur")
    try:
        import jarvis_web
        nav = jarvis_web.navigateur_par_defaut()
        carte(nav["nom"], "C'est le navigateur choisi dans Windows. Jarvis l'utilise pour « ouvre le navigateur » "
                          "et « où j'en étais ? ».",
              "Changer dans Windows", lambda: R.os.startfile("ms-settings:defaultapps"), False)
    except Exception as erreur:
        print("Réglages (navigateur) :", erreur)
    bas = ui.tk.Frame(ui.page, bg=R.PANNEAU)
    bas.pack(fill="x", padx=18, pady=(14, 4))
    ui.bouton(bas, "Actualiser", ui.page_comptes).pack(side="left")
    ui.tk.Label(ui.page, text="À la voix : « relie mon agenda », « relie mes mails », « connecte Telegram ».", bg=R.PANNEAU, fg=R.DISCRET,
             font=R.POLICE, wraplength=ui.px(520), justify="left").pack(anchor="w", padx=22, pady=8)

def _option_annonces_maj(ui):
    import jarvis_maj
    cadre = ui.ligne()
    ui.interrupteur(cadre, not jarvis_maj.annonces_ecrites(),
                    lambda actif: jarvis_maj.regler_annonces_ecrites(not actif)).pack(side="right", padx=12)
    R._texte_souple(ui.tk.Label(cadre, text="Annoncer les mises à jour à voix haute",
                                wraplength=ui.px(400), justify="left", anchor="w",
                                bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE))


def page_a_propos(ui):
    ui.vider()
    ui.titre("À propos")
    for texte in (f"Jarvis, version {ui.jarvis_claude.VERSION}", "Assistant vocal pour Windows, par TonyNio.",
                  "Licence PolyForm Strict 1.0.0.", "github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio"):
        ui.tk.Label(ui.page, text=texte, bg=R.PANNEAU, fg=R.TEXTE if texte.startswith("Jarvis") else R.DISCRET,
                 font=R.POLICE_TITRE if texte.startswith("Jarvis") else R.POLICE).pack(anchor="w", padx=22, pady=3)
    ui.section("Mises à jour")
    _option_annonces_maj(ui)
    cadre = ui.ligne()
    etat = ui.tk.Label(cadre, text="Vérifie s'il existe une version plus récente sur GitHub.", bg=R.PANNEAU2, fg=R.TEXTE,
                    font=R.POLICE, wraplength=ui.px(330), justify="left")
    etat.pack(side="left", padx=12, pady=9)
    boites = ui.tk.Frame(cadre, bg=R.PANNEAU2)
    boites.pack(side="right", padx=8)
    resultat = {}

    def installer():
        import jarvis_maj
        version = resultat.get("version", "")
        if not ui.messagebox.askyesno("Jarvis", f"Installer la version {version} maintenant ?\n\nJarvis va se fermer "
                                             "quelques instants puis redémarrer. Vos réglages, votre mémoire, vos rappels, "
                                             "vos listes et vos profils sont gardés.", parent=ui.racine):
            return
        etat.configure(text="Téléchargement de la mise à jour…")

        def travail():
            try:
                resultat["installation"] = jarvis_maj.installer()
            except Exception as erreur:
                resultat["installation"] = f"Mise à jour impossible : {erreur}"
        R.threading.Thread(target=travail, daemon=True).start()

        def attendre():
            if "installation" in resultat:
                etat.configure(text=resultat["installation"])
            else:
                ui.racine.after(300, attendre)
        attendre()

    def verifier():
        import jarvis_maj
        etat.configure(text="Je regarde sur GitHub…")
        for w in boites.winfo_children():
            w.destroy()
        resultat.clear()

        def travail():
            try:
                trouve = jarvis_maj.verifier()
                resultat["version"] = trouve[0] if trouve else None
                resultat["titre"] = trouve[1] if trouve else ""
            except Exception:
                resultat["erreur"] = True
            resultat["fini"] = True
        R.threading.Thread(target=travail, daemon=True).start()

        def attendre():
            if not resultat.get("fini"):
                ui.racine.after(250, attendre)
                return
            if resultat.get("erreur"):
                etat.configure(text="Je n'arrive pas à joindre GitHub pour le moment. Réessayez plus tard.")
                ui.bouton(boites, "Réessayer", verifier).pack(side="right", padx=4, pady=5)
            elif resultat.get("version"):
                etat.configure(text=f"La version {resultat['version']} est disponible"
                                    + (f" : {resultat['titre']}." if resultat.get("titre") else "."))
                ui.bouton(boites, "Installer", installer, fort=True).pack(side="right", padx=4, pady=5)
            else:
                etat.configure(text=f"Jarvis est à jour : version {jarvis_maj.version_actuelle()}.")
                ui.bouton(boites, "Vérifier", verifier).pack(side="right", padx=4, pady=5)
        attendre()
    ui.bouton(boites, "Vérifier les mises à jour", verifier, fort=True).pack(side="right", padx=4, pady=5)
    ui.section("Désinstallation")
    cadre = ui.ligne()
    ui.tk.Label(cadre, text="Retirer Jarvis de ce PC, avec tout ce qui a été installé pour lui. Rien n'est supprimé "
                         "avant une dernière confirmation.", bg=R.PANNEAU2, fg=R.TEXTE, font=R.POLICE,
             wraplength=ui.px(330), justify="left").pack(side="left", padx=12, pady=9)

    def desinstaller():
        try:
            import jarvis_desinstaller
            jarvis_desinstaller.ouvrir(ui.racine)
        except Exception as erreur:
            ui.messagebox.showerror("Jarvis", f"La fenêtre de désinstallation n'a pas pu s'ouvrir : {erreur}", parent=ui.racine)
    ui.bouton(cadre, "Désinstaller Jarvis…", desinstaller).pack(side="right", padx=12, pady=5)
