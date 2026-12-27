# -*- coding: utf-8 -*-
"""2.23 : la vie privée dans les rapports, au même endroit pour le texte, les extraits audio et le journal joint.

  privee(phrase)        la raison pour laquelle une phrase ne part jamais, même en rapport complet, ou None (n° 215)
  sans_phrases(texte)   une réponse sans ses phrases qui contiennent un code, un numéro ou une adresse
  ligne_du_journal(...) ce qui reste d'une ligne du journal joint à « Signaler un problème » (n° 221)
  commande(phrase)      « arrête d'envoyer mes données à ton créateur », « qu'est-ce que tu lui envoies ? » (n° 193)
  resume(rapport)       « Voir ce qui partirait », en français simple (n° 205)
Dans le doute, rien ne part. Aucun envoi n'est fait ici.
"""
import re

NON_JOINT = "[information personnelle : contenu non joint]"
_NL = r"(?:zéro|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingts?|trente|quarante|cinquante|soixante|cents?|mille)"
_REGLES = (
    ("identifiant", r"\b(?:mots? de passe|mdp|password|digicode|iban|rib|identifiants?|token|jeton|login|immatricul\w*|clés? (?:api|wi-?fi|secrète)"
                    r"|(?<!qr )codes? (?!d'erreur|couleurs?\b|postal de |de la route|barre|source|python|html|studio|promo|qr\b)(?:de |du |d'|secret|pin|bancaire|bleu|est|c'est|:|\d|confidentiel|perso\w*|d'accès|d'entrée)"
                    r"|(?:le|mon|ton|son|notre|votre) code\b(?! (?:d'erreur|couleur|postal de|de la route|source|python|html))|(?:code )?pin\b"
                    r"|cartes? (?:bancaires?|bleues?|vitale|de crédit|d'identité|de séjour)|ma carte (?:est|c'est|finit|expire)|passeport|sécu(?:rité sociale)?"
                    r"|numéros? (?:de |d')?(?:comptes?|clients?|dossiers?|série|sécu\w*|allocataire|fiscal|cartes?|contrat|téléphone|portable))\b"),
    ("numero", r"(?<![\d,.:/])(?:\d[ .\-]?){4,}\d?(?![\d:/])(?!\s*(?:%|pas\b|euros?\b|€|km|kilom|mètres|en (?:chiffres|lettres)|fois|plus|moins|divis|multipli|tours|mo\b|go\b|to\b|mb\b|gb\b|ms\b|secondes?|minutes?|heures?|hz|pixels?|points?|mots|[x×*+/=]))"),
    ("numero dit", rf"\b{_NL}(?:[ -]+{_NL}){{4,}}\b|\b(?:tape|compose|entre) (?:le )?{_NL}(?:[ -]+{_NL}){{3,}}\b"),
    ("adresse", r"\S+@\S+|\barobase\b|\b\d{1,3}(?:\.\d{1,3}){3}\b|\b[A-Z]{2}-?\d{3}-?[A-Z]{2}\b"
                r"|\b\d{1,4}(?: ?(?:bis|ter))?,? (?:rue|avenue|boulevard|bd|chemin|impasse|allée|résidence|lotissement)\b"
                r"|\b(?:j'|on |nous )habit\w+|\b(?:mon|notre) adresse\b"),
    ("identite", r"\b(?:je m'appelle|mon nom (?:est|c'est)|mon prénom (?:est|c'est)|date de naissance|je suis née? le|(?:j'ai|il a|elle a|\w+ a) \d{1,3} ans)\b"),
    ("sante", r"\b(?:(?:je suis|il est|elle est|on est|est|suis|tombée?) (?:très |gravement )?malades?|maladies? (?!d'un ordinateur)\w+|médicaments?|mon médecin|ma (?:docteure|gynéco\w*)|(?:mon|le) docteur (?!who|house)"
              r"|hôpital|hospitalis\w+|clinique|mon traitement|ordonnance|(?:la|ma) pilule|cachets?|comprimés?|gélules?|antibio\w+|enceinte de|(?:je suis|elle est|suis|si je suis) enceinte|grossesse|fausse couche|perdu (?:le|son|mon) bébé"
              r"|cancers?|chimio\w*|tumeur|sclérose|diab(?:ète|étique)\w*|asthm\w+|allergi\w+|dépressi\w+|déprim\w+|anxi(?:été|eux|euse)|angoiss\w+|autis\w+|épilep\w+|(?:mon|ma|un) psy\w*"
              r"|dentiste|kiné|(?:mon|une|l')opération (?:du|de la|des|chirurg)|opérée? (?:du|de la|des)|mal (?:au|à la|aux) (?:ventre|tête|dos|gorge|dents?|cœur|coeur|poitrine|genou|oreilles?|reins?)|fièvre"
              r"|vaccin\w*|handicap\w*|infirmi\w+|prise de sang|dépistage|séropositi\w+|\bvih\b|maigrir de \d+|dose de \w+ine|règles douloureuses|j'ai mes règles|mes règles|désintox\w+|(?:cure|sevrage) (?:de|d')|alcoolique|bois trop|drogue\w*)\b"),
    ("argent", r"\b(?:mon salaire|ma paie|je gagne \d|on gagne \d|dettes?|(?:mon|notre|un) crédit (?:immo\w*|conso\w*|auto|de)|découvert|(?:mon|notre|ma) (?:banque|livret|compte (?:bancaire|courant|épargne|est))|sur (?:le|mon) livret|cacher de l'argent"
               r"|(?:mon|notre|le) loyer|mes impôts|héritage|chômage|\brsa\b|\bcaf\b|(?:ma|la|une) pension|euros par mois|licenci\w+|surendett\w+|je dois (?:\d+|de l'argent)|huissier\w*|faillite)\b"),
    ("vie intime", r"\b(?:divorc\w+|(?:se|nous|me|on se) sépar\w+|séparation|trompe[sr]? (?:ma|mon|avec)|m'a trompée?|amants?|maîtresse (?!d'école)|rupture|garde (?:des enfants|alternée|à vue)|gay|homosexuel\w*|lesbienne|bisexuel\w*|trans(?:genre|sexuel\w*)"
                   r"|sexe|sexuel\w*|porn\w*|préservatif\w*|me harcèle|harcèlement|me frappe\w*|m'a frappée?|viol(?:é|ée|er|s)?\b|me bat\b|quitter (?:mon|ma|son|sa) (?:mari|femme|copain|copine|conjointe?)|enterrement|testament|(?:mère|père|mari|femme|fils|fille|frère|sœur|soeur|ami|amie|mamie|papi|grand-\w+) (?:est|vient de|était) (?:morte?|décédée?|mourir))\b"),
    ("opinions", r"\b(?:je vote|j'ai voté|voter pour|vais voter|syndicat|syndiquée?s?|ma religion|(?:ma|la) prière|faire (?:ma|la) prière|à la messe|à la mosquée|à l'église|à la synagogue|musulmane?s?|chrétien\w*|catholiques?|juifs?|juives?|athées?|ramadan)\b"),
    ("justice", r"\b(?:avocat pour|mon avocat\w*|au tribunal|procès (?:contre|avec)|mon procès|en prison|porter plainte|j'ai volé|j'ai été (?:volée?|cambriolée?|arrêtée?)|cambriol\w+|titre de séjour|sans[- ]papiers|expuls\w+|casier judiciaire|police est (?:passée|venue))\b"),
    ("maison", r"\b(?:maison (?:sera|est|reste) vide|personne (?:n'est|ne sera|n'y a|à) (?:à )?la maison|(?:clés?|clefs?) (?:est|sont|reste\w*|cachées?) (?:sous|dans|derrière)|coffre(?:-fort)? (?:est (?:dans|derrière|sous)|du (?!pc)|de (?!windows|jarvis))|(?:code|désactive) (?:de )?l'alarme|part(?:ons|s|ir)? en vacances du)\b"),
)
_REGLES = tuple((nom, re.compile(motif, re.I)) for nom, motif in _REGLES)
_DUR = ("identifiant", "numero", "numero dit", "adresse")          # même au milieu d'une réponse de Jarvis
_HEURE_OU_CALCUL = re.compile(r"\b\d{1,2} ?(?:h|heures?) ?\d{0,2}\b|\b\d[\d ]* ?(?:[x×*+/=]|par|sur|fois|plus|moins|divisé par|multiplié par) ?\d[\d ]*|\b(?:19|20)\d\d\b", re.I)


