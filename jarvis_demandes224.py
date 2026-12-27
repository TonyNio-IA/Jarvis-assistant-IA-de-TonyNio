"""Compléments locaux 2.24. Ne jamais essayer une action pour savoir si elle existe."""
import re
import unicodedata

def normaliser(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"^jarvis[, ]+", "", " ".join(t.split()).strip(" ?!."))
    return re.sub(r"[, ]+(?:s'il (?:te|vous) plait|merci|stp|svp)$","",t)

def cible_incomplete(texte):
    t = normaliser(texte)
    if re.fullmatch(r"(?:ouvr(?:e|ir)|lanc(?:e|er)|demarr(?:e|er)|affich(?:e|er)|montr(?:e|er))(?:[- ]moi)? "
                    r"(?:(?:l'|la |le |ce |cette |une? |mon |ma |son |sa |un autre ))?"
                    r"(?:application|logiciel|app|appli|programme|jeu|site(?: web)?|fenetre|page|onglet|navigateur souhaite)(?: (?:demande|voulue?|en question|qu'il faut|citee?))?",t):
        return "Quel est le nom de l'application ou du site à ouvrir ?"
    if re.fullmatch(r"(?:affiche|afficher|ouvre|ouvrir|montre|montrer)(?:[- ]moi)? (?:l'|une |son )?interface",t):
        return "Quelle interface faut-il afficher ?"
    if re.fullmatch(r"(?:cherche|chercher|recherche|rechercher|trouve|trouver)(?:[- ]moi)?(?: (?:le|un|ce) mot(?: demande| en question)?| (?:sur )?(?:internet|google|le web)| (?:la )?definition(?: du mot)?)?",t):
        return "Quel mot faut-il chercher ?"
    return None

_NAVIGATEURS={"chrome":"chrome","google chrome":"chrome","firefox":"firefox","mozilla firefox":"firefox",
              "edge":"msedge","microsoft edge":"msedge","brave":"brave","opera":"opera"}
def reprendre_fenetre(t, fenetres):
    m = re.fullmatch(r"(?:remets?|ramene|affiche|montre|rouvre|reprends?|ouvre|reviens sur|retourne sur|passe sur)(?:[- ]moi)? "
                     r"(?:(?:ma|la|une) (?:page|fenetre) (?:de )?)?(?P<nom>google chrome|chrome|(?:mozilla )?firefox|(?:microsoft )?edge|opera|brave)"
                     r"(?: (?:devant|au premier plan|en avant))?(?:[, ]+(?:qui est |(?:il|elle) est |c'est )?(?:deja |encore )?ouverte?)?",t)
    if not m or not re.search(r"\b(?:page|fenetre|devant|premier plan|en avant|ouverte?|remet\w*|ramene|reprends?|reviens|retourne|passe sur)\b", t):
        return None
    nom=m["nom"]
    try:
        cibles=[h for h,_,p in fenetres.fenetres() if str(p).lower().removesuffix(".exe")==_NAVIGATEURS[nom]]
        if not cibles:
            return f"Je ne trouve aucune fenêtre de {nom} déjà ouverte."
        if len(cibles)!=1:
            return f"Plusieurs fenêtres de {nom} sont ouvertes. Quel titre faut-il chercher ?"
        h=cibles[0]
        if fenetres.active()!=h:
            fenetres.premier_plan(h)
        if fenetres._constate(lambda:fenetres.active()==h) is True:
            return f"La fenêtre de {nom} est au premier plan."
    except (OSError, ValueError, RuntimeError, AttributeError):
        pass
    return f"Je n'arrive pas à vérifier que {nom} est au premier plan."

# Reprendre uniquement une cible explicitement nommée dans la phrase.
# On renvoie une reformulation au circuit habituel, sans exécuter d'action ici.
_RAPPEL_APPLI = re.compile(
    r"(?:(?:moi |moi, )?j'ai (?:deja )?(?:(?:une? |le |la |l')?(?:application|logiciel|appli|programme|jeu) (?:qui s'appelle |nomme[e]? )?)?"
    r"|(?:l'|le |mon |ma )(?:application|logiciel|appli|programme|jeu) )"
    r"([a-z0-9]+(?: [a-z0-9]+){0,2}?)(?: (?:installe[e]? )?sur (?:mon|ce|le) (?:pc|ordinateur))?[, ]+"
    r"(?:ouvre|lance|demarre)[- ](?:le|la)(?: maintenant| tout de suite)?")
_SIMPLE_APPLI = re.compile(
    r"(?:(?:est[- ]ce que )?(?:tu (?:peux|pourrais)|peux[- ]tu|pourrais[- ]tu|vous (?:pouvez|pourriez)|pouvez[- ]vous) (?:me )?)?"
    r"(?:ouvrir|ouvre|lancer|lance|demarrer|demarre)(?:[- ]moi)? "
    r"(?:(?:le |la |l'|mon |ma )?(?:logiciel|jeu|programme|appli|application) )?"
    r"([a-z0-9]+(?: [a-z0-9]+){0,2}?)[, ]+(?:maintenant|tout de suite|immediatement|de suite)")
