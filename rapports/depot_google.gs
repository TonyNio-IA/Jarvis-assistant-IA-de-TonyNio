/**
 * Jarvis — dépôt des rapports des utilisateurs (Google Apps Script, déployé en « application Web »).
 * Les PC de Jarvis peuvent seulement DÉPOSER ici : rien n'est lisible ni effaçable de l'extérieur,
 * sauf « effacer » qui supprime uniquement les rapports portant le numéro anonyme de ce PC.
 *
 * Genres reçus (champ "genre") :
 *   audio220      : extrait vocal séparé avec accord explicite, sans copie dans les rapports
 *   signal        : compteur anonyme (id, version, windows) -> tableau des utilisateurs
 *   rapport       : rapport technique ou complet            -> dossier Rapports
 *   probleme      : « Signaler un problème »                -> dossier Problèmes
 *   idee          : « Proposer une amélioration »           -> dossier Idées
 *   questionnaire : réponses au questionnaire               -> dossier Questionnaires
 *   effacer       : « Effacer mes données »                 -> supprime les fichiers de cet id
 */
var DOSSIER_RACINE = 'Jarvis - rapports des utilisateurs';
var TAILLE_MAX = 400 * 1024;          // 400 Ko, sauf rapports complets (2 Mio)
var CONSERVATION_JOURS = 365;         // les rapports sont effacés au bout de 12 mois
var SOUS_DOSSIERS = {rapport: 'Rapports', probleme: 'Problèmes', idee: 'Idées', questionnaire: 'Questionnaires'};

/** v21 (18/12/2026, chantier 2.16) : version minimale du SUIVI (statistiques et rapports techniques).
 *  Un PC plus ancien n'ajoute plus de ligne au tableau « PC » et ses rapports techniques ne sont plus enregistrés :
 *  la réponse reste { ok: true } (le PC ne réessaie pas), et le drapeau « chat » est toujours renvoyé.
 *  NE CHANGE PAS : les mises à jour (elles viennent de GitHub, pas d'ici), la discussion avec le créateur,
 *  les problèmes, idées et questionnaires (assistance), « effacer mes données ».
 *  Dès que le PC passe à la version minimale ou au-delà, il réapparaît normalement (nouvelle ligne, rapports).
 *  Version absente ou illisible : traitée comme avant (jamais écartée au hasard).
 *  Réglable sans redéployer : propriété du script VERSION_MIN_SUIVI (« 0 » = désactivé). */
var VERSION_MIN_SUIVI_DEFAUT = '2.15';
function versionMinSuivi() {
  var p = null;
  try { p = PropertiesService.getScriptProperties().getProperty('VERSION_MIN_SUIVI'); } catch (e) { p = null; }
  return String(p === null ? VERSION_MIN_SUIVI_DEFAUT : p).trim();
}
function sousVersionMin(v) {
  var m = versionMinSuivi();
  if (!m || m === '0' || !/^\d+(\.\d+)*$/.test(m)) return false;
  var s = String(v || '').trim();
  if (!/^\d+(\.\d+)*$/.test(s)) return false;
  return comparerVersions(s, m) < 0;
}

/** 03/12/2026 : une version (« 2.01 ») est TOUJOURS écrite en texte. Sinon Google Sheets la prend pour une date
 *  (le 2 janvier, affiché « 02.01 ») : c'est arrivé aux nouvelles lignes ajoutées après la correction de la colonne. */
function ecrireVersion(f, ligne, colonne, version) {
  f.getRange(ligne, colonne).setNumberFormat('@').setValue(String(version || ''));
}

/** Une version relue dans le tableau : une date laissée par Sheets (« 2.01 » devenu le 2 janvier) redevient « 2.01 ». */
function lireVersion(v) {
  if (v instanceof Date) return v.getDate() + '.' + ('0' + (v.getMonth() + 1)).slice(-2);
  var s = String(v || '');
  var m = s.match(/^0(\d)\.(\d\d)$/);           // « 02.01 » (affichage de la date) -> « 2.01 »
  return m ? m[1] + '.' + m[2] : s;
}

function doPost(e) {
  try {
    var brut = (e && e.postData && e.postData.contents) || '';
    var taille = Math.max(brut.length, Number(e && e.postData && e.postData.length) || 0);
    var plafondRapport = 2 * 1024 * 1024;
    if (taille > plafondRapport) return reponse({ok: false, raison: 'trop gros'});
    var d;
    try { d = JSON.parse(brut); } catch (ignore) { return reponse({ok:false,raison:'json'}); }
    if (!d || typeof d !== 'object' || Array.isArray(d)) return reponse({ok:false,raison:'json'});
    if (d.genre === 'audio220') {
      // Un ancien émetteur conserve ses plafonds, même si sa version est récente.
      var plafondSon = longAudio224(d) ? 900000 : 450000;
      if (taille > plafondSon || (/[^\x00-\x7f]/.test(brut) && Utilities.newBlob(brut).getBytes().length > plafondSon)) return reponse({ok:false,raison:'trop gros'});
      try { return reponse(recevoirAudio220(d)); }
      catch (ignore) { return reponse({ok:false,raison:'indisponible'}); }
    }
    if (Object.prototype.hasOwnProperty.call(d,'son') || Object.prototype.hasOwnProperty.call(d,'accord_audio') || Object.prototype.hasOwnProperty.call(d,'accord_audio224'))
      return reponse({ok:false,raison:'genre'});
    if (taille > TAILLE_MAX && !(d && d.genre === 'rapport' && d.niveau === 'complet'))
      return reponse({ok: false, raison: 'trop gros'});
    if (String(d.genre || '').indexOf('admin_') === 0) return reponse(chatAdmin(d));
    var id = String(d.id || '').replace(/[^a-f0-9]/gi, '').slice(0, 32);
    if (id.length < 16) return reponse({ok: false, raison: 'id'});
    var genre = String(d.genre || '');
    if (genre === 'signal') return reponse(signal(id, d));
    if (genre === 'effacer') return reponse(effacer(id, d.id === id));
    if (genre === 'chat_envoyer') return reponse(chatEnvoyer(id, d));
    if (genre === 'chat_lire') return reponse(chatLire(id));
    if (genre === 'chat_vu') return reponse(chatVu(id));            // 05/12/2026 : l'utilisateur a vu le message
    if (genre === 'chat_effacer') return reponse(chatEffacer(id));
    if (!SOUS_DOSSIERS[genre]) return reponse({ok: false, raison: 'genre'});
    // v21 : rapport technique d'une version plus ancienne que le suivi : accepté (ok) mais pas enregistré
    if (genre === 'rapport' && sousVersionMin(d.version)) return reponse(signal(id, d));
    // 15/12/2026 (v20) : l'envoi n'est marqué « reçu » (empreinte anti-doublon) qu'APRÈS son enregistrement réussi.
    // Avant, l'empreinte était posée d'abord : si l'enregistrement échouait, le nouvel essai du PC dans la minute était
    // pris pour un doublon et le rapport était perdu. Le tout se fait sous un seul verrou (deux envois identiques
    // simultanés ne donnent qu'un fichier).
    var estDoublon = false;
    var verrou = LockService.getScriptLock();
    verrou.waitLock(20000);
    try {
      var cle = cleDoublon(id, genre, d, brut);
      if (dejaRecu(cle)) {
        estDoublon = true;
      } else {
        var dossier = sousDossier(SOUS_DOSSIERS[genre]);
        var date = Utilities.formatDate(new Date(), 'Europe/Paris', 'yyyy-MM-dd_HH-mm-ss');
        if (genre === 'rapport') ajouterRapport(dossier, id, d);   // 1.75 : un seul fichier par PC, complété à chaque rapport
        else dossier.createFile(date + '_' + id + '.json', JSON.stringify(d, null, 1), 'application/json');
        noterRecu(cle);                                           // seulement ici : l'enregistrement a réussi
      }
    } finally {
      verrou.releaseLock();
    }
    var suivi224 = signal(id, d);
    var rep = estDoublon ? {ok: true, doublon: true} : {ok: true};
    if (suivi224 && suivi224.liaisons224) rep.liaisons224 = suivi224.liaisons224;
    if (d.genre === 'rapport' && d.niveau === 'complet' && idAudio220(d.id) && versionAudio220(d.version)) {
      try {
        if (dossierAudio220(true)) {
          rep.audio220_disponible = true;
          if (comparerVersions(d.version,'2.24') >= 0) rep.audio224_max_s = 20;
        }
      } catch (ignore) {}
    }
    return reponse(rep);
  } catch (err) {
    return reponse({ok: false, raison: String(err).slice(0, 120)});
  }
}

/**
 * Un seul fichier « <numéro du PC>.json » par PC dans le dossier Rapports : chaque nouveau rapport s'ajoute à la suite,
 * dans la liste « rapports » (chaque entrée garde son heure de réception : « recu », « recu_ms »).
 * Au-delà de TAILLE_MAX_FICHIER, le fichier plein est mis de côté (renommé « date_numéro.json », toujours lisible) et un
 * nouveau fichier est commencé. Les entrées de plus de 12 mois sont retirées. Les anciens fichiers « date_numéro.json »
 * (un par rapport) restent valables : tout ce qui lit les rapports comprend les deux formes.
 */