def privee(phrase):
    """La raison (« sante », « argent »…) pour laquelle cette phrase ne quitte jamais le PC, ou None."""
    t = " ".join(re.sub(r"\[[^\]]{2,60}\]", " ", str(phrase or "")).replace("’", "'").split())      # (« [identifiant] » : déjà retiré)
    if not t:
        return None
    sans = _HEURE_OU_CALCUL.sub(" ", t)
    for nom, motif in _REGLES:
        if motif.search(sans if nom.startswith("numero") else t):
            return nom
    return None


def sans_phrases(texte):
    """Une réponse de Jarvis, sans les phrases où l'on lit un code, un numéro ou une adresse."""
    morceaux = re.split(r"(?<=[.!?])\s+", str(texte or ""))
    return " ".join("[phrase non jointe]" if privee(m) in _DUR else m for m in morceaux)


# ---------- Le journal joint à « Signaler un problème » (n° 221) ----------
MARQUE = "\u2063"                    # début d'une ligne écrite pendant un profil enfant ou le mode invité : jamais jointe
DEBUT_223 = "(Journal 2.23 : les lignes d'un profil enfant ou du mode invité sont repérées.)"
_CITATION = re.compile(r"«[^»]*»|“[^”]*”|\"[^\"]{2,}\"")
# En « Technique », seules ces familles de lignes sont jointes ; une ligne inconnue est laissée de côté.
_TECHNIQUE = re.compile(
    r"^\W*(?:=+ |\[gardien|Traceback|File \"|  File |\w*(?:Error|Exception|Warning)\b|erreur|mise [àa] jour|une mise [àa] jour|version|micro\b|son\b|sortie son|voix (?:en ligne|windows|neuronale)|parakeet|whisper (?:charg|prêt|gpu|cpu)"
    r"|vosk (?:charg|prêt)|mot d'appel|mode (?:l[ée]ger|holo|nuit|jeu)|r[ée]acteur|fen[êe]tre|transparence|t[ée]l[ée]chargement|lancement|d[ée]marrage|arr[êe]t|m[ée]moire :? ?\d|processeur|cpu|gpu|disque|rapports?\b|internet|r[ée]seau"
    r"|assistants? (?:indisponible|en panne|:? ?\d)|gemini indisponible|module|chargement|pr[ée]chauffage|surveillance|veille|\d+(?:[.,]\d+)? (?:ms|s|mo|go|%)\b)", re.I)


