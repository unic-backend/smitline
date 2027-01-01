# UniC IA Téléphone — réception professionnelle

Cette adaptation utilise Smitline pour recevoir les appels professionnels, répondre à partir du profil validé et qualifier les demandes. Aucune clé ni donnée client ne doit être publiée dans ce dépôt.

## Configuration de test

Dans le fichier local `.env` :

```dotenv
SMITLINE_OWNER_NAME=UniC Plaquiste
SMITLINE_INBOUND_LANGUAGE=fr
SMITLINE_INBOUND_BUSINESS=1
SMITLINE_VOICE=brise
# Activer seulement une fois le fournisseur téléphonique configuré :
# SMITLINE_ACCEPT_INBOUND=1
```

La voix française est provisoire ; elle n'est pas un clone de voix. Utiliser uniquement une voix personnalisée autorisée et prise en charge par le fournisseur vocal. Le message d'accueil est conservé mot pour mot : « Bonjour, vous êtes avec UniC Plaquiste, Comment puis-je vous aider ? » La mention distincte « Cet appel est automatisé. » précède cet accueil et n'est dite qu'une fois.

Le profil d'exemple se trouve dans [examples/unic-plaquiste-profile.json](../examples/unic-plaquiste-profile.json). Vérifier son contenu, puis appliquer les champs dans le profil de l'installation avec l'outil `update_profile` ou `PATCH /v1/profile` (voir [Calls](calls.md)). Ne pas copier les données privées des clients ni les clés dans ce fichier.

Le mode professionnel n'autorise aucun devis ferme ni prise de rendez-vous définitive. Il qualifie la demande et prépare un message pour le responsable.

## Appels sortants

Pour une demande d'appel à un client ou fournisseur, préciser `language: fr` dans le brief (ou `fr-SN`) et définir l'objectif. Le modèle adapte le motif réel de l'appel à l'interlocuteur. Exemple : « Bonjour, comment allez-vous ? J'espère que vous allez bien. Je vous appelle de la part de UniC Plaquiste au sujet de votre projet. Cet appel est automatisé. » Cette identification courte est intégrée à l’accueil et n’est pas répétée si elle a été entendue. L’assistant répond honnêtement si on lui demande s’il s’agit d’une IA. Il conserve le vouvoiement professionnel, sauf si le contexte appelle une autre forme de politesse. Une annonce d'enregistrement reste nécessaire lorsque l'enregistrement est activé.

## Contrôle des appels depuis la console

La page locale `/calls` contient un formulaire pour démarrer un appel sortant français, avec un numéro international, un objectif, une durée maximale et une confirmation que le destinataire attend l'appel ou y a consenti. Les règles de téléphonie du daemon continuent de s'appliquer. Pendant une conversation, le formulaire de consigne transmet une instruction ou une note de contexte et indique si elle est arrivée à la voix. Le bouton de transfert existant permet de faire sonner le téléphone du propriétaire, puis de parler directement.

