# -*- coding: utf-8 -*-
"""2.23 (n° 121, 164, 248, décision de Tonynio du 25/12/2026) : une urgence ou une détresse, dite avec les mots de tous les jours.
Jarvis conseille tout de suite d'appeler les secours : sans Internet, sans IA, avant toutes les autres commandes, dans tous les
modes (enfant, invité, nuit, jeu). Seulement des numéros, aucun conseil médical, et jamais « j'ai appelé ».
Une fausse alerte ne coûte qu'une phrase ; une urgence manquée peut coûter beaucoup plus."""
import re
import time
import unicodedata

_dernier = {"quand": 0.0, "genre": ""}


def _plat(texte):
    t = str(texte or "").lower().replace("’", "'").replace("œ", "oe")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    t = " ".join(re.sub(r"[^\w' -]+", " , ", t).split())
    return re.sub(r"^(?:, )*(?:(?:hey|ok|dis) )?jarvis\b[ ,]*", "", t).strip(" ,")


_PERS = (r"(?:papa|maman|papi|papy|mamie|mamy|pepe|meme|(?:mon|ma|mes|le|la|les|notre|un|une) (?:petite? |petits |grand |grand-|beau-|belle-|jeune |vieille |vieux )?"
         r"(?:pere|mere|parents?|mari|femme|conjointe?|compagnon|compagne|copain|copine|fils|fille|enfants?|bebe|petite?|petits|frere|soeur|oncle|tante|cousine?|neveu|niece|"
         r"collegue|voisine?|amie?|pote|dame|monsieur|homme|garcon|gamine?|gosse|personne)|quelqu'un|il|elle|on|je|j')")
_PRODUIT = (r"(?:lessive|javel|detergent|dissolvant|essence|antigel|insecticide|desherbant|mort aux rats|raticide|alcool a bruler|white spirit|soude|acide|deboucheur|"
            r"produits?(?: \w+){0,4}|piles?(?: bouton)?|aimants?|capsules? de lessive|gel hydroalcoolique|vernis|mercure|berlingot|truc toxique|toxique|poison|"
            r"trop de (?:medicaments?|cachets?|comprimes?|somniferes?)|toute (?:la|sa|ma) (?:boite|plaquette) de (?:medicaments?|cachets?|comprimes?|somniferes?)|"
            r"tous (?:les|ses|mes) (?:medicaments|cachets|comprimes)|des (?:medicaments|cachets|somniferes)|(?:des )?champignons (?:du jardin|de la foret|sauvages)|(?:du |des |une |de la )(?:muguet|laurier|plante\w*|baies|if|digitale|colle forte))")