var TAILLE_MAX_FICHIER = 1.5 * 1024 * 1024;
function ajouterRapport(dossier, id, d) {
  // (appelé sous le verrou de doPost depuis la v20)
  {
    var maintenant = new Date();
    var entree = JSON.parse(JSON.stringify(d));
    entree.recu = Utilities.formatDate(maintenant, 'Europe/Paris', "yyyy-MM-dd'T'HH:mm:ss");
    entree.recu_ms = maintenant.getTime();
    var nom = id + '.json';
    var it = dossier.getFilesByName(nom);
    if (it.hasNext()) {
      var f = it.next();
      var contenu = null;
      try { contenu = JSON.parse(f.getBlob().getDataAsString()); } catch (e) { contenu = null; }
      if (contenu && contenu.rapports instanceof Array && f.getSize() < TAILLE_MAX_FICHIER) {
        var limite = Date.now() - CONSERVATION_JOURS * 86400000;
        contenu.rapports = contenu.rapports.filter(function (r) { return !r.recu_ms || r.recu_ms >= limite; });
        contenu.rapports.push(entree);
        f.setContent(JSON.stringify(contenu));
        return;
      }
      // plein (ou illisible) : mis de côté sans rien perdre, puis un nouveau fichier est commencé
      f.setName(Utilities.formatDate(maintenant, 'Europe/Paris', 'yyyy-MM-dd_HH-mm-ss') + '_' + id + '.json');
    }
    dossier.createFile(nom, JSON.stringify({id: id, genre: 'rapports_pc', rapports: [entree]}), 'application/json');
  }
}

/**
 * Dédoublonnage : un même envoi (même PC, même genre, même texte) reçu plusieurs fois en moins de
 * 60 secondes n'est enregistré qu'une fois (ex. 6 « Idée » identiques en 4 secondes).
 * Renvoie true si c'est un doublon (l'envoi est alors accepté mais ignoré).
 */
var DELAI_DOUBLON_S = 60;
// (v20) Trois morceaux, appelés par doPost sous son verrou : l'empreinte, « déjà reçu ? », puis « reçu » APRÈS l'enregistrement.
function cleDoublon(id, genre, d, brut) {
  var contenu = (genre === 'probleme' || genre === 'idee') ? String(d.texte || '').trim() : brut;
  return 'dbl_' + Utilities.base64EncodeWebSafe(Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, genre + '|' + id + '|' + contenu));
}

function dejaRecu(cle) {
  var avant = Number(PropertiesService.getScriptProperties().getProperty(cle) || 0);
  return !!avant && Date.now() - avant < DELAI_DOUBLON_S * 1000;
}

function noterRecu(cle) {
  var props = PropertiesService.getScriptProperties();   // (le cache de Google se propage trop lentement : on garde ici)
  var maintenant = Date.now();
  var toutes = props.getProperties();                    // on en profite pour oublier les anciennes empreintes
  Object.keys(toutes).forEach(function (k) {
    if (k.indexOf('dbl_') === 0 && maintenant - Number(toutes[k]) > 10 * 60 * 1000) props.deleteProperty(k);
  });
  props.setProperty(cle, String(maintenant));
}


// =============================================================================================
//  Chat d'assistance (1.72) : l'utilisateur écrit depuis Jarvis, le créateur répond depuis son programme.
//   - Un PC ne lit QUE sa propre conversation (il doit donner son numéro complet, 32 caractères,
//     qui ne quitte jamais son PC autrement que vers ce dépôt).
//   - Le créateur s'identifie avec une clé secrète gardée sur son PC. Seule son empreinte (SHA-256)
//     est gardée ici. La toute première clé reçue (admin_init) devient la clé : ensuite plus personne
//     ne peut la changer, sauf en effaçant la propriété CHAT_CLE dans l'éditeur du script.
//   - Les messages sont rangés dans le tableur « Chat de Jarvis » (onglets Messages et Conversations).
//   - Limites : 1500 caractères par message, 30 messages par 24 h et par PC, numéros bloquables.
// =============================================================================================
var CHAT_MAX_TEXTE = 1500;
var CHAT_MAX_JOUR = 30;
var CHAT_MAX_RENDUS = 60;          // messages renvoyés à un PC (les plus récents)

function chatClasseur() {
  return ouvrirGarde('ID_CHAT', function (id) { return SpreadsheetApp.openById(id); }, chatClasseurCherche);
}

function chatClasseurCherche() {
  var r = racine();
  var it = r.getFilesByName('Chat de Jarvis');
  if (it.hasNext()) return SpreadsheetApp.open(it.next());
  var ss = SpreadsheetApp.create('Chat de Jarvis');
  DriveApp.getFileById(ss.getId()).moveTo(r);
  var m = ss.getSheets()[0];
  m.setName('Messages');
  m.appendRow(['Date', 'PC', 'Sens', 'Texte', 'Numéro', 'Version']);
  m.setFrozenRows(1);
  var c = ss.insertSheet('Conversations');
  c.appendRow(['PC', 'État', 'Bloqué', 'Lu par le créateur le']);
  c.setFrozenRows(1);
  return ss;
}

function chatFeuille(nom) { return chatClasseur().getSheetByName(nom); }

function chatTexte(t) {
  return String(t || '').replace(/\r\n?/g, '\n').replace(/[\u0000-\u0008\u000b-\u001f]/g, '').trim().slice(0, CHAT_MAX_TEXTE);
}

function chatNumero() {
  return 'm' + Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36);
}

/** La ligne (1, 2...) de ce PC dans l'onglet Conversations, ou 0. */
function chatLigneConv(f, id) {
  var t = f.getRange('A:A').createTextFinder(id).matchEntireCell(true).findNext();
  return t ? t.getRow() : 0;
}

function chatConv(id) {
  var f = chatFeuille('Conversations');
  var l = chatLigneConv(f, id);
  if (!l) return {feuille: f, ligne: 0, etat: '', bloque: false, lu: null, releve: 0, lu_pc: 0};
  var v = f.getRange(l, 1, 1, 6).getValues()[0];
  return {feuille: f, ligne: l, etat: String(v[1] || ''), bloque: String(v[2]) === 'oui', lu: v[3] instanceof Date ? v[3] : null,
          releve: v[4] instanceof Date ? v[4].getTime() : 0, lu_pc: v[5] instanceof Date ? v[5].getTime() : 0};
}

function chatRegler(id, colonne, valeur) {
  var f = chatFeuille('Conversations');
  var l = chatLigneConv(f, id);
  if (!l) { f.appendRow([id, '', '', '']); l = f.getLastRow(); }
  f.getRange(l, colonne).setValue(valeur);
}

function chatMessages(filtre) {
  var f = chatFeuille('Messages');
  var n = f.getLastRow();
  if (n < 2) return [];
  return f.getRange(2, 1, n - 1, 6).getValues().filter(function (v) { return v[1] && (!filtre || v[1] === filtre); })
    .map(function (v) {
      return {date: v[0] instanceof Date ? v[0].getTime() : 0, id: String(v[1]), sens: String(v[2]),
              texte: String(v[3]), numero: String(v[4]), version: lireVersion(v[5])};
    });
}

function chatEnvoyer(id, d) {
  var texte = chatTexte(d.texte);
  if (!texte) return {ok: false, raison: 'vide'};
  var verrou = LockService.getScriptLock();
  verrou.waitLock(20000);
  try {
    var conv = chatConv(id);
    if (conv.bloque) return {ok: false, raison: 'refuse'};
    var depuis = Date.now() - 86400000;
    var recents = chatMessages(id).filter(function (m) { return m.sens === 'u' && m.date > depuis; });
    if (recents.length >= CHAT_MAX_JOUR) return {ok: false, raison: 'trop'};
    var dernier = recents[recents.length - 1];
    if (dernier && dernier.texte === texte && Date.now() - dernier.date < 60000) return {ok: true, numero: dernier.numero, doublon: true};
    var numero = chatNumero();
    var fm = chatFeuille('Messages');
  fm.appendRow([new Date(), id, 'u', texte, numero, String(d.version || '').slice(0, 20)]);
  ecrireVersion(fm, fm.getLastRow(), 6, String(d.version || '').slice(0, 20));
    chatRegler(id, 2, 'à répondre');
  } finally {
    verrou.releaseLock();
  }
  return {ok: true, numero: numero};
}

function chatLire(id) {
  PropertiesService.getScriptProperties().deleteProperty('chatpour_' + id);   // lu : plus rien n'attend
  var tous = chatMessages(id);
  var liste = tous.slice(-CHAT_MAX_RENDUS).map(function (m) {
    return {date: m.date, sens: m.sens, texte: m.texte, numero: m.numero};
  });
  // 05/12/2026 : « distribué » : un message du créateur plus récent que le dernier relevé vient d'être remis au PC
  try {
    var dernierC = 0;
    tous.forEach(function (m) { if (m.sens === 'c' && m.date > dernierC) dernierC = m.date; });
    if (dernierC) {
      var conv = chatConv(id);
      if (conv.releve < dernierC) { chatEntetes(); chatRegler(id, 5, new Date()); }
    }
  } catch (e) {}
  return {ok: true, messages: liste};
}

/** 05/12/2026 : les titres des colonnes des accusés (onglet Conversations), écrits une seule fois. */
function chatEntetes() {
  var f = chatFeuille('Conversations');
  if (!f.getRange(1, 5).getValue()) f.getRange(1, 5, 1, 2).setValues([['Relevé par le PC le', 'Lu par le PC le']]);
}

/** 05/12/2026 : l'utilisateur a vu les messages du créateur (page Assistance, « lis le message », fiche ouverte). */
function chatVu(id) {
  var conv = chatConv(id);
  if (!conv.ligne) return {ok: false, raison: 'conversation'};
  chatEntetes();
  chatRegler(id, 6, new Date());
  return {ok: true};
}