def ligne_du_journal(ligne, complet):
    """Ce qui peut être joint d'une ligne, ou None. Les conversations ne sont jointes qu'en rapport complet."""
    l = str(ligne or "")
    if MARQUE in l:
        return None
    corps = re.sub(r"^\d\d:\d\d:\d\d ", "", l.strip())
    if not corps:
        return None
    technique = _TECHNIQUE.match(corps) or re.match(r"[\w :'éè()]{2,40}\((?:mission, )?erreurs?\)", corps)
    raison = privee(corps)
    if raison and not (technique and raison in ("numero", "numero dit")):        # (les nombres d'une ligne technique sont masqués après)
        return "[ligne non jointe : information personnelle]"
    if complet:
        return l
    if not technique:
        return None
    return _CITATION.sub("« … »", l)


def sans_lignes_reperees(texte):
    """Le journal relu pour compter les plantages : d'un profil enfant ou invité, seulement les lignes d'erreur, jamais une phrase."""
    garder = []
    for l in str(texte or "").splitlines():
        if MARQUE in l:
            l = l.replace(MARQUE, "")
            if not re.match(r"Traceback|\s+File \"|\w+(?:Error|Exception)\b|=====|\[gardien", l):
                continue
            if re.match(r"\w+(?:Error|Exception)\b", l):
                l = l.split(":")[0]
        garder.append(l)
    return "\n".join(garder)


