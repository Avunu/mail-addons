-- base's neutralize.sql, run before this one, switched every outgoing mail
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
 WHERE NOT active
    OR smtp_authentication IS DISTINCT FROM 'cloudflare';

-- A server that sends through the email relay has no token: it signs with the
-- webhook secret of its incoming server. Cut both halves for every server that
-- does not stay on. The relay's address goes the way of the token, guarded by a
-- check for its column, which a copy not yet upgraded lacks.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
          FROM information_schema.columns
         WHERE table_schema = current_schema()
           AND table_name = 'ir_mail_server'
           AND column_name = 'cloudflare_relay_url'
    ) THEN
        UPDATE ir_mail_server
           SET cloudflare_relay_url = NULL
         WHERE NOT active
            OR smtp_authentication IS DISTINCT FROM 'cloudflare';
    END IF;
END $$;

-- The secret stays only where a server left on above signs with it. mail's own
-- neutralization switched the incoming servers off, so nothing else uses it.
UPDATE fetchmail_server
   SET cloudflare_webhook_secret = NULL
 WHERE NOT EXISTS (
    SELECT 1
      FROM ir_mail_server
     WHERE active
       AND smtp_authentication = 'cloudflare'
       AND to_jsonb(ir_mail_server) ->> 'cloudflare_relay_url' IS NOT NULL
       AND (to_jsonb(ir_mail_server) ->> 'cloudflare_relay_server_id')::integer
           = fetchmail_server.id
 );