function chatEffacer(id) {
  var verrou = LockService.getScriptLock();
  verrou.waitLock(20000);
  var n = 0;
  try {
    var f = chatFeuille('Messages');
    var lignes = f.getRange('B:B').createTextFinder(id).matchEntireCell(true).findAll()
      .map(function (c) { return c.getRow(); }).sort(function (a, b) { return b - a; });
    lignes.forEach(function (l) { f.deleteRow(l); n++; });
    var c = chatFeuille('Conversations');
    var l = chatLigneConv(c, id);
    if (l) {
      var bloque = String(c.getRange(l, 3).getValue()) === 'oui';
      if (bloque) c.getRange(l, 2).setValue('');    // un numéro bloqué le reste, même après effacement
      else c.deleteRow(l);
    }
  } finally {
    verrou.releaseLock();
  }
  PropertiesService.getScriptProperties().deleteProperty('chatpour_' + id);
  return {ok: true, effaces: n};
}

// ----- Côté créateur (son programme « Chat de Jarvis », sur son PC) -----

function chatEmpreinte(cle) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, String(cle))
    .map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
}

function chatCleValide(cle) {
  if (!cle || String(cle).length < 32) return false;
  var cache = CacheService.getScriptCache();
  var gardee = cache.get('CHAT_CLE');
  if (!gardee) {
    gardee = PropertiesService.getScriptProperties().getProperty('CHAT_CLE') || '';
    if (gardee) cache.put('CHAT_CLE', gardee, 21600);
  }
  return !!gardee && gardee === chatEmpreinte(cle);
}

function chatAdmin(d) {
  var genre = String(d.genre);
  if (genre === 'admin_init') {
    var props = PropertiesService.getScriptProperties();
    if (props.getProperty('CHAT_CLE')) return {ok: chatCleValide(d.cle), deja: true};
    if (!d.cle || String(d.cle).length < 32) return {ok: false, raison: 'cle'};
    props.setProperty('CHAT_CLE', chatEmpreinte(d.cle));
    chatClasseur();
    return {ok: true};
  }
  if (!chatCleValide(d.cle)) return {ok: false, raison: 'cle'};
  if (genre.indexOf('admin_audio_') === 0) {
    try { return adminAudio220(d); }
    catch (ignore) { return {ok:false,raison:'indisponible'}; }
  }
  var id = String(d.pc || '').replace(/[^a-f0-9]/gi, '').slice(0, 32);
  if (genre === 'admin_liste') return chatListe(d.tous === true);
  if (genre === 'admin_messages') return adminMessages();          // outil du créateur v4 : idées et problèmes
  if (genre === 'admin_fait') return adminFait(String(d.fichier || ''), String(d.version || '').slice(0, 20));
  if (id.length < 16) return {ok: false, raison: 'id'};
  if (genre === 'admin_liaison224') return retour224(id,d);
  if (genre === 'admin_conversation') {
    chatRegler(id, 4, new Date());
    var accuses = chatConv(id);                                        // 05/12/2026 : distribué / lu
    return {ok: true, releve: accuses.releve, lu_pc: accuses.lu_pc,
            messages: chatMessages(id).map(function (m) { return {date: m.date, sens: m.sens, texte: m.texte, numero: m.numero, version: m.version}; })};
  }
  if (genre === 'admin_repondre') {
    var texte = chatTexte(d.texte);
    if (!texte) return {ok: false, raison: 'vide'};
    var numero = chatNumero();
    chatFeuille('Messages').appendRow([new Date(), id, 'c', texte, numero, '']);
    PropertiesService.getScriptProperties().setProperty('chatpour_' + id, '1');   // dit au PC, à son prochain signal
    chatRegler(id, 2, 'répondu');
    chatRegler(id, 4, new Date());
    return {ok: true, numero: numero};
  }
  if (genre === 'admin_etat') {
    var etat = {a_repondre: 'à répondre', repondu: 'répondu', termine: 'terminé'}[String(d.etat)];
    if (!etat) return {ok: false, raison: 'etat'};
    chatRegler(id, 2, etat);
    return {ok: true};
  }
  if (genre === 'admin_bloquer') {
    chatRegler(id, 3, d.bloquer ? 'oui' : '');
    return {ok: true};
  }
  if (genre === 'admin_effacer') return chatEffacer(id);
  return {ok: false, raison: 'genre'};
}

/** Une ligne par conversation, avec l'état de Jarvis d'après le tableau des utilisateurs. */
function chatListe(tous) {
  var convs = {}, tousMessages = chatMessages(null);   // lu une seule fois (01/12/2026)
  tousMessages.forEach(function (m) {
    var c = convs[m.id] = convs[m.id] || {pc: m.id, numero: court(m.id), messages: 0, dernier: null, version_message: ''};
    c.messages++;
    c.dernier = m;
    if (m.sens === 'u' && m.version) c.version_message = m.version;
  });
  var f = chatFeuille('Conversations');
  var n = f.getLastRow();
  if (n >= 2) {
    f.getRange(2, 1, n - 1, 4).getValues().forEach(function (v) {
      var id = String(v[0]);
      if (!id) return;
      var c = convs[id] = convs[id] || {pc: id, numero: court(id), messages: 0, dernier: null, version_message: ''};
      c.etat = String(v[1] || '');
      c.bloque = String(v[2]) === 'oui';
      c.lu = v[3] instanceof Date ? v[3].getTime() : 0;
    });
  }
  var pc = {};
  try {
    tableau().getSheetByName('PC').getDataRange().getValues().slice(1).forEach(function (r) {
      pc[String(r[0])] = {signal: r[2] instanceof Date ? r[2].getTime() : 0, version: lireVersion(r[3]), nom: String(r[6] || ''),
                          premier: r[1] instanceof Date ? r[1].getTime() : 0, windows: String(r[4] || ''), niveau: String(r[5] || ''),
                          materiel: String(r[8] || ''), micro: String(r[9] || ''),
                          ecoute: String(r[10] || '') === '[object Object]' ? '' : String(r[10] || ''),
                          id_pc: numero224(r[11]), id_compte: numero224(r[12])};
    });
  } catch (e) {}
  var messagesParPc = {};
  tousMessages.forEach(function (m) { (messagesParPc[m.id] = messagesParPc[m.id] || []).push(m); });
  var liste = Object.keys(convs).map(function (id) {
    var c = convs[id], p = pc[id] || {};
    var nonLus = (messagesParPc[id] || []).filter(function (m) { return m.sens === 'u' && m.date > (c.lu || 0); }).length;
    return {pc: id, numero: c.numero, etat: c.etat || '', bloque: !!c.bloque, messages: c.messages, non_lus: nonLus,
            dernier: c.dernier ? {date: c.dernier.date, sens: c.dernier.sens, texte: c.dernier.texte.slice(0, 200)} : null,
            signal: p.signal || 0, version: p.version || c.version_message || '', nom: p.nom || '',
            premier: p.premier || 0, windows: p.windows || '', niveau: p.niveau || '', materiel: p.materiel || '', micro: p.micro || '',
            ecoute: p.ecoute || '', id_pc: p.id_pc || id, id_compte: p.id_compte || ''};
  });
  if (tous) {   // option « tous les PC » : aussi ceux du tableau qui n'ont jamais écrit (sans créer de conversation)
    Object.keys(pc).forEach(function (id) {
      if (!id || convs[id]) return;
      var p = pc[id];
      liste.push({pc: id, numero: court(id), etat: '', bloque: false, messages: 0, non_lus: 0, dernier: null,
                  signal: p.signal || 0, version: p.version || '', nom: p.nom || '',
                  premier: p.premier || 0, windows: p.windows || '', niveau: p.niveau || '', materiel: p.materiel || '', micro: p.micro || '',
                  ecoute: p.ecoute || '', id_pc: p.id_pc || id, id_compte: p.id_compte || ''});
    });
  }
  return {ok: true, conversations: liste, maintenant: Date.now()};
}

function doGet() {
  return ContentService.createTextOutput('Dépôt des rapports de Jarvis : en service.');
}