class JournalRepere:
    """Le journal, avec une marque devant ce qui s'écrit pendant un profil enfant ou le mode invité. Ne gêne jamais l'écriture."""

    def __init__(self, fichier):
        self._f = fichier
        self._debut = True

    def _restreint(self):
        import sys
        enfant, extras = sys.modules.get("jarvis_enfant"), sys.modules.get("jarvis_extras")
        try:
            return bool((enfant and enfant.actif()) or (extras and extras.invite()))
        except Exception:
            return True                      # profil illisible : dans le doute, la ligne ne sera jamais jointe

    def write(self, texte):
        try:
            if texte and self._restreint():
                neuf, debut = [], self._debut
                for bout in str(texte).splitlines(True):
                    neuf.append((MARQUE if debut and bout.strip() else "") + bout)
                    debut = bout.endswith("\n")
                self._debut = debut
                return self._f.write("".join(neuf))
            if texte:
                self._debut = str(texte).endswith("\n")
        except Exception:
            pass
        return self._f.write(texte)

    def __getattr__(self, nom):
        return getattr(self._f, nom)


# ---------- « N'envoie rien à ton créateur », « qu'est-ce que tu lui envoies ? » (n° 193) ----------
_ENVOI = r"(?:envo(?:i|y)\w*|transm\w+|communiqu\w+|partag\w+|donn(?:e|es|er|ez)|remont\w+|rapport(?:e|es|er)|racont\w+|di(?:s|t|re|tes)|parl\w+|balanc\w+)"
_A_QUI = (r"(?:(?:[àa]|au|avec) (?:ton|votre|son|le|un) (?:cr[ée]ateur|concepteur|d[ée]veloppeur|inventeur)|(?:[àa]|au|avec) tony ?nio|au (?:cr[ée]ateur|d[ée]veloppeur)(?: de jarvis)?|sur internet|sur ton serveur|[àa] ton patron)")
_QUOI = r"(?:(?:mes|les|des|ces|tes) (?:donn[ée]es|informations?|infos|conversations?|demandes|phrases|rapports?|bilans?|messages?)|ma voix|ce que je dis|(?:un|le|ton|de|aucun) rapport\w*|quoi que ce soit)"
_REFUS = re.compile(r"\b(?:n'|ne )(?!oublie|h[ée]site|importe)[^.?!]{0,30}?\b" + _ENVOI + r"\b|\b(?:arr[êe]te[sz]?|arr[êe]ter|cesse[sz]?|stoppe|[ée]vite) (?:d'|de )(?:lui |leur |tout )?" + _ENVOI + r"\b"
                    r"|\b(?:je refuse|interdi\w+|pas envie|je veux pas|je ne veux plus|je veux plus)\b[^.?!]{0,30}" + _ENVOI + r"|\b(?:d[ée]sactive|coupe|[ée]teins|supprime|enl[èe]ve|arr[êe]te|stoppe)[rsz]? (?:tous? )?(?:les |tes |mes |l'envoi des |l'envoi de |les envois de )rapports?\b"
                    r"|\b(?:plus|pas|aucun) (?:de |un |aucun )?rapports?\b[^.?!]{0,20}$|\bplus rien " + _ENVOI, re.I)