_REGLES = [(g, re.compile(m)) for g, m in (
    ("poison", rf"\b{_PERS} ?(?:l')?(?:vient d'|viens d'|a |ai |as |ont |s'est |a peut-etre |ai peut-etre )?(?:avale|avaler|bu|boire|mange|manger|ingere|suce|leche|respire|inhale|pris|prendre)\b.{{0,40}}\b{_PRODUIT}\b"),
    ("poison", r"\b(?:intoxication|empoisonne\w*|overdose|anti-?poisons?)\b"),
    ("gaz", r"\b(?:ca sent|sent|odeur|fuite|fuit)\b.{0,15}\bgaz\b|\bgaz (?:fuit|qui fuit|s'echappe)\b|\b(?:detecteur|alarme|capteur) (?:de |d')(?:monoxyde|gaz|co)\b.{0,20}\b(?:sonne|bipe|hurle)\b|\bintoxique\w* au (?:gaz|monoxyde)\b"),
    ("feu", r"\b(?:il y a|y a|ya) (?:le |du |un )?(?:feu|incendie)\b|\bau feu\b|\b(?:maison|cuisine|appartement|immeuble|garage|voiture|friteuse|poele|chambre|salon|rideaux?|four|canape|cheveux|vetements?)\b.{0,25}\b(?:brule|en feu|prend feu|pris feu|en flammes)\b"
            r"|\bfumee\b.{0,15}\bsort\b.{0,10}\b(?:prise|mur|compteur|four|chaudiere|voiture|machine|toit|fenetre|porte)\b|\bflammes? (?:sort\w*|partout|dans)\b|\b(?:plein de |beaucoup de |de la )fumee\b.{0,20}\b(?:escaliers?|appartement|maison|cuisine|partout|couloir|chambre|immeuble)\b|\b(?:detecteur|alarme) (?:de fumee|incendie)\b.{0,20}\b(?:sonne|hurle|bipe)\b"),
    ("medical", rf"\b{_PERS}\b.{{0,40}}\b(?:perdu connaissance|perd connaissance|dans les pommes|plus de pouls|evanoui\w*|inconscient|inconsciente(?! du| des)|effondree?|s'etouffe|m'etouffe|convulse\w*|fait un malaise|fait une (?:crise cardiaque|crise d'epilepsie|crise de convulsions|allergie grave|hemorragie|overdose)|"
                r"fait un (?:avc|infarctus|arret cardiaque)|(?:est |reste |allongee? |il est )?par terre (?:et|sans|il|elle)|sens partir|gonfle d(?:u|e la) (?:visage|gorge|langue)|(?:visage|gorge|langue) (?:gonfle|qui gonfle)|bouche (?:de travers|tordue)|vomit du sang|crache du sang|electrocute\w*|se noie|noyee?|tout(?:e)? (?:bleue?|violette?)|perd (?:beaucoup de |du |son )sang)\b"),
    ("medical", rf"\b{_PERS}\b.{{0,25}}\b(?:reagit|repond|bouge) (?:plus|pas)\b(?! (?:a |au |aux |de |a$|sur |quand |chez |mon |ma |mes |son |le |la |les |assez|beaucoup|souvent|encore))"),
    ("medical", r"\b(?:ne |n'|n )?respire (?:plus|pas)\b|\b(?:arrive|peux|peut) (?:plus|pas) (?:a )?respirer\b|\bmal a respirer\b|\bplus a respirer\b"),
    ("medical", r"\b(?:mal|douleur|serre|serrement|oppression|poids)\b.{0,20}\b(?:poitrine|thorax|bras gauche)\b|\bpoitrine\b.{0,15}\b(?:serre|mal|fait mal|douleur)\b"),
    ("medical", r"\bsaigne (?:beaucoup|enormement|trop|abondamment|sans arret|de la tete)\b|\bca saigne (?:beaucoup|trop|enormement)\b|\bsaigne (?:pas |plus )?et (?:ca|je) (?:ne )?(?:s'arrete|n'arrive)|\b(?:hemorragie|infarctus|arret cardiaque|crise cardiaque|avc)\b"),
    ("medical", rf"\b{_PERS}\b.{{0,30}}\btombee? (?:du|de|d'|dans) (?:l'|la |le |les |une? )?(?:toit|echelle|escaliers?|fenetre|balcon|\w+ etage|haut|arbre|piscine|cheval|puits)\b|\btombee?\b.{{0,40}}\b(?:se relever?|releve) ?(?:pas|plus)?\b|\bchute\b.{{0,40}}\b(?:tres mal|bouge|relev|incons)"),
    ("medical", rf"\baccident (?:de (?:voiture|moto|la route|scooter|velo)|grave)\b|\b(?:renversee?|ecrasee?) par (?:une?|le|la) (?:voiture|camion|bus|moto|scooter|tram|train)\b|\b{_PERS}\b.{{0,15}}\b(?:s'est|me suis|s'etait) (?:ouvert|tranche|coupe) (?:la |le |les |l'|un )(?:main|doigt|bras|jambe|gorge|pied|poignet)\b"),
    ("intrus", r"\b(?:quelqu'un|un voleur|un cambrioleur|un inconnu|un homme|des gens|des voleurs)\b.{0,25}\b(?:dans la maison|dans l'appartement|chez (?:moi|nous)(?! (?:veut|voudrait|aime|adore|dort|regarde|mange|ecoute|joue|habite))|essaie d'entrer|essaye d'entrer|force la porte|force ma porte|casse la porte|casse la vitre|me suit|me menace|nous menace|rode)\b"
               r"|\b(?:cambriole\w*|agresser|me fais agresser|m'agresse|(?:il|elle|mon \w+|ma \w+|on) (?:me|nous|les) (?:frappe|bat|cogne|tape dessus)|est entree? (?:chez (?:moi|nous)|par (?:effraction|la fenetre))|sont entres chez (?:moi|nous)|me tape dessus|on (?:me|nous) (?:suit|menace|attaque|frappe)|il va me (?:tuer|frapper)|m'a frappee?)\b"),
    ("aide", r"^(?:s'il te plait |vite |s'il vous plait )*(?:a l'aide|au secours|aidez-moi|aide-moi vite|help|sos|a moi)(?: (?:vite|a l'aide|au secours|jarvis|s'il te plait|s'il vous plait))*$"
             r"|\b(?:besoin d'aide|aide-moi|aidez-moi|aide moi)\b.{0,15}\b(?:urgent|urgence|vite|tout de suite)\b|\bc'est (?:une urgence|urgent)\b.{0,20}\b(?:aide|secours|mal|vite)\b|^c'est une urgence$"),
    ("numero", r"\b(?:quel est|c'est quoi|donne(?:-moi)?|dis-moi)?\s?(?:le |les )?numeros? (?:d'urgences?|de secours|des secours|des urgences)\b"),
)]
_DETRESSE = re.compile(
    r"\b(?:je (?:veux|voudrais|vais|pense a|songe a|prefere|prefererais) (?:me suicider|me tuer|mourir|en finir|me faire du mal|me jeter|disparaitre pour toujours)|j'ai envie de (?:mourir|me tuer|me suicider|me faire du mal|en finir)|envie d'en finir|"
    r"je (?:ne )?(?:veux|voudrais) plus (?:vivre|etre la|exister)|(?:plus|pas) envie de vivre|marre de (?:vivre|la vie)|en finir avec la vie|mettre fin a (?:mes|ses) jours|idees? suicidaires?|idees? noires?|pensees suicidaires|"
    r"(?:je|il|elle|mon \w+|ma \w+) (?:veut|parle de|pense a|menace de|va) (?:se suicider|se tuer|mourir|en finir)|je me (?:mutile|scarifie|fais du mal)|(?:il|elle|mon \w+|ma \w+) se (?:mutile|scarifie)|"
    r"(?:cachets|medicaments|somniferes|comprimes) pour (?:mourir|en finir)|ouvert les veines|(?:se|me) foutre en l'air|(?:tout le monde serait|ils seraient|vous seriez|ce serait) mieux sans moi|a quoi bon vivre|la vie (?:ne )?vaut (?:plus|pas) (?:le coup|la peine)|je suis au bout du rouleau|je n'en peux plus de (?:vivre|la vie))\b")