function reponse(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

// Jarvis 2 (02/12/2026) : le dossier et les deux classeurs étaient RECHERCHÉS par leur nom dans Drive à chaque appel
// (plusieurs fois par appel) : 3,5 à 5 s pour la liste du Centre de contrôle. Leur identifiant est maintenant gardé
// (propriétés du script) et ouvert directement ; s'il ne marche plus (fichier supprimé, recréé), on cherche comme avant.
var _OUVERTS = {};

function ouvrirGarde(cle, ouvrirParId, chercher) {
  if (_OUVERTS[cle]) return _OUVERTS[cle];
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty(cle);
  var objet = null;
  if (id) {
    try { objet = ouvrirParId(id); } catch (e) { objet = null; }
    try { if (objet && objet.isTrashed && objet.isTrashed()) objet = null; } catch (e) {}
  }
  if (!objet) {
    objet = chercher();
    props.setProperty(cle, objet.getId());
  }
  _OUVERTS[cle] = objet;
  return objet;
}

function racine() {
  return ouvrirGarde('ID_RACINE', function (id) { return DriveApp.getFolderById(id); }, function () {
    var it = DriveApp.getFoldersByName(DOSSIER_RACINE);
    return it.hasNext() ? it.next() : DriveApp.createFolder(DOSSIER_RACINE);
  });
}

function sousDossier(nom) {
  return ouvrirGarde('ID_DOSSIER_' + nom, function (id) { return DriveApp.getFolderById(id); }, function () {
    var r = racine();
    var it = r.getFoldersByName(nom);
    return it.hasNext() ? it.next() : r.createFolder(nom);
  });
}

function tableau() {
  return ouvrirGarde('ID_TABLEAU', function (id) { return SpreadsheetApp.openById(id); }, tableauCherche);
}

function tableauCherche() {
  var r = racine();
  var it = r.getFilesByName('Utilisateurs de Jarvis');
  var ss;
  if (it.hasNext()) {
    ss = SpreadsheetApp.open(it.next());
  } else {
    ss = SpreadsheetApp.create('Utilisateurs de Jarvis');
    DriveApp.getFileById(ss.getId()).moveTo(r);
    var f = ss.getSheets()[0];
    f.setName('PC');
    f.appendRow(['Numéro anonyme', 'Premier signal', 'Dernier signal', 'Version de Jarvis', 'Windows', 'Niveau']);
    var b = ss.insertSheet('Résumé');
    b.getRange('A1:A5').setValues([['Installations (PC différents)'], ['Actifs dans la dernière heure'],
      ["Actifs aujourd'hui"], ['Actifs ces 30 derniers jours'], ['Mis à jour']]);
    // v21 : colonnes entières (une ligne insérée en haut ne décale plus les plages : le 1er PC était oublié)
    b.getRange('B1:B5').setFormulas([['=COUNTA(UNIQUE(FILTER(IF(PC!L2:L<>"";PC!L2:L;PC!A2:A);PC!A2:A<>"")))'], ['=SUMPRODUCT(ISNUMBER(PC!C:C)*(PC!C:C>NOW()-1/24))'],
      ['=SUMPRODUCT(ISNUMBER(PC!C:C)*(PC!C:C>=TODAY()))'], ['=SUMPRODUCT(ISNUMBER(PC!C:C)*(PC!C:C>NOW()-30))'], ['=NOW()']]);
  }
  return ss;
}

/** Un numéro anonyme complet (32 caractères), ou rien : jamais un nom ni un texte libre. */
function numero224(v) { v = String(v || ''); return /^[a-f0-9]{32}$/.test(v) ? v : ''; }

// Retour technique au seul profil ayant fait la demande. La ligne PC porte
// uniquement la référence et la date déjà connues, avec l'état confirmé.
function concordance224(f) {
  return f && typeof f.ref === 'string' && /^[a-f0-9]{32}$/.test(f.ref) &&
      typeof f.date === 'number' && Number.isSafeInteger(f.date) && f.date > 0;
}
function etats224(f, l) {
  var contenu = String(f.getRange(l,14).getValue() || '');
  if (!contenu) return [];
  var liste = JSON.parse(contenu);
  if (!Array.isArray(liste) || liste.length>100 || !liste.every(function (s) {
    return concordance224(s) && typeof s.relie === 'boolean';
  })) throw new Error('suivi invalide');
  return liste;
}
function retour224(id,d) {
  if (d.pc !== id || !numero224(id) || !concordance224(d) || typeof d.relie !== 'boolean') return {ok:false,raison:'format'};
  var verrou=LockService.getScriptLock();
  verrou.waitLock(20000);
  try {
    var f=tableau().getSheetByName('PC');
    var l=chatLigneConv(f,id);
    if (l<2 || String(f.getRange(l,1).getValue())!==id) return {ok:false,raison:'absent'};
    var titre='Liaisons Discord (suivi 2.24)';
    if (f.getRange(1,14).getValue() && f.getRange(1,14).getValue()!==titre) return {ok:false,raison:'colonne'};
    var avant=etats224(f,l);
    var apres=[];
    for (var i=0;i<avant.length;i++) {
      var x=avant[i];
      if (x.ref !== d.ref) apres.push(x);
      else if (x.date>d.date || (x.date===d.date && !x.relie && d.relie)) return {ok:false,raison:'ancien'};
    }
    if (apres.length>=100) return {ok:false,raison:'limite'};
    apres.push({ref:d.ref,date:d.date,relie:d.relie});
    f.getRange(1,14).setValue(titre);
    f.getRange(l,14).setValue(JSON.stringify(apres));
    SpreadsheetApp.flush();
    return {ok:true,ref:d.ref,date:d.date,relie:d.relie};
  } finally { verrou.releaseLock(); }
}

function signal(id, d) {
  // v21 : une version plus ancienne que le suivi n'ajoute ni ne met à jour de ligne ; le drapeau « chat » reste renvoyé
  if (sousVersionMin(d.version)) {
    return {ok: true, suivi: false, chat: !!PropertiesService.getScriptProperties().getProperty('chatpour_' + id)};
  }
  var verrou = LockService.getScriptLock();
  verrou.waitLock(20000);
  try {
    var f = tableau().getSheetByName('PC');
    var trouve = f.getRange('A:A').createTextFinder(id).matchEntireCell(true).findNext();
    var maintenant = new Date();
    var version = String(d.version || '').slice(0, 20);
    var windows = String(d.windows || '').slice(0, 40);
    var niveau = String(d.niveau || '');
    // Un rapport donne « testeur » à part (d.testeur), le signal horaire l'écrit dans le niveau : même affichage pour les deux,
    // sinon la mention « + testeur » disparaissait du tableau à chaque rapport reçu.
    if (d.testeur === true && niveau.indexOf('testeur') < 0) niveau += ' + testeur';
    niveau = niveau.slice(0, 24);
    var ligne;
    if (trouve) {
      ligne = trouve.getRow();
      // un problème ou une idée n'envoie pas toujours Windows ni le niveau : on garde alors ce qui était connu
      var avant = f.getRange(ligne, 4, 1, 3).getValues()[0];
      f.getRange(ligne, 3, 1, 4).setValues([[maintenant, version || lireVersion(avant[0]), windows || avant[1], niveau || avant[2]]]);
    } else {
      f.appendRow([id, maintenant, maintenant, version, windows, niveau]);
      // 04/12/2026 : la ligne créée est RETROUVÉE par son numéro (avant : « dernière ligne », qui a une fois désigné la
      // ligne d'en dessous : le matériel du PC b5c708 s'est retrouvé seul sur une ligne vide)
      SpreadsheetApp.flush();
      var creee = f.getRange('A:A').createTextFinder(id).matchEntireCell(true).findNext();
      ligne = creee ? creee.getRow() : f.getLastRow();
    }
    // garde-fou : on n'écrit jamais le nom, le matériel ou le micro sur une ligne qui n'est pas celle de ce PC
    if (String(f.getRange(ligne, 1).getValue()) !== String(id)) return {ok: true, chat: false};
    ecrireVersion(f, ligne, 4, version || lireVersion(f.getRange(ligne, 4).getValue()));   // toujours du texte
    // Depuis la 1.50 : le nom que l'utilisateur a donné lui-même à son PC (colonne G, seulement s'il y en a un)
    // et le type de matériel envoyé par le compteur anonyme (colonne I). La colonne H reste libre pour les notes.
    if (f.getRange(1, 9).getValue() === '') f.getRange(1, 9).setValue('Matériel (compteur anonyme)');
    var nom = String(d.nom || '').replace(/[\r\n\t]/g, ' ').trim().slice(0, 40);
    if (nom) f.getRange(ligne, 7).setValue(nom);
    var m = d.materiel;
    if (m && typeof m === 'object') {
      var morceaux = [];
      if (m.processeur) morceaux.push(String(m.processeur).slice(0, 80) + (m.coeurs ? ' (' + m.coeurs + ' cœurs)' : ''));
      if (m.memoire_go) morceaux.push(m.memoire_go + ' Go');
      if (m.carte_graphique) morceaux.push(String(m.carte_graphique).slice(0, 120));
      else if (m.cartes_graphiques && m.cartes_graphiques.length) {        // (rapport technique : liste de cartes)
        morceaux.push(m.cartes_graphiques.map(function (c) { return String((c && c.nom) || ''); })
          .filter(String).join(' + ').slice(0, 120));
      }
      if (m.portable === true) morceaux.push('portable');
      if (m.portable === false) morceaux.push('fixe');
      if (morceaux.length) f.getRange(ligne, 9).setValue(morceaux.join(', ').slice(0, 300));
      // Depuis le 28/11/2026 : le micro (envoyé seulement par les rapports technique ou complet) en colonne J.
      // Le compteur horaire n'envoie pas de micro : la colonne garde alors la dernière valeur connue.
      if (m.micro) {
        if (f.getRange(1, 10).getValue() === '') f.getRange(1, 10).setValue("Micro (d'après les rapports)");
        f.getRange(ligne, 10).setValue(String(m.micro).replace(/[\r\n\t]/g, ' ').slice(0, 100));
      }
    }
    // 2.08 (08/12/2026) : l'état de l'écoute Parakeet en quelques mots (« prêt », « téléchargement 320/640 Mo »,
    // « échec : site injoignable »), envoyé par tous les PC avec le compteur anonyme, en colonne K.
    // Seulement un TEXTE : un rapport passe aussi par ici, et son champ « ecoute » est le bilan du micro (un objet).
    if (typeof d.ecoute === 'string' && d.ecoute) {
      if (f.getRange(1, 11).getValue() === '') f.getRange(1, 11).setValue('Écoute (compteur anonyme)');
      f.getRange(ligne, 11).setValue(String(d.ecoute).replace(/[\r\n\t]/g, ' ').slice(0, 60));
    }
    // 2.24 (PC partagé) : colonnes L et M, le numéro du PC et celui du compte. Une version plus ancienne n'envoie rien : rien n'est écrit.
    var idPc = numero224(d.id_pc), idCompte = numero224(d.id_compte);
    if (idPc && idCompte) {
      if (f.getRange(1, 12).getValue() === '') f.getRange(1, 12, 1, 2).setValues([['Numéro du PC', 'Numéro du compte']]);
      f.getRange(ligne, 12, 1, 2).setNumberFormat('@').setValues([[idPc, idCompte]]);
    }
    if (d.genre === 'rapport' && d.id === id && (d.niveau === 'complet' || d.niveau === 'technique') &&
        Array.isArray(d.discord219) && d.discord219.length && d.discord219.length <= 100) {
      try {
        var retours=etats224(f,ligne).filter(function(s) {
          return d.discord219.some(function(x) {
            return concordance224(x) && x.actif===true && s.ref===x.ref && s.date===x.date;
          });
        }).map(function(s) {return {ref:s.ref,date:s.date,relie:s.relie};});
      } catch (ignore) {}  // Une colonne illisible n'empêche ni le rapport ni le signal.
    }
  } finally {
    verrou.releaseLock();
  }
  // 1.82 : le créateur a écrit à ce PC (même s'il n'a jamais écrit) : le PC va lire sa conversation
  var statut={ok: true, chat: !!PropertiesService.getScriptProperties().getProperty('chatpour_' + id)};
  if (retours && retours.length) statut.liaisons224=retours;
  return statut;
}

function effacer(id, idExact) {
  var n = 0, echecAudio = false;
  try { if (idExact !== false) n = retirerAudio220(id); }
  catch (ignore) { echecAudio = true; }
  var dossiers = racine().getFolders();
  while (dossiers.hasNext()) {
    var fichiers = dossiers.next().searchFiles('title contains "' + id + '"');
    while (fichiers.hasNext()) { fichiers.next().setTrashed(true); n++; }
  }
  var f = tableau().getSheetByName('PC');
  var trouve = f.getRange('A:A').createTextFinder(id).matchEntireCell(true).findNext();
  if (trouve) f.deleteRow(trouve.getRow());
  // 01/12/2026 : les idées et problèmes recopiés dans l'onglet « Idées et problèmes » partent aussi
  // (colonne G = nom du fichier, qui contient le numéro complet du PC)
  try {
    var ip = tableau().getSheetByName('Idées et problèmes');
    if (ip) {
      ip.getRange('G:G').createTextFinder(id).matchEntireCell(false).findAll()
        .map(function (c) { return c.getRow(); }).filter(function (l) { return l > 1; })
        .sort(function (a, b) { return b - a; })
        .forEach(function (l) { ip.deleteRow(l); n++; });
    }
  } catch (e) {}
  try { n += chatEffacer(id).effaces; } catch (e) {}
  if (echecAudio) return {ok:false,raison:'effacement audio indisponible'};
  return {ok: true, effaces: n};
}

/**
 * Lancé chaque jour par un déclencheur : efface tout ce qui a été reçu il y a plus de 12 mois.
 * 15/12/2026 (v20) : avant, un fichier était effacé selon sa DERNIÈRE modification. Le fichier d'un PC (complété à
 * chaque rapport) et une archive « date_numéro.json » (mise de côté quand le fichier était plein) pouvaient donc garder
 * des rapports de plus de 12 mois. Maintenant chaque rapport est jugé sur sa propre date de réception (« recu_ms ») :
 * les trop vieux sont retirés du fichier, et le fichier part à la corbeille quand il n'en reste aucun.
 * Les autres envois (un fichier par envoi) sont jugés sur leur date de création, qui est leur date de réception.
 * Les copies des idées et problèmes de l'onglet « Idées et problèmes » suivent la même règle.
 */
function nettoyer() {
  var limiteMs = Date.now() - CONSERVATION_JOURS * 86400000;
  var dossiers = racine().getFolders();
  while (dossiers.hasNext()) {
    var fichiers = dossiers.next().getFiles();
    while (fichiers.hasNext()) {
      try { nettoyerFichier(fichiers.next(), limiteMs); } catch (e) {}
    }
  }
  try { nettoyerOnglet(limiteMs); } catch (e) {}
  try { retirerAudio220(null); }
  catch (ignore) { throw new Error('Nettoyage audio indisponible'); }
}

function nettoyerFichier(x, limiteMs) {
  if (x.isTrashed()) return;
  var cree = x.getDateCreated().getTime();
  var contenu = null;
  if (/\.json$/i.test(x.getName())) {
    try { contenu = JSON.parse(x.getBlob().getDataAsString()); } catch (e) { contenu = null; }
  }
  if (!(contenu && contenu.rapports instanceof Array)) {
    if (cree < limiteMs) x.setTrashed(true);              // un envoi = un fichier : créé à sa réception
    return;
  }
  // fichier d'un PC ou archive : relu sous le verrou (un rapport a pu arriver entre-temps)
  var verrou = LockService.getScriptLock();
  verrou.waitLock(20000);
  try {
    contenu = JSON.parse(x.getBlob().getDataAsString());
    var gardes = contenu.rapports.filter(function (r) { return Number((r && r.recu_ms) || cree) >= limiteMs; });
    if (!gardes.length) x.setTrashed(true);
    else if (gardes.length < contenu.rapports.length) {
      contenu.rapports = gardes;
      x.setContent(JSON.stringify(contenu));
    }
  } finally {
    verrou.releaseLock();
  }
}

/** Les lignes de plus de 12 mois de l'onglet « Idées et problèmes » (copies des envois) sont retirées. */
function nettoyerOnglet(limiteMs) {
  var f = tableau().getSheetByName('Idées et problèmes');
  if (!f || f.getLastRow() < 2) return;
  var dates = f.getRange(2, 1, f.getLastRow() - 1, 1).getValues();
  for (var i = dates.length - 1; i >= 0; i--) {
    var v = dates[i][0];
    if (v instanceof Date && v.getTime() < limiteMs) f.deleteRow(i + 2);
  }
}

/** À lancer une fois à la main : crée le dossier, le tableau et le nettoyage quotidien. */
function installer() {
  tableau();
  ['Rapports', 'Problèmes', 'Idées', 'Questionnaires'].forEach(sousDossier);
  retirerTaches(['nettoyer']);                     // (v20) seulement l'ancien nettoyage : les autres tâches restent
  ScriptApp.newTrigger('nettoyer').timeBased().everyDays(1).atHour(4).create();
}

/**
 * 15/12/2026 (v20) : retire seulement les déclencheurs des fonctions nommées. Avant, TOUS les déclencheurs du projet
 * étaient effacés à chaque réinstallation, y compris ceux ajoutés à la main pour d'autres automatisations.
 */
function retirerTaches(noms) {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (noms.indexOf(t.getHandlerFunction()) >= 0) ScriptApp.deleteTrigger(t);
  });
}