_QUESTION = re.compile(r"^(?:et |mais |dis[- ]moi |jarvis )*(?:est[- ]ce que (?:tu|vous|[çc]a)|qu'est[- ]ce qu|que |quoi |quelles? |quels? |pourquoi|quand |combien|c'est quoi|[àa] qui|tu |vous |envoies[- ]tu|je veux savoir|je voudrais savoir|dis[- ]moi ce que)", re.I)
_COMMENT = re.compile(r"^(?:et |mais |jarvis )*(?:comment|o[ùu])\b[^.?!]{0,30}\b(?:envoyer|[ée]crire|contacter|joindre|parler|dire|laisser)\b", re.I)
_PEUX = re.compile(r"\b(?:peux|pourrais|pouvez|pourriez|veux bien|voudrais|dois|faut)\b", re.I)


def _tv(tu, vous):
    try:
        import jarvis_personnalite
        return vous if jarvis_personnalite.vouvoiement() else tu
    except Exception:
        return tu


def ce_qui_part():
    """Une phrase exacte sur ce qui part, selon le choix fait."""
    import jarvis_rapports as r
    fin = _tv(" Tu peux tout voir et tout changer dans les réglages, rubrique Vie privée.", " Vous pouvez tout voir et tout changer dans les réglages, rubrique Vie privée.")
    compteur = " Seul un compteur anonyme part, il se coupe au même endroit." if r.valeur("compteur", True) else ""
    n = r.niveau()
    if n == "aucun":
        return "Aucun rapport ne part vers mon créateur." + compteur + fin
    if r.sans_reponse():
        return _tv("Aucun rapport ne part tant que tu n'as pas choisi.", "Aucun rapport ne part tant que vous n'avez pas choisi.") + compteur + fin
    if n == "technique":
        return ("Un rapport technique : les erreurs, les temps de réponse, le type de PC, et seulement la phrase et la réponse des demandes confiées à une IA "
                "ou qui ont fini en erreur. Aucune voix ne part." + fin)
    import jarvis_extraits
    if not jarvis_extraits.actif():
        return "Un rapport complet avec les demandes et les réponses nettoyées. Aucun extrait vocal ne part actuellement." + fin
    duree = "vingt" if r.accord_long() else "dix"
    return _tv(f"Un rapport complet : tes demandes et mes réponses, nettoyées, et parfois un extrait audio de {duree} secondes au plus d'une demande ratée. Les codes, l'argent et la santé sont écartés.",
               f"Un rapport complet : vos demandes et mes réponses, nettoyées, et parfois un extrait audio de {duree} secondes au plus d'une demande ratée. Les codes, l'argent et la santé sont écartés.") + fin


def genre(phrase):
    """« refus », « question », « comment » ou None. Un vrai message au créateur (« dis-lui que… ») renvoie None."""
    t = " ".join(str(phrase or "").lower().replace("’", "'").split()).strip(" .!?,")
    t = re.sub(r"^(?:(?:jarvis|dis|euh|non|alors|bon|et|s'il te plaît)[ ,]+)+(?=\S)", "", t)
    if len(t) > 200:
        return None
    qui = re.search(_A_QUI, t)
    tete = t[:qui.end()] if qui else t
    if not qui and not re.search(_QUOI, t):
        return None
    if not qui and re.search(r"\bne (?:me|nous) (?:donne|dis|lis|montre|raconte)", t) or re.search(r"\bavant (?:l'heure|midi|demain|lundi|vendredi)\b", t):
        return None                                            # « ne me donne pas le rapport » : rien à voir avec ce que Jarvis envoie
    if not qui and not re.search(r"\brapports?\b|\bmes donn[ée]es\b|\bma voix\b", t):
        return None
    if qui and _COMMENT.match(tete):
        return "comment"
    if re.search(r"\b(?:mail|sms|whatsapp|discord|fichier|photo|pi[èe]ce jointe)\b", tete):
        return None
    if _QUESTION.match(tete) and re.search(_ENVOI, tete) and not (_PEUX.search(tete) and not re.search(r"\bn[e']", tete)):
        if re.match(r"(?:tu|vous) (?:ne |n')", tete) or re.search(r"\b(?:je ne veux|je veux pas|je refuse)", tete):
            return "refus"
        if not re.match(r"(?:tu|vous) (?!envo|transm|partag|communiq|racont|donn|parl|di)", tete):
            return "question"
    if _REFUS.search(tete):
        return "refus"
    return None


