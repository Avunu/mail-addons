-- base's neutralize.sql, run just before this one, switched every outgoing mail
-- server off. Switch back on the Cloudflare servers marked to keep sending, so a
-- neutralized copy (a pull request's preview) can still email sign-in codes from
-- their FROM Filtering domain. Every other server, and every other domain, stays
-- with base's dummy server, which sends nowhere.
UPDATE ir_mail_server
   SET active = true
 WHERE smtp_authentication = 'cloudflare'
   AND cloudflare_keep_on_neutralize;