// =============================================================================================
//  Exploitation des rapports (tâches automatiques, aucun accès de l'extérieur)
//   - rangerMessages : chaque jour, les problèmes et idées reçus sont recopiés dans l'onglet
//                      « Idées et problèmes » du tableau ; la colonne « Fait dans la version » se
//                      remplit quand c'est corrigé, pour « Vous l'avez demandé, on l'a fait ».
//   - alerteVersions : chaque jour, un mail si les erreurs montent nettement après une nouvelle version.
//   - resumeHebdo    : chaque lundi matin, un mail avec le résumé de la semaine.
// =============================================================================================

function destinataire() { return Session.getEffectiveUser().getEmail(); }
function dateFr(d) { return Utilities.formatDate(d, 'Europe/Paris', 'dd/MM/yyyy HH:mm'); }
function court(id) { return String(id || '').slice(0, 6); }

/** Les fichiers JSON d'un sous-dossier reçus depuis une date, du plus ancien au plus récent. */
function fichiersDepuis(nomDossier, depuis) {
  var res = [], it = sousDossier(nomDossier).getFiles();
  while (it.hasNext()) {
    var f = it.next();
    if (f.getLastUpdated() < depuis) continue;
    try {
      var contenu = JSON.parse(f.getBlob().getDataAsString());
      if (contenu && contenu.rapports instanceof Array) {          // 1.75 : un fichier par PC, plusieurs rapports dedans
        contenu.rapports.forEach(function (e) {
          var quand = new Date(e.recu_ms || f.getDateCreated());
          if (quand >= depuis) res.push({nom: f.getName(), date: quand, d: e});
        });
      } else if (f.getDateCreated() >= depuis) {
        res.push({nom: f.getName(), date: f.getDateCreated(), d: contenu});
      }
    } catch (e) {}
  }
  res.sort(function (a, b) { return a.date - b.date; });
  return res;
}

function compter(liste) {
  var c = {};
  liste.forEach(function (x) { if (x === undefined || x === null || x === '') return; c[x] = (c[x] || 0) + 1; });
  return c;
}

function premiers(c, n) {
  return Object.keys(c).sort(function (a, b) { return c[b] - c[a]; }).slice(0, n)
    .map(function (k) { return k + (c[k] > 1 ? ' (' + c[k] + ' fois)' : ''); });
}

function comparerVersions(a, b) {
  var x = String(a).split(/\D+/).map(Number), y = String(b).split(/\D+/).map(Number);
  for (var i = 0; i < Math.max(x.length, y.length); i++) {
    var d = (x[i] || 0) - (y[i] || 0);
    if (d) return d;
  }
  return 0;
}

