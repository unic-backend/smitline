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

La voix française est provisoire ; elle n'est pas un clone de voix. Utiliser uniquement une voix personnalisée autorisée et prise en charge par le fournisseur vocal. Le message d'accueil reste bref et identifie l'assistant, sans annonce séparée : « Bonjour, vous êtes avec UniC Plaquiste, comment puis-je vous aider ? Je suis son assistant IA. »

Le profil d'exemple se trouve dans [examples/unic-plaquiste-profile.json](../examples/unic-plaquiste-profile.json). Vérifier son contenu, puis appliquer les champs dans le profil de l'installation avec l'outil `update_profile` ou `PATCH /v1/profile` (voir [Calls](calls.md)). Ne pas copier les données privées des clients ni les clés dans ce fichier.

Le mode professionnel n'autorise aucun devis ferme ni prise de rendez-vous définitive. Il qualifie la demande et prépare un message pour le responsable.

## Appels sortants

Pour une demande d'appel à un client ou fournisseur, préciser `language: fr` dans le brief (ou `fr-SN`) et définir l'objectif. Le modèle adapte le motif réel de l'appel à l'interlocuteur. Exemple : « Bonjour, comment allez-vous ? J'espère que vous allez bien. Je vous appelle de la part de UniC Plaquiste au sujet de votre projet. Je suis son assistant IA. » Il conserve le vouvoiement professionnel, sauf si le contexte appelle une autre forme de politesse. Une annonce d'enregistrement reste nécessaire lorsque l'enregistrement est activé.

## Contrôle des appels depuis la console

La page locale `/calls` contient un formulaire pour démarrer un appel sortant français, avec un numéro international, un objectif, une durée maximale et une confirmation que le destinataire attend l'appel ou y a consenti. Les règles de téléphonie du daemon continuent de s'appliquer. Pendant une conversation, le formulaire de consigne transmet une instruction ou une note de contexte et indique si elle est arrivée à la voix. Le bouton de transfert existant permet de faire sonner le téléphone du propriétaire, puis de parler directement.

La console demeure accessible uniquement en boucle locale. Ne pas publier ce port sur Internet : une interface distante authentifiée, avec contrôle d'accès et HTTPS, est encore nécessaire pour un accès depuis Android hors du serveur.

## Avant une mise en service

- Vérifier les comptes OpenAI et Twilio/SignalWire ainsi que la possibilité de recevoir des appels au Sénégal ou via renvoi d'appel.
- Tester la réception, la compréhension du français et le transfert vers le propriétaire sur un numéro de test.
- Prévoir une interface mobile authentifiée avec arrêt de la réception et transfert au propriétaire.
- Ne pas exposer publiquement le daemon ou les historiques ; limiter l'accès à son propriétaire.
- Valider le coût et les règles de l'opérateur avant tout renvoi ou activation réelle.

Le projet n'est pas encore déployé et aucun appel réel n'est lancé par cette modification.
