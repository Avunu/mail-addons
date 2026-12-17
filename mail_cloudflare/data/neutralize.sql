-- base's neutralize.sql, run just before this one, switched every outgoing mail
-- server off. Switch back on the Cloudflare servers marked "Send When
-- Neutralized", so staff can still get sign-in codes on a neutralized copy (a
-- pull request's preview); on such a copy they send only to internal users
-- (ir_mail_server.py, _cloudflare_neutralized_recipients). Clear the token of
-- every other server, as base clears SMTP passwords.
--
-- The flag is read through to_jsonb so that this also runs on a copy whose
-- schema predates it: a preview neutralizes production's copy before upgrading
-- it. There, no server is marked.
UPDATE ir_mail_server
   SET active = true
 WHERE smtp_authentication = 'cloudflare'
   AND (to_jsonb(ir_mail_server) ->> 'cloudflare_send_when_neutralized')::boolean;

UPDATE ir_mail_server
   SET cloudflare_api_token = NULL
 WHERE (to_jsonb(ir_mail_server) ->> 'cloudflare_send_when_neutralized')::boolean
       IS NOT TRUE;