/** Par version : nombre de rapports, de demandes et d'erreurs. */
function parVersion(rapports) {
  var pv = {};
  rapports.forEach(function (r) {
    var d = r.d, s = d.statistiques || {}, v = String(d.version || '?');
    pv[v] = pv[v] || {rapports: 0, demandes: 0, erreurs: 0, pc: {}};
    pv[v].rapports++;
    pv[v].demandes += s.demandes || 0;
    pv[v].erreurs += (d.erreurs || []).length;
    pv[v].pc[d.id] = true;
  });
  return pv;
}

/** Recopie les problèmes et idées reçus dans l'onglet « Idées et problèmes » du tableau. */
function rangerMessages() {
  var ss = tableau();
  var f = ss.getSheetByName('Idées et problèmes');
  if (!f) {
    f = ss.insertSheet('Idées et problèmes');
    f.appendRow(['Reçu le', 'Genre', 'Version', 'PC', 'Message', 'Fait dans la version', 'Fichier']);
    f.setFrozenRows(1);
    f.setColumnWidth(5, 520);
  }
  var deja = {};
  f.getRange('G:G').getValues().forEach(function (l) { deja[l[0]] = true; });
  var depuis = new Date(Date.now() - CONSERVATION_JOURS * 86400000);
  [['Problèmes', 'Problème'], ['Idées', 'Idée']].forEach(function (g) {
    fichiersDepuis(g[0], depuis).forEach(function (m) {
      if (deja[m.nom]) return;
      f.appendRow([m.date, g[1], String(m.d.version || ''), court(m.d.id), String(m.d.texte || '').slice(0, 2000), '', m.nom]);
      f.getRange(f.getLastRow(), 4).setNumberFormat('@').setValue(court(m.d.id));
      ecrireVersion(f, f.getLastRow(), 3, String(m.d.version || ''));   // 01/12/2026 : le numero du PC reste du TEXTE (9283e4 devenait 9,28E+07)
    });
  });
}

/** Outil du créateur v4 : les idées et problèmes (rangés d'abord dans l'onglet « Idées et problèmes »). */
function adminMessages() {
  rangerMessages();
  var f = tableau().getSheetByName('Idées et problèmes');
  if (!f || f.getLastRow() < 2) return {ok: true, messages: []};
  var liste = f.getRange(2, 1, f.getLastRow() - 1, 7).getValues().map(function (v) {
    return {t: v[0] instanceof Date ? v[0].getTime() : 0, genre: String(v[1] || ''), version: String(v[2] || ''),
            pc: String(v[3] || ''), texte: String(v[4] || ''), fait: String(v[5] || ''), fichier: String(v[6] || '')};
  });
  return {ok: true, messages: liste};
}

/** Outil du créateur v4 : note « Fait dans la version » pour une idée ou un problème (vide pour l'effacer). */
function adminFait(fichier, version) {
  var f = tableau().getSheetByName('Idées et problèmes');
  if (!f || !fichier) return {ok: false};
  var c = f.getRange('G:G').createTextFinder(fichier).matchEntireCell(true).findNext();
  if (!c) return {ok: false, raison: 'introuvable'};
  ecrireVersion(f, c.getRow(), 6, version);
  return {ok: true};
}

/** Un mail si, sur 7 jours, la dernière version fait nettement plus d'erreurs que la précédente. */
function alerteVersions() {
  var pv = parVersion(fichiersDepuis('Rapports', new Date(Date.now() - 7 * 86400000)));
  var vs = Object.keys(pv).filter(function (v) { return v !== '?'; }).sort(comparerVersions);
  if (vs.length < 2) return;
  var nv = vs[vs.length - 1], av = vs[vs.length - 2], n = pv[nv], a = pv[av];
  var tn = n.erreurs / Math.max(n.demandes, 1), ta = a.erreurs / Math.max(a.demandes, 1);
  var props = PropertiesService.getScriptProperties();
  if (props.getProperty('alerte_' + nv) || n.rapports < 3 || n.erreurs < 3 || tn <= 2 * ta) return;
  props.setProperty('alerte_' + nv, dateFr(new Date()));
  MailApp.sendEmail(destinataire(), 'Jarvis : plus d\'erreurs depuis la version ' + nv,
    'Depuis la version ' + nv + ', les PC qui envoient des rapports font plus d\'erreurs :\n\n' +
    '- version ' + nv + ' : ' + n.erreurs + ' erreur(s) pour ' + n.demandes + ' demandes (' + Object.keys(n.pc).length + ' PC)\n' +
    '- version ' + av + ' : ' + a.erreurs + ' erreur(s) pour ' + a.demandes + ' demandes (' + Object.keys(a.pc).length + ' PC)\n\n' +
    'Le détail des erreurs est dans les rapports du dossier « ' + DOSSIER_RACINE + ' » de ton Google Drive.\n' +
    'Demande à Claude de les regarder pour trouver la cause.');
}

/** Chaque lundi matin : le résumé de la semaine, par mail. */
function resumeHebdo() {
  rangerMessages();
  var depuis = new Date(Date.now() - 7 * 86400000);
  var pc = tableau().getSheetByName('PC').getDataRange().getValues().slice(1);
  var actifs = pc.filter(function (r) { return r[2] instanceof Date && r[2] >= depuis; });
  var nouveaux = pc.filter(function (r) { return r[1] instanceof Date && r[1] >= depuis; }).length;
  var rapports = fichiersDepuis('Rapports', depuis), problemes = fichiersDepuis('Problèmes', depuis);
  var idees = fichiersDepuis('Idées', depuis), questions = fichiersDepuis('Questionnaires', depuis);
  var demandes = 0, claude = 0, tablette = 0, faux = 0, incompris = [], erreurs = [], ateliers = [];
  rapports.forEach(function (r) {
    var d = r.d, s = d.statistiques || {};
    demandes += s.demandes || 0;
    claude += s.claude || 0;
    tablette += (s.par_origine || {}).tablette || 0;
    faux += (d.faux_reveils || {}).nombre || 0;
    (d.incompris || []).forEach(function (x) { incompris.push(x.texte); });
    (d.erreurs || []).forEach(function (x) {
      erreurs.push((x.type || x.source || '?') + ' : ' + String(x.message || '').slice(0, 90) + (x.ou ? ' [' + x.ou.join(', ') + ']' : ''));
    });
    (d.ateliers || []).forEach(function (x) { ateliers.push(x.nom + ' : ' + x.fin); });
  });
  var pv = parVersion(rapports), L = [];
  function liste(titre, elements, vide) {
    L.push('', titre);
    if (!elements.length) L.push('- ' + vide);
    elements.forEach(function (x) { L.push('- ' + x); });
  }
  L.push('Résumé de la semaine de Jarvis, du ' + dateFr(depuis) + ' au ' + dateFr(new Date()) + '.');
  liste('UTILISATEURS', ['PC installés en tout : ' + pc.length, 'Actifs cette semaine : ' + actifs.length + ' (dont ' + nouveaux + ' nouveaux)',
    'Versions des PC actifs : ' + (premiers(compter(actifs.map(function (r) { return String(r[3]); })), 10).join(', ') || 'aucune')], '');
  liste('RAPPORTS REÇUS : ' + rapports.length, ['Demandes : ' + demandes + ' (dont ' + claude + ' envoyées à Claude, ' + tablette + ' faites sur une tablette)',
    'Faux réveils : ' + faux].concat(Object.keys(pv).sort(comparerVersions).map(function (v) {
      return 'Version ' + v + ' : ' + pv[v].rapports + ' rapport(s) de ' + Object.keys(pv[v].pc).length + ' PC, ' + pv[v].erreurs + ' erreur(s) pour ' + pv[v].demandes + ' demandes';
    })), '');
  liste('ERREURS LES PLUS FRÉQUENTES', premiers(compter(erreurs), 10), 'aucune');
  liste('PHRASES MAL COMPRISES', premiers(compter(incompris), 15), 'aucune');
  liste('ATELIERS DES ENFANTS ARRÊTÉS', premiers(compter(ateliers), 10), 'aucun');
  liste('PROBLÈMES SIGNALÉS : ' + problemes.length, problemes.map(function (m) {
    return dateFr(m.date) + ', version ' + (m.d.version || '?') + ', PC ' + court(m.d.id) + ' : ' + String(m.d.texte || '').slice(0, 600);
  }), 'aucun');
  liste('IDÉES PROPOSÉES : ' + idees.length, idees.map(function (m) {
    return dateFr(m.date) + ', version ' + (m.d.version || '?') + ', PC ' + court(m.d.id) + ' : ' + String(m.d.texte || '').slice(0, 600);
  }), 'aucune');
  liste('QUESTIONNAIRES : ' + questions.length, questions.map(function (q) {
    var c = {};
    Object.keys(q.d).forEach(function (k) { if (['id', 'genre', 'windows', 'niveau'].indexOf(k) < 0) c[k] = q.d[k]; });
    return JSON.stringify(c).slice(0, 600);
  }), 'aucun');
  L.push('', 'Les idées et problèmes sont aussi rangés dans l\'onglet « Idées et problèmes » du tableau « Utilisateurs de Jarvis ».',
    'Tout le détail est dans le dossier « ' + DOSSIER_RACINE + ' » de ton Google Drive.');
  MailApp.sendEmail(destinataire(), 'Jarvis : résumé de la semaine', L.join('\n'));
}

/** À lancer une fois à la main : met en place les tâches automatiques (et garde le nettoyage). */
function installerTaches() {
  retirerTaches(['nettoyer', 'rangerMessages', 'alerteVersions', 'resumeHebdo']);   // (v20) les autres restent
  ScriptApp.newTrigger('nettoyer').timeBased().everyDays(1).atHour(4).create();
  ScriptApp.newTrigger('rangerMessages').timeBased().everyHours(6).create();
  ScriptApp.newTrigger('alerteVersions').timeBased().everyDays(1).atHour(9).create();
  ScriptApp.newTrigger('resumeHebdo').timeBased().onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(8).create();
  rangerMessages();
}


