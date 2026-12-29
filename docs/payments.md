# Paiements Premium avec LabPay

## Configuration

Copiez `.env.example` vers `.env` et renseignez les valeurs dans cet environnement
local. Définissez également un `DJANGO_SECRET_KEY` aléatoire pour chaque
environnement ; le démarrage en production est refusé sans cette clé. `.env` est
ignoré par Git. Ne mettez jamais de clé API dans le code, les journaux ou le navigateur.

Le mode par défaut est `test` et exige une clé LabPay commençant par `test_`.
Les paiements réels exigent explicitement `LABPAY_MODE=live`,
`PAYMENTS_LIVE_ENABLED=True`, un token réel et `DJANGO_DEBUG=False`. Pour tester les
notifications, `LABPAY_CALLBACK_BASE_URL` doit être une origine HTTPS publique
(un tunnel HTTPS convient en développement). Les notifications sont refusées
si leur signature HMAC n'est pas valide ou si le secret n'est pas configuré.

LabPay ne renvoie le secret de signature (`whsec_…`) que sur
`GET /V2/account` avec un token réel. Récupérez ce secret dans l'espace marchand
et stockez-le dans `LABPAY_WEBHOOK_SECRET`; le token de test reste utilisé pour
les dépôts sandbox. Pendant une rotation, placez l'ancien secret dans
`LABPAY_WEBHOOK_SECRET_PREVIOUS`, puis retirez-le après la période de rotation
documentée de 24 heures.

Le projet conserve SQLite pour le développement local si `POSTGRES_DB` est vide.
Renseignez `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`
et `POSTGRES_PORT` pour utiliser PostgreSQL.

## Offres et abonnements

Une offre « Premium 30 jours » est créée par migration avec un prix vide : les
achats restent désactivés jusqu'à ce qu'un administrateur renseigne son prix et
son état dans **Administration → Offres Premium**. Les administrateurs peuvent
ajouter d'autres offres et durées.

Les offres sont des périodes prépayées sans renouvellement automatique.
L'utilisateur peut renouveler manuellement en choisissant une offre.

Les prix et la durée sont configurés dans l'admin. La devise d'une offre peut
être CDF ou USD, selon les devises annoncées par LabPay pour la RDC.

Un paiement ne donne pas accès aux PDF à la seule réponse de création ou après
une redirection. L'accès est activé seulement après un statut `completed`
confirmé par un webhook signé ou une lecture de statut authentifiée auprès de
LabPay. Un paiement échoué n'active aucun abonnement. Un remboursement intégral
révoque l'abonnement correspondant.

Les dépôts LabPay n'ont pas d'opération d'annulation documentée ; LabPay rapporte
les refus et annulations opérateur comme `failed`. L'état interne `cancelled`
est conservé pour les transitions locales futures, mais n'est pas déduit d'un
message ou d'un statut non documenté du fournisseur.

## Opérateurs RDC vérifiés

La documentation actuelle et `GET /V2/providers?operation=deposit&country=COD`
listent Airtel Money (`AIRTEL_COD`), Orange Money (`ORANGE_COD`) et Vodacom
M-Pesa (`VODACOM_MPESA_COD`). Africell Money n'est pas listé pour la RDC ; il
n'est donc pas proposé. La liste affichée est chargée auprès de l'API et filtrée
selon l'offre/devise.

La page de paiement ne demande jamais le PIN Mobile Money. Seuls les quatre
derniers chiffres du numéro soumis sont conservés localement.

## Vérification du sandbox

Les numéros de test publiés par LabPay comprennent :

- M-Pesa : `243813456789` (réussite), `243813456019` (limite), `243813456029`
  (numéro inconnu), `243813456039` (non approuvé), `243813456049` (solde
  insuffisant).
- Airtel Money : `243973456789` (réussite), `243973456069` (échec).
- Orange Money : `243893456789` (réussite), `243893456029` (numéro inconnu),
  `243893456039` (non approuvé), `243893456049` (solde insuffisant).
- Un numéro se terminant par `129` reste en attente pour tester la réconciliation.

Le statut en attente peut être synchronisé depuis LabPay avec
`POST /V2/payments/{id}/sync`. Les références générées par l'application sont
uniques et réutilisées pour éviter les doubles paiements après un délai réseau.

## Contrat API officiel utilisé

- [Documentation LabPay API V2](https://docs.pay.labyrinthe-rdc.com)
- [Authentification](https://docs.pay.labyrinthe-rdc.com/v2/authentification)
- [Encaissement](https://docs.pay.labyrinthe-rdc.com/v2/encaissement)
- [Suivi et synchronisation](https://docs.pay.labyrinthe-rdc.com/v2/suivi)
- [Webhooks et signature](https://docs.pay.labyrinthe-rdc.com/v2/webhooks)
- [Remboursements](https://docs.pay.labyrinthe-rdc.com/v2/remboursement)
- [Mode test](https://docs.pay.labyrinthe-rdc.com/v2/mode-test)
- [Pays et opérateurs](https://docs.pay.labyrinthe-rdc.com/pays)