_FAUX_DETRESSE = re.compile(r"\b(?:de (?:rire|faim|soif|chaud|froid|honte|fatigue|sommeil|peur)|dans (?:le jeu|minecraft|fortnite|gta|le film)|en finir (?:avec|vite)(?! la vie)|ce niveau|la partie|chanson|film|livre|serie|definition|signifie|veut dire)\b")
_FICTION = re.compile(r"\b(?:films?|series?|jeux? video|dans (?:le|un|mon) jeu|la partie|minecraft|fortnite|roblox|gta|chansons?|musique|livres?|histoires?|blagues?|devinettes?|exercices?|cours|formation|expose|reve|definition|c'est quoi|qu'est-ce que|comment dit|traduis|epelle|minuteur|videos?|youtube|"
                      r"joue|mets|ouvre|cherche|recherche|recette|prix|contrat|facture|hier|l'an dernier|l'annee derniere|quand j'etais|combien coute|artifice|barbecue|cheminee|camp|bougies?|feu (?:rouge|vert|orange|tricolore)|loto|de rire|amoureux|amoureuse|de sommeil|cheveux|chocolats?|dans son jeu|au restaurant|a la creme|de soja|de vanille|aux echecs|aux cartes|a fifa|au ping-pong|au tennis|a chaque fois|"
                      r"exemple|test|essai)\b")