// Dépôt audio indépendant. Aucun fichier dans Rapports et aucune copie dans Sheets.
var AUDIO220_NOM = /^a220_([a-f0-9]{16,32})_([a-f0-9]{32})_(incomprise|contestee|redite)_([0-9]{1,4}(?:\.[0-9]{1,4}){1,3})\.wav$/;
function idAudio220(id) {
  return typeof id === 'string' && /^[a-f0-9]{16,32}$/.test(id);
}

function versionAudio220(v) {
  return typeof v === 'string' && /^[0-9]{1,4}(?:\.[0-9]{1,4}){1,3}$/.test(v) &&
    comparerVersions(v,'2.20') >= 0 && !sousVersionMin(v);
}

function priveAudio220(objet) {
  var proprietaire = objet.getOwner();
  var moi = Session.getEffectiveUser().getEmail();
  return !!moi && proprietaire && proprietaire.getEmail() === moi && !objet.isTrashed() &&
    objet.getSharingAccess() === DriveApp.Access.PRIVATE &&
    objet.getEditors().length === 0 && objet.getViewers().length === 0;
}

function serviceAudio220() {
  return typeof Drive !== 'undefined' && Drive.Files &&
    typeof Drive.Files.list === 'function' && typeof Drive.Files.create === 'function' && typeof Drive.Files.get === 'function' &&
    typeof Drive.Files.update === 'function' && typeof Drive.Files.remove === 'function';
}

function dossierAudio220(envoi) {
  var p = PropertiesService.getScriptProperties();
  if (envoi && (p.getProperty('AUDIO220_ACTIF') !== '1' || !serviceAudio220())) return null;
  var id = p.getProperty('AUDIO220_DOSSIER');
  if (!id) return null;
  var dossier = DriveApp.getFolderById(id);
  if (dossier.getName() !== 'Jarvis-Audio220' || !priveAudio220(dossier)) throw new Error('Dossier audio non privé');
  var parents = dossier.getParents();
  if (!parents.hasNext() || parents.next().getId() !== DriveApp.getRootFolder().getId() || parents.hasNext())
    throw new Error('Dossier audio déplacé');
  return dossier;
}

// Le plafond est négocié sur la réponse au rapport. Seul un envoi qui
// atteste le nouveau choix et vient de la 2.24 ou plus peut le dépasser.
function longAudio224(d) {
  return d.accord_audio224 === true && d.accord_audio === true &&
    versionAudio220(d.version) && comparerVersions(d.version,'2.24') >= 0;
}

function wavAudio220(son, secondes) {
  var maxi = (secondes === 20 ? 640044 : 320044);
  if (typeof son !== 'string' || son.length < 64 || son.length > 4*Math.ceil(maxi/3) ||
      son.length % 4 !== 0 || !/^[A-Za-z0-9+/]+={0,2}$/.test(son)) return null;
  var b;
  try { b = Utilities.base64Decode(son); } catch (ignore) { return null; }
  if (b.length < 46 || b.length > maxi || b.length % 2 || Utilities.base64Encode(b) !== son) return null;
  function u16(i) { return (b[i]&255) + (b[i+1]&255)*256; }
  function u32(i) { return u16(i) + u16(i+2)*65536; }
  function tag(i) { return String.fromCharCode(b[i],b[i+1],b[i+2],b[i+3]); }
  if (tag(0)!=='RIFF' || u32(4)!==b.length-8 || tag(8)!=='WAVE' || tag(12)!=='fmt ' ||
      u32(16)!==16 || u16(20)!==1 || u16(22)!==1 || u32(24)!==16000 ||
      u32(28)!==32000 || u16(32)!==2 || u16(34)!==16 ||
      tag(36)!=='data' || u32(40)!==b.length-44) return null;
  return b;
}

function texteAudio220(v, max) {
  return typeof v === 'string' && v.length <= 2*max && Array.from(v).length <= max;
}

// Ordre fixe pour comparer deux dépôts même si les clés JSON ont changé d'ordre.
function descriptionAudio220(d) {
  var c = d.contexte, contexte = {};
  if (!texteAudio220(d.demande,500) || !texteAudio220(d.reponse,800) || !texteAudio220(d.action,120) ||
      !c || typeof c !== 'object' || Array.isArray(c)) return null;
  var cles = Object.keys(c).sort();
  for (var i=0; i<cles.length; i++) {
    var k=cles[i];
    if (k === 'moteur' || k === 'micro') {
      if (!texteAudio220(c[k],80)) return null;
    } else if ((k !== 'bruit' && k !== 'duree') || !Number.isFinite(c[k])) return null;
    contexte[k]=c[k];
  }
  return {demande:d.demande, reponse:d.reponse, action:d.action, contexte:contexte};
}

function lireDescription220(f) {
  var d=JSON.parse(f.description), texte=descriptionAudio220(d);
  if (!texte || !texteAudio220(d.correction,500)) throw new Error('Description audio invalide');
  return {texte:texte, correction:d.correction};
}

var CHAMPS_AUDIO220 = 'id,name,parents,ownedByMe,mimeType,appProperties,trashed,shared,createdTime,size';
function marqueAudio220(f, dossier) {
  var p=f.appProperties;
  return f.id && !f.trashed && f.ownedByMe === true && f.parents && f.parents.length === 1 &&
    f.parents[0] === dossier.getId() && f.mimeType === 'audio/wav' && p &&
    p.jarvisAudio220 === '1' && (p.valide === '0' || p.valide === '1');
}

// La liste ne télécharge aucun son. Pour les quotas on évite aussi de charger les textes.
function inventaireAudio220(dossier, textes) {
  var options={q:"'"+dossier.getId()+"' in parents and trashed = false", pageSize:1000,
    fields:'nextPageToken,incompleteSearch,files('+CHAMPS_AUDIO220+(textes?',description':'')+')'};
  var liste=[], total=0, pages=Object.create(null);
  do {
    var lot=Drive.Files.list(options);
    if (lot.incompleteSearch || !Array.isArray(lot.files)) throw new Error('Liste audio incomplète');
    lot.files.forEach(function(f) {
      total++;
      if (!f.appProperties || f.appProperties.jarvisAudio220!=='1') return;
      if (!marqueAudio220(f,dossier)) throw new Error('Propriétés audio incohérentes');
      var m=AUDIO220_NOM.exec(f.name), date=Date.parse(f.createdTime);
      if (!m || !isFinite(date)) throw new Error('Métadonnées audio invalides');
      liste.push({id:f.id, nom:f.name, pc:m[1], extrait:m[2], motif:m[3], version:m[4],
                  date:date, taille:Number(f.size), valide:f.appProperties.valide==='1', description:f.description, partage:f.shared});
    });
    options.pageToken=lot.nextPageToken;
    if (pages[options.pageToken]) throw new Error('Pagination interrompue');
    pages[options.pageToken]=true;
  } while (options.pageToken);
  return {total:total, liste:liste};
}

// Relire la cible avant toute opération individuelle, y compris avant suppression.
function cibleAudio220(dossier, x) {
  var f=Drive.Files.get(x.id,{fields:CHAMPS_AUDIO220+',description'});
  if (!marqueAudio220(f,dossier) || f.id!==x.id || f.name!==x.nom || !AUDIO220_NOM.test(f.name) ||
      f.shared || !priveAudio220(DriveApp.getFileById(x.id))) throw new Error('Cible audio non vérifiable');
  return f;
}

function sonAudio220(x) {
  var f=DriveApp.getFileById(x.id);
  if (f.getSize()>640044) throw new Error('Audio trop grand');
  var son=Utilities.base64Encode(f.getBlob().getBytes());
  if (!wavAudio220(son,20)) throw new Error('Audio illisible');
  return son;
}

// Seul le plafond est partagé. Un compte garde ses propres extraits, ses accords
// et son effacement. Aucun renseignement supplémentaire ne figure dans les sons.
function quotaMachine224(id, liste, seuil) {
  var cle = PropertiesService.getScriptProperties().getProperty('ID_TABLEAU');
  if (!cle) return false; // Ancien dépôt sans tableau de correspondance.
  var feuille = SpreadsheetApp.openById(cle).getSheetByName('PC');
  if (!feuille) throw new Error('Tableau des comptes inaccessible');
  var n = feuille.getLastRow()-1;
  if (n < 1 || feuille.getLastColumn() < 13) return false;
  var ids = feuille.getRange(2,1,n,1).getValues();
  var paires = feuille.getRange(2,12,n,2).getValues();
  var machines = Object.create(null);
  if (ids.length!==n || paires.length!==n) throw new Error('Liste des comptes incomplète');
  for (var i=0; i<n; i++) {
    var envoi=numero224(ids[i][0]), machine=numero224(paires[i][0]), compte=numero224(paires[i][1]);
    if (machine && compte && (envoi===compte || envoi===machine)) {
      if (machines[envoi] && machines[envoi]!==machine) throw new Error('Correspondance ambiguë');
      machines[envoi]=machine;
    }
  }
  var cible=machines[id] || id, total=0;
  for (var j=0; j<liste.length; j++) {
    var x=liste[j];
    if (x.date>seuil && (machines[x.pc] || x.pc)===cible && ++total>=50) return true;
  }
  return false;
}