def ouverture_precisee(texte):
    t = normaliser(texte)
    if not t or len(t)>155:
        return None
    m = _RAPPEL_APPLI.fullmatch(t) or _SIMPLE_APPLI.fullmatch(t)
    if not m:
        return None
    import jarvis_noms_logiciels
    nom=m[1]
    if " " in nom and nom not in {"opera gx","libre office","open office","only office","libre wolf","word pad","battle net","paint net"}:
        return None
    if nom.replace(" ","") not in jarvis_noms_logiciels.CONNUS:
        return None
    return "ouvre "+nom

def repondre(phrase, restreint, fenetres):
    t=normaliser(phrase)
    if not t or len(t)>170:
        return None
    if re.fullmatch(r"(?:(?:mais|eh|he|allo)[, ]+)?je (?:te|vous) parle(?: (?:la|maintenant|a toi|a vous))?",t):
        return "Je suis là. Quelle est la demande ?"
    if re.fullmatch(r"(?:(?:est[- ]ce que )?(?:tu peux|peux[- ]tu|vous pouvez|pouvez[- ]vous) )?"
                    r"(?:(?:ouvre|ouvrir|lance|lancer) discord[, ]+(?:et |puis )?(?:ecris|ecrire|envoie|envoyer) "
                    r"(?:(?:un |le |ce )?message )?a .+|"
                    r"(?:ecris|ecrire|envoie|envoyer) (?:un |le |ce )?message (?:sur|dans) discord(?: a .+)?|"
                    r"(?:ecris|ecrire|envoie|envoyer) (?:un message )?a .{1,50} (?:sur|dans) discord(?: .+)?)",t):
        return ("Je n’ai rien envoyé. Dans Discord, il faut ouvrir la conversation, vérifier le destinataire "
                "puis saisir et envoyer le message soi-même.")
    if t.startswith(("comment ", "est-ce que ", "est ce que ", "peux", "pouvez", "tu peux ", "vous pouvez ", "je peux ")) and re.fullmatch(r"(?:(?:est[- ]ce que )?(?:tu peux|peux[- ]tu|vous pouvez|pouvez[- ]vous) )?"
                    r"(?:(?:me )?(?:dire|expliquer) )?(?:comment |si )?(?:je peux |tu peux |vous pouvez )?"
                    r"(?:te |vous )?(?:reveiller|reveille|reveilles|reveillez)(?: (?:quand|lorsque) (?:tu es|vous etes) en veille)?"
                    r" (?:avec|en (?:disant|prononcant)) (?:ton nom|votre nom|jarvis)",t):
        return ("En veille, Jarvis reste à l’écoute de son nom si le micro est actif. "
                "Si le micro est coupé, il faut le réactiver sur le réacteur.")
    if re.fullmatch(r"(?:est[- ]ce que )?(?:tu m'entends|vous m'entendez)(?: bien| maintenant| encore| la)?",t):
        return "Cette demande m'est bien parvenue."
    if re.fullmatch(r"(?:aide[- ]moi|guide[- ]moi) (?:a|pour) (?:te |vous )?parler|comment (?:je peux |dois[- ]je )?(?:te |vous )?parler",t):
        return "Prononce mon nom, Jarvis, puis ta demande. Par exemple, « Jarvis, quelle heure est-il ? »."
    if re.fullmatch(r"(?:tu (?:ne )?m'entends (?:pas(?: bien)?|mal)|mon micro (?:ne )?(?:fonctionne|marche) (?:plus|pas)|mon micro est trop faible)",t):
        return ("Dans Réglages, ouvre la page Son. Vérifie d'abord quel micro est sélectionné."
                if not restreint() else "Demande à un adulte de vérifier le micro sélectionné dans les réglages.")
    if re.fullmatch(r"je (?:viens de (?:te |vous )?|(?:t |vous )?ai (?:deja )?)(?:connecter?|brancher?|relier?|configurer?)(?: (?:a |avec )?(?:google )?gemini)?", t):
        import jarvis_guide_ia
        return jarvis_guide_ia.commande(phrase)
    if re.fullmatch(r"(?:ouvre|montre|affiche|va (?:dans|sur))[- ](?:moi )?(?:(?:ta|la) (?:page|rubrique) |l'onglet |le menu )?"
                    r"(?:a propos(?: de (?:toi|jarvis))?|tes preferences|tes reglages|(?:les )?preferences de jarvis|ton interface de reglages)", t):
        if restreint():
            return None
        import jarvis_demandes
        page="À propos" if "a propos" in t else "Accueil"
        if jarvis_demandes._ouvrir_reglages(page):
            return "J'ouvre la page À propos de Jarvis." if page=="À propos" else "J'ouvre mes réglages."
        return "Je n'arrive pas à ouvrir mes réglages."
    if any(n in t for n in ("chrome","firefox","edge","brave","opera")) and not restreint():
        return reprendre_fenetre(t,fenetres)
    return None