def commande(phrase, enfant=False, invite=False, demander=None):
    g = genre(phrase)
    if not g:
        return None
    if g == "comment":
        return ("Ce n'est pas possible dans ce mode." if enfant or invite else
                _tv("Dis « envoie un message à ton créateur », puis dicte ton message quand je te le demande. Tu peux aussi l'écrire dans les réglages, rubrique Aide.",
                    "Dites « envoie un message à ton créateur », puis dictez votre message quand je vous le demande. Vous pouvez aussi l'écrire dans les réglages, rubrique Aide."))
    if enfant or invite:
        return "Dans ce mode, ce que tu dis ne part jamais dans un rapport."
    if g == "question":
        return ce_qui_part()
    import jarvis_rapports as r
    if r.niveau() == "aucun":
        return "C'est déjà le cas : " + ce_qui_part()[0].lower() + ce_qui_part()[1:]
    if demander is None:
        return "Je n'ai rien envoyé. " + ce_qui_part()

    def couper():
        r.choisir_niveau("aucun")
        return "C'est fait : plus aucun rapport ne part." + (" Il reste un compteur anonyme, que tu peux couper dans les réglages, rubrique Vie privée." if r.valeur("compteur", True) else "")
    demander(couper)
    return "Je n'envoie rien maintenant. Je coupe tous les rapports vers mon créateur ? Dis oui ou non."


# ---------- « Voir ce qui partirait » (n° 205) ----------

def resume(rapport, nombre):
    """[(titre, [phrases])] : le prochain rapport, en français simple."""
    import jarvis_rapports as r
    n = r.niveau()
    if n == "aucun":
        return [("Rien ne partirait", ["Vous avez choisi « Rien » : aucun rapport n'est envoyé."])]
    if r.sans_reponse():
        return [("Rien ne partirait", ["Vous n'avez pas encore choisi : aucun rapport n'est envoyé avant votre réponse."])]
    rap = rapport if isinstance(rapport, dict) else {}
    parties = [("Votre choix", ["Rapport « " + r.NIVEAUX[n] + " ». " + (f"{nombre} information{'s' if nombre > 1 else ''} en attente." if nombre else "Rien de nouveau à envoyer pour l'instant.")])]
    conv = [x for x in rap.get("conversations") or [] if isinstance(x, dict)]
    if conv:
        lignes = [f"Vous : {str(x.get('demande') or '')[:140]}\n     Jarvis : {str(x.get('reponse') or '')[:140]}" for x in conv[-12:]]
        if len(conv) > 12:
            lignes.insert(0, f"Les 12 dernières sur {len(conv)} :")
        parties.append(("Vos échanges, déjà nettoyés", lignes))
    else:
        parties.append(("Vos échanges", ["Aucun."]))
    if n == "complet":
        try:
            import jarvis_extraits
            k = len(jarvis_extraits._fichiers())
        except Exception:
            k = 0
        parties.append(("Votre voix", [f"{k} court{'s' if k > 1 else ''} extrait{'s' if k > 1 else ''} de demandes ratées ({jarvis_extraits.plafond_s()} secondes au plus)." if k else "Aucun extrait."]))
    else:
        parties.append(("Votre voix", ["Rien : le rapport technique ne contient jamais de son."]))
    k = len(rap.get("erreurs") or [])
    parties.append(("La technique", [f"{k} erreur{'s' if k > 1 else ''} de Jarvis.", "La version de Jarvis et de Windows, le type de PC, les fonctions utilisées et les temps de réponse."]))
    parties.append(("Jamais envoyé", ["Vos mots de passe, codes et numéros, vos mails, votre agenda, vos notes, vos documents, et tout ce qui se dit dans un profil enfant ou en mode invité."]))
    return parties