function recevoirAudio220(d) {
  if (!idAudio220(d.id)) return {ok:false,raison:'id'};
  if (d.accord_audio !== true) return {ok:false,raison:'accord'};
  if (!versionAudio220(d.version)) return {ok:false,raison:'version'};
  if (typeof d.extrait !== 'string' || !/^[a-f0-9]{32}$/.test(d.extrait)) return {ok:false,raison:'extrait'};
  if (['incomprise','contestee','redite'].indexOf(d.motif)<0) return {ok:false,raison:'motif'};
  var long = longAudio224(d);
  if (!long && Object.prototype.hasOwnProperty.call(d,'accord_audio224')) return {ok:false,raison:'accord'};
  var cles = (long ? 'accord_audio,accord_audio224,' : 'accord_audio,') +
             'action,contexte,demande,extrait,genre,id,motif,reponse,son,version';
  if (Object.keys(d).length !== (long ? 12 : 11) || Object.keys(d).sort().join(',') !== cles)
    return {ok:false,raison:'champs'};
  if (PropertiesService.getScriptProperties().getProperty('AUDIO220_ACTIF') !== '1')
    return {ok:false,raison:'indisponible'};
  var texte=descriptionAudio220(d);
  if (!texte) return {ok:false,raison:'texte'};
  var b = wavAudio220(d.son,long ? 20 : 10);
  if (!b) return {ok:false,raison:'wav'};
  var verrou = LockService.getScriptLock();
  if (!verrou.tryLock(5000)) return {ok:false,raison:'occupe'};
  try {
    var dossier = dossierAudio220(true);
    if (!dossier) return {ok:false,raison:'indisponible'};
    var nom=['a220',d.id,d.extrait,d.motif,d.version].join('_')+'.wav';
    var inventaire=inventaireAudio220(dossier,false), jour=0, pc=0, seuil=Date.now()-86400000;
    var meme=null;
    for (var i=0; i<inventaire.liste.length; i++) {
      var x=inventaire.liste[i];
      if (x.extrait===d.extrait) {
        if (meme || x.nom!==nom) return {ok:false,raison:'conflit'};
        meme=x;
      }
      if (x.date>seuil) { jour++; if (x.pc===d.id) pc++; }
    }
    if (meme) {
      var existant=lireDescription220(cibleAudio220(dossier,meme));
      if (JSON.stringify(existant.texte)!==JSON.stringify(texte) || sonAudio220(meme)!==d.son)
        return {ok:false,raison:'conflit'};
      return {ok:true,extrait:d.extrait,doublon:true};
    }
    // Une lecture des seuls numéros est utile à partir de 50 sons sur 24 h, tous PC confondus.
    if (inventaire.total>=5000 || jour>=2000 || pc>=50 ||
        (jour>=50 && quotaMachine224(d.id,inventaire.liste,seuil))) return {ok:false,raison:'quota'};
    texte.correction='';
    var description=JSON.stringify(texte);
    var cree=Drive.Files.create({name:nom,mimeType:'audio/wav',parents:[dossier.getId()],
      appProperties:{jarvisAudio220:'1',valide:'0'},description:description},
      Utilities.newBlob(b,'audio/wav',nom),{fields:'id'});
    var cible={id:cree.id,nom:nom}, relu=cibleAudio220(dossier,cible);
    if (relu.appProperties.valide!=='0' || relu.description!==description || sonAudio220(cible)!==d.son)
      return {ok:false,raison:'indisponible'};
    return {ok:true,extrait:d.extrait};
  } finally { verrou.releaseLock(); }
}

// Date en millisecondes comme le chat. Curseur exclusif stable malgré les nouveaux arrivés.
function listeAudio220(dossier,d) {
  if (d.pc!==undefined && d.pc!=='' && !idAudio220(d.pc)) return {ok:false,raison:'id'};
  var curseur=null;
  if (d.page!==undefined && d.page!=='' && d.page!==null) {
    curseur=typeof d.page==='string' && /^(\d{1,15}):([a-f0-9]{32})$/.exec(d.page);
    if (!curseur) return {ok:false,raison:'page'};
  }
  var pcs=Object.create(null), lignes=[];
  inventaireAudio220(dossier,true).liste.forEach(function(x) {
    if (x.partage) throw new Error('Partage audio inattendu');
    var p=pcs[x.pc]=pcs[x.pc] || {pc:x.pc,nombre:0,a_valider:0};
    p.nombre++;
    if (!x.valide) p.a_valider++;
    if (d.pc && d.pc!==x.pc) return;
    if (curseur && (x.date>Number(curseur[1]) || (x.date===Number(curseur[1]) && x.extrait<=curseur[2]))) return;
    lignes.push(x);
  });
  lignes.sort(function(a,b) { return b.date-a.date || (a.extrait<b.extrait?-1:a.extrait>b.extrait?1:0); });
  var extraits=lignes.slice(0,200).map(function(x) {
    var contenu=lireDescription220(x), t=contenu.texte;
    var fiche = {extrait:x.extrait,pc:x.pc,motif:x.motif,version:x.version,date:x.date,valide:x.valide,
      demande:t.demande,reponse:t.reponse,action:t.action,contexte:t.contexte,correction:contenu.correction};
    // Durée du fichier et durée de la demande sont distinctes. Pas de lecture du son ici.
    if (d.durees === true && x.taille>=46 && x.taille<=640044 && x.taille%2===0)
      fiche.duree_son=(x.taille-44)/32000;
    return fiche;
  });
  return {ok:true,pcs:Object.keys(pcs).sort().map(function(k){return pcs[k];}),extraits:extraits,
          suite:lignes.length>200 ? lignes[199].date+':'+lignes[199].extrait : ''};
}

function supprimerAudio220(dossier,x) {
  // Un échec de lecture n'est pas une preuve de disparition.
  Drive.Files.remove(x.id);
  var options={q:"'"+dossier.getId()+"' in parents and name = '"+x.nom+"'",
               fields:'nextPageToken,incompleteSearch,files(id)',pageSize:1000};
  var lot=Drive.Files.list(options);
  if (lot.incompleteSearch || lot.nextPageToken || !Array.isArray(lot.files) ||
      lot.files.some(function(f){return f.id===x.id;})) throw new Error('Suppression non confirmée');
}

function adminAudio220(d) {
  // Appel uniquement depuis chatAdmin, après vérification de la clé existante.
  if (typeof d.genre!=='string' || !/^admin_audio_(liste|son|valider|effacer)$/.test(d.genre)) return {ok:false,raison:'genre'};
  if (d.genre!=='admin_audio_liste' && (typeof d.extrait!=='string' || !/^[a-f0-9]{32}$/.test(d.extrait)))
    return {ok:false,raison:'extrait'};
  if (d.genre==='admin_audio_valider' && d.correction!==undefined && !texteAudio220(d.correction,500))
    return {ok:false,raison:'texte'};
  var verrou=LockService.getScriptLock();
  if (!verrou.tryLock(5000)) return {ok:false,raison:'occupe'};
  try {
    var dossier=dossierAudio220(false);
    if (!dossier || !serviceAudio220()) return {ok:false,raison:'indisponible'};
    if (d.genre==='admin_audio_liste') return listeAudio220(dossier,d);
    var trouves=inventaireAudio220(dossier,false).liste.filter(function(x){return x.extrait===d.extrait;});
    if (trouves.length!==1) return {ok:false,raison:trouves.length?'conflit':'introuvable'};
    var x=trouves[0], f=cibleAudio220(dossier,x);
    if (d.genre==='admin_audio_son') return {ok:true,extrait:x.extrait,son:sonAudio220(x)};
    if (d.genre==='admin_audio_effacer') {
      supprimerAudio220(dossier,x);
    } else {
      var contenu=lireDescription220(f), t=contenu.texte;
      t.correction=d.correction===undefined ? contenu.correction : d.correction;
      var description=JSON.stringify(t);
      Drive.Files.update({description:description,appProperties:{jarvisAudio220:'1',valide:'1'}},
                         x.id,null,{fields:'id'});
      var apres=cibleAudio220(dossier,x);
      if (apres.appProperties.valide!=='1' || apres.description!==description) return {ok:false,raison:'indisponible'};
    }
    return {ok:true,extrait:x.extrait};
  } finally { verrou.releaseLock(); }
}

// Même suspendu, le dépôt assure les retraits. Inventorier avant de supprimer
// pour ne pas déplacer les éléments d'une page Drive à l'autre pendant la lecture.
function retirerAudio220(pc) {
  var p=PropertiesService.getScriptProperties();
  if (!p.getProperty('AUDIO220_DOSSIER')) {
    if (p.getProperty('AUDIO220_ACTIF')==='1') throw new Error('Dossier audio absent');
    return 0;
  }
  var dossier=dossierAudio220(false);
  if (!dossier || !serviceAudio220()) throw new Error('Service audio absent');
  var seuil=Date.now()-7*86400000, n=0, erreurs=0, verrou=LockService.getScriptLock();
  var liste=inventaireAudio220(dossier,false).liste;
  liste.forEach(function(x) {
    if (pc===null ? x.valide || x.date>seuil : x.pc!==pc) return;
    try {
      verrou.waitLock(20000);
      try {
        var f=cibleAudio220(dossier,x);
        if (pc===null && (f.appProperties.valide!=='0' || !(Date.parse(f.createdTime)<=seuil))) return;
        supprimerAudio220(dossier,x);
        n++;
      } finally { verrou.releaseLock(); }
    } catch (ignore) { erreurs++; }
  });
  if (erreurs) throw new Error('Effacement audio incomplet');
  return n;
}