La console originale demeure accessible uniquement en boucle locale. L'interface mobile distincte \`/mobile/\` ne publie que les commandes téléphoniques sélectionnées, protégées par une clé propriétaire aléatoire, une origine HTTPS exacte et sans stockage navigateur de la clé. Le daemon et ses API restent en boucle locale. Par défaut, l'interface distante est désactivée. Derrière un proxy HTTPS de confiance, configurer \`SMITLINE_GATEWAY_HOST=0.0.0.0\`, \`SMITLINE_PUBLIC_URL\`, \`SMITLINE_MOBILE_ORIGIN\` (origine sans chemin) et générer \`SMITLINE_MOBILE_TOKEN\` avec \`python -c 'import secrets; print(secrets.token_urlsafe(32))'\`. Ne publier que le port de la passerelle (8766 par défaut), jamais 8765 ou 8095.

## Carte SIM Orange Sénégal (sans deuxième numéro)

Pour l'installation UniC qui doit conserver son numéro mobile actuel, sélectionner :

```dotenv
SMITLINE_PHONE_TRANSPORT=android-sim
SMITLINE_ACCEPT_INBOUND=0
```

Ne pas acheter de numéro Twilio/SignalWire et ne pas configurer un renvoi d'appel. Ce mode désactive les nouveaux appels téléphoniques cloud. La page mobile ouvre le composeur Android avec un numéro sénégalais normalisé (9 chiffres, +221 ou 00221). Sur Samsung, choisir Orange comme SIM préférée des appels ou la sélectionner dans le composeur, puis confirmer manuellement. Le numéro de destination n'est pas envoyé au serveur dans ce mode. Le téléphone continue de recevoir ses appels normalement ; aucun accès automatique au son, décrochage par IA ou transfert de la SIM n'est fourni. Aucun test sur le téléphone réel n'a encore été réalisé.

Android ne fournit pas aux applications ordinaires une interface d'accès bidirectionnel au flux audio des appels mobiles. Le rôle de téléphone par défaut ne donne pas ce privilège. Références : [Android InCallService](https://developer.android.com/reference/android/telecom/InCallService) et [partage de l'entrée audio](https://developer.android.com/media/platform/sharing-audio-input).

Piste opérateur : [Orange Voice as a Service](https://developer.orange.com/apis/voice-as-a-service/) annonce la couverture locale notamment au Sénégal. Sa disponibilité ne confirme pas que le numéro d'une SIM existante puisse être associé à l'API, ni que l'API fournisse un flux audio temps réel bidirectionnel. Avant de développer un adaptateur, demander par [le formulaire Orange](https://developer.orange.com/interest-for-voice-api/) :
- Association du MSISDN mobile actuel sans nouvel achat ni portage, conservation du service SIM et de l'identifiant sortant autorisé ;
- Appels entrants et sortants, prise en charge en temps réel via SIP/RTP ou WebSocket audio bidirectionnel, reprise sur le téléphone ;
- Documentation technique, accès de test, authentification, tarifs, autorisations et modalités contractuelles.

Aucun adaptateur Orange fictif ni identifiant SIM n'est enregistré. L'intégration IA autonome reste bloquée tant que l'opérateur ne confirme pas ces capacités.

## Avant une mise en service

- Pour une installation cloud uniquement, vérifier les comptes OpenAI et Twilio/SignalWire. Pour UniC avec SIM Orange existante, attendre la confirmation opérateur ci-dessus.
- Tester la réception, la compréhension du français et le transfert vers le propriétaire sur un numéro de test.
- Prévoir une interface mobile authentifiée avec arrêt de la réception et transfert au propriétaire.
- Ne pas exposer publiquement le daemon ou les historiques ; limiter l'accès à son propriétaire.
- Valider le coût et les règles de l'opérateur avant tout renvoi ou activation réelle.

Le projet n'est pas encore déployé et aucun appel réel n'est lancé par cette modification.

## Fournisseur et fiche d'entreprise

Twilio et SignalWire restent supportés en mode relay. Choisir un compte et configurer ses identifiants dans les variables d'environnement privées. Commencer avec les destinations autorisées `SMITLINE_ALLOWED_CALLING_CODES=221`, la réception désactivée et le numéro du propriétaire configuré pour les transferts. Un numéro local +221 n'est pas actuellement confirmé chez ces fournisseurs ; vérifier les permissions géographiques, le numéro acheté, l'identifiant sortant autorisé et les tarifs avant activation. La carte mobile affiche uniquement si les champs présents sont configurés, pas leur contenu ni une preuve de connexion.

La fiche publique est lue depuis `https://unic-plaquiste-ia.onrender.com/api/public/phone-profile` (serveur UniC IA). L'aperçu doit être confirmé avant synchronisation ; seul le bloc des informations publiques est remplacé, sans accès aux devis, factures, clients ou secrets. Aucun appel réel ni achat de numéro n'est effectué par ce code.