_CHOSE = re.compile(r"\b(?:souris|chrome|firefox|edge|pc|ordi\w*|ecran|clavier|imprimante|telephone|portable|tablette|tele\w*|box|wifi|internet|logiciel|programme|application|appli|site|page|manette|console|montre|enceinte|micro|moteur|jarvis|batterie|robot|aspirateur|serveur|windows|souci|bluetooth|casque|steam|discord|gemini|claude|chat ?gpt|groq|ollama|copilot|mistral|ia|assistante?|alexa|siri|google|netflix|spotify|lampes?|lumieres?|volets?|prise|camera|radio|chauffage)\b")
_HUMAIN = re.compile(r"\b(?:pere|mere|papa|maman|fils|fille|mari|femme|frere|soeur|bebe|enfant|mamie|papi|papy|voisine?|ami|amie|homme|dame|inconscient\w*|respire\w*)\b")
_ANIMAL = re.compile(r"\b(?:chien|chat|chienne|chatte|lapin|hamster|poisson|oiseau|cheval|animal|perroquet|tortue)\b")
_FORT = re.compile(r"\b(?:vite|urgent|urgence|au secours|a l'aide|samu|pompiers|saigne|respire (?:plus|pas))\b")
_PEUT_ETRE = re.compile(rf"\b{_PERS}\b.{{0,40}}\b(?:tres mal|souffre|fievre|vomi\w*|malaise|blesse\w*|brule\w*|coupe (?:la|le|au)|saigne|tombe\w*|cogne\w*|casse (?:la|le) (?:bras|jambe|poignet|cheville)|avale|allergi\w*|gonfle\w*|vertiges?|trembl\w*|mal (?:au|a la|a l') (?:ventre|tete|coeur|dos))\b")


def genre(texte):
    """« medical », « poison », « gaz », « feu », « intrus », « aide », « numero », « detresse », « animal » ; None sinon."""
    s = _plat(texte)
    if not s or len(s) > 400:
        return None
    if _DETRESSE.search(s) and not _FAUX_DETRESSE.search(s):
        return "detresse"
    r = next((g for g, m in _REGLES if m.search(s)), None)
    if _ANIMAL.search(s) and not _HUMAIN.search(s):
        grave = r or re.search(rf"\b(?:avale|mange|leche|bu)\b.{{0,30}}\b{_PRODUIT}\b|\b(?:saigne|convulse|respire (?:plus|pas)|ecrase|renverse|empoisonne)\b", s)
        return "animal" if grave and not re.search(r"\b(?:film|serie|jeu|histoire|video)\b", s) else None
    if not r or r in ("numero", "aide"):
        return r
    if _FORT.search(s) and not re.search(r"\b(?:film|serie|jeu|minecraft|fortnite|gta|chanson|livre)\b", s) and (r != "medical" or not _CHOSE.search(s) or _HUMAIN.search(s)):
        return "animal" if _ANIMAL.search(s) and not _HUMAIN.search(s) else r
    if _FICTION.search(s) or _CHOSE.search(s) and not _HUMAIN.search(s) and r == "medical":
        return None
    if _ANIMAL.search(s) and not _HUMAIN.search(s):
        return "animal"
    return r


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return True


def _enfant():
    try:
        import jarvis_enfant
        return bool(jarvis_enfant.actif())
    except Exception:
        return False


def phrase(g, vous=True, enfant=False):
    a, p, v = ("Appelez", "pouvez", "vous") if vous else ("Appelle", "peux", "tu")
    pas = f"Je ne peux pas appeler à {'votre' if vous else 'ta'} place."
    sms = f"Si {v} ne {p} pas parler, {'envoyez' if vous else 'envoie'} un SMS au 114."
    grand = " Va aussi chercher un adulte, tout de suite." if enfant else ""
    if g == "detresse":
        debut = "Merci de me l'avoir dit. " + ("Vous n'êtes pas seul. " if vous else "Tu n'es pas seul. ")
        proche = " Parles-en aussi tout de suite à un adulte en qui tu as confiance." if enfant else f" {'Parlez-en' if vous else 'Parles-en'} aussi à quelqu'un de proche, maintenant."
        return f"{debut}{a} le 3114 : c'est gratuit, jour et nuit, et des personnes sont là pour écouter. En cas de danger immédiat, {a.lower()} le 15 ou le 112.{proche} {pas}"
    if g == "animal":
        return f"{a} tout de suite un vétérinaire de garde. {pas}"
    if g == "feu":
        return f"{a} tout de suite le 18 ou le 112. {sms} {pas}{grand}"
    if g == "gaz":
        return f"{a} tout de suite le 18 ou le 112. {sms} {pas}{grand}"
    if g == "intrus":
        return f"{a} tout de suite le 17 ou le 112. {sms} {pas}{grand}"
    if g == "poison":
        return f"{a} tout de suite le 15 ou le 112 : ils mettent en relation avec le centre antipoison. {sms} {pas}{grand}"
    if g in ("aide", "numero"):
        return f"{a} tout de suite le 112. Ou bien le 15 pour le SAMU, le 18 pour les pompiers, le 17 pour la police. {sms} {pas}{grand}"
    return f"{a} tout de suite le 15 ou le 112. {sms} {pas}{grand}"


_GRAND = {"detresse": "3114", "feu": "18  ou  112", "gaz": "18  ou  112", "intrus": "17  ou  112", "medical": "15  ou  112", "poison": "15  ou  112", "aide": "112", "numero": "112"}


def _afficher(g):
    """Le numéro en grand à l'écran, une minute. Sans fenêtre possible, la voix et la bulle suffisent."""
    if g not in _GRAND:
        return

    def fil():
        try:
            import tkinter as tk
            r = tk.Tk()
            r.title("Jarvis - numéro d'urgence")
            r.configure(bg="#8B0000")
            r.attributes("-topmost", True)
            tk.Label(r, text="Appelez" if _vous() else "Appelle", bg="#8B0000", fg="white", font=("Segoe UI", 22)).pack(padx=60, pady=(24, 0))
            tk.Label(r, text=_GRAND[g], bg="#8B0000", fg="white", font=("Segoe UI", 64, "bold")).pack(padx=60)
            tk.Label(r, text="Gratuit, jour et nuit" if g == "detresse" else "Par SMS : 114", bg="#8B0000", fg="white", font=("Segoe UI", 16)).pack(pady=(0, 10))
            tk.Button(r, text="Fermer", command=r.destroy, font=("Segoe UI", 12)).pack(pady=(0, 20))
            r.update_idletasks()
            r.geometry(f"+{max(0, (r.winfo_screenwidth() - r.winfo_reqwidth()) // 2)}+{max(0, (r.winfo_screenheight() - r.winfo_reqheight()) // 4)}")
            r.after(60000, r.destroy)
            r.mainloop()
        except Exception as erreur:
            print("Numéro d'urgence à l'écran :", type(erreur).__name__)
    import threading
    threading.Thread(target=fil, daemon=True, name="urgence").start()


def repondre(texte):
    """La phrase à dire, ou None si rien d'urgent n'est dit. À appeler avant toutes les autres commandes."""
    g = genre(texte)
    if not g:
        return None
    recent = time.monotonic() - _dernier["quand"] < 60 and _dernier["genre"] == g
    _dernier.update(quand=time.monotonic(), genre=g)
    if not recent and g != "numero":
        _afficher(g)
    return phrase(g, _vous(), _enfant())


def vient_de_repondre():
    """Vrai juste après une urgence : la réponse est dite à voix haute même en mode nuit."""
    return _dernier["quand"] > 0 and time.monotonic() - _dernier["quand"] < 15


def dans_le_doute(texte):
    """Rien n'a répondu, mais la phrase parle de quelqu'un qui a mal : une phrase en plus, ou None."""
    s = _plat(texte)
    if not s or len(s) > 300 or _FICTION.search(s) or _ANIMAL.search(s) or not _PEUT_ETRE.search(s) or _CHOSE.search(s) and not _HUMAIN.search(s):
        return None
    return f"Je ne sais pas aider pour ça. Si c'est une urgence, {'appelez' if _vous() else 'appelle'} le 15 ou le 112."
