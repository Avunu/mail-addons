# Cloudflare Email Transport

Send and receive Odoo email through Cloudflare, with no SMTP or IMAP provider in the
loop. Outbound mail goes from `ir.mail_server` to **Cloudflare Email Sending**, by way
of the **Cloudflare email relay** (the
[`@avunu/email-relay-worker`](https://github.com/Avunu/email-relay-worker) Worker,
deployed per fleet) or straight to the REST API; inbound mail arrives from the relay
over a signed HTTPS webhook. One secret, shared with the relay, signs both directions.
Inbound mail is fed to `mail.thread.message_process()` — the same path IMAP polling and
`odoo-mailgate.py` use, so aliases, reply threading, bounces and the Incoming Mail
Server options all behave as they do today.

## What it does

**Outbound.** An outgoing mail server with authentication _Cloudflare Email Sending_
holds the relay's address, or an account id and an API token, instead of a host and a
password. Through the relay, each message is signed with the webhook secret of the
incoming server below, and the database holds no Cloudflare credential. When Odoo sends,
the message it built is turned into one REST call: `From`/`To`/`Cc` from the headers,
`Bcc` from the envelope, text and HTML bodies, attachments (inline ones by
`Content-ID`), `Reply-To`, and the headers Cloudflare allows (`In-Reply-To`,
`References`, `List-*`, `Precedence`, `X-*`, …). Odoo keeps its own `Message-Id` — the
value `mail.message` stores and matches replies against — and adds it to `References`,
because Cloudflare assigns a `Message-ID` of its own; replying clients propagate
`References`, so replies still thread. Rate limits and transient errors are retried
briefly; an invalid token or secret fails the rest of the batch fast; recipients
Cloudflare bounces or suppresses outright put the mail in the _Exception_ state with the
reason. `Test Connection` verifies the token, or the secret with the relay. Everything
else in the sending path (`mail.mail` queue, failure handling, `From` rewriting when the
sender is not on your domain) is stock Odoo — only `connect()` is overridden.

**Inbound.** An incoming mail server of type _Cloudflare Email Worker_ has no host or
login; it carries a **webhook key** (part of the URL) and a **signing secret**, both
generated when the record is created, and shows the exact Worker configuration in its
_Configuration_ tab. The Worker stores each routed message, then `POST`s the raw RFC
5322 bytes to `/mail_cloudflare/inbound/<key>` with an HMAC signature and the SMTP
envelope. Odoo verifies the signature and timestamp, prepends
`Delivered-To`/`Return-Path` from the envelope when the message lacks them (that is how
Bcc'd aliases and bounces are recognised), and runs `message_process()` with the
server's fallback model and attachment options. Duplicates are ignored by `Message-Id`,
so a retried push is harmless. Nothing is polled: the standard fetchmail cron stays off
unless an IMAP/POP server exists too.

## Setup

### 1. Cloudflare

- **Email Sending** (Workers Paid plan): _Compute → Email Service → Email Sending →
  Onboard Domain_ for every domain you send from (Cloudflare adds the bounce
  MX/SPF/DKIM/DMARC records). Sending through the relay needs nothing more here. To call
  the API from Odoo instead, create an account-owned API token (_Manage Account →
  Account API Tokens_) with the **Email Sending: Edit** permission and note the account
  id. A personal API token (_My Profile → API Tokens_) with the same permission also
  works.
- **Email Routing** (free): enable it on the zone, then route the addresses Odoo should
  receive (or the catch-all) to the deployed Worker with _Send to a Worker_. See the
  Worker README for the deployment itself.

### 2. Outgoing mail server

Through the relay, create the incoming mail server (step 3) first: it holds the secret.

_Settings → Technical → Outgoing Mail Servers → New_:

| Field                             | Value                                                                                                                                                                            |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Authenticate with                 | Cloudflare Email Sending                                                                                                                                                         |
| Relay Send URL                    | `https://<relay host>/send/<tenant slug>`, for a relay with sending turned on. Leave empty to call the API with a token                                                          |
| Relay Incoming Server             | the incoming mail server of step 3, whose **Webhook Secret** signs what is sent (filled in when there is only one)                                                               |
| Cloudflare Account ID / API Token | only without a Relay Send URL: from step 1                                                                                                                                       |
| FROM Filtering                    | the onboarded domain (`example.com`) — required: Cloudflare only sends from onboarded domains, and this is what makes Odoo rewrite a foreign `From` to the notifications address |
| Maximum Email Size                | 5 MB (set automatically; Cloudflare's limit for the whole message)                                                                                                               |

Click _Test Connection_. Also make sure the company's alias domain (_Settings → General
→ Discuss → Alias Domain_) is the domain routed in step 1, so `catchall@`, `bounce@` and
`notifications@` exist on it.

#### Neutralized copies

`odoo neutralize` (a pull request's preview, a restore with `--neutralize`) switches
every outgoing mail server off and clears its credentials, so a copy of production
cannot email anyone, including the sign-in codes of two-factor authentication. Tick
**Send When Neutralized** on a Cloudflare server to keep that one on, with its token, in
the copy (the module's `data/neutralize.sql`; a server production had archived is
switched on too). Every other Cloudflare server loses its token or its relay address,
and every incoming server loses its webhook secret unless a marked server signs with it.

On a neutralized copy a marked server sends only to internal users' addresses and drops
every other recipient; a mail left with none fails with that reason. This guard matters:
Odoo sends a mail whose sender no server matches as the notifications address, through
the server of that domain, which with the setup above is the Cloudflare server.

### 3. Incoming mail server

_Settings → Technical → Incoming Mail Servers → New_, type **Cloudflare Email Worker**,
optionally a _Create a New Record_ fallback model, then _Test & Confirm_. The form shows
the **Webhook URL** (derived from `web.base.url`, which must be `https://` — plain
`http://` is accepted only on `localhost` for `wrangler dev`) and the **Webhook
Secret**; hand them to the relay fleet's onboarding as the tenant's `inboundUrl` and
`secret`, and route the alias domain's addresses to the relay Worker in Cloudflare's
Email Routing. _Regenerate Secret_ rotates the secret only (the URL stays), so only the
tenant's relay secret needs updating afterwards. Until it is, mail sent through the
relay fails with `HTTP 401` as well.

### The webhook contract

`POST /mail_cloudflare/inbound/<key>`, body `message/rfc822`, headers:

| Header                                | Meaning                                                                                   |
| ------------------------------------- | ----------------------------------------------------------------------------------------- |
| `X-Email-Relay-Id`                    | the relay's queue id (echoed back)                                                        |
| `X-Email-Relay-Tenant`                | the tenant slug the relay routed by (logged)                                              |
| `X-Email-Relay-Timestamp`             | Unix seconds; rejected outside ± 300 s                                                    |
| `X-Email-Relay-Signature`             | `v1=` + hex `HMAC-SHA256(secret, "<timestamp>." + body)`                                  |
| `X-Email-Relay-Envelope-From` / `-To` | the SMTP envelope; written into the message as `Return-Path` / `Delivered-To` when absent |

| Response                                         | Meaning                                                             | Relay reaction        |
| ------------------------------------------------ | ------------------------------------------------------------------- | --------------------- |
| `200 {"ok": true, "remote_ref": "<id>" or null}` | processed (`null`: duplicate, bounce or loop, deliberately ignored) | delivered             |
| `401`                                            | bad or missing signature, stale timestamp                           | parked as rejected    |
| `404`                                            | unknown key, server not confirmed or archived                       | parked as rejected    |
| `422`                                            | no route: no alias matched and no fallback model                    | parked as rejected    |
| `500`                                            | anything else                                                       | retried with back-off |

The route is `auth="none"`; it never creates a session and never reveals why a signature
failed. On a multi-database host it needs `dbfilter`/`db_name` to resolve the database —
a `?db=` redirect would lose the POST body.

## Limitations

- Asynchronous bounces never reach Odoo's `bounce@` alias: `Return-Path` is a
  Cloudflare-controlled header and bounces go to Cloudflare's own `cf-bounce` subdomain.
  Only the recipients Cloudflare rejects synchronously (`permanent_bounces`,
  `suppressed_recipients`) are surfaced, as a failed mail. Through the relay, Cloudflare
  does not report them per recipient: a suppressed recipient fails the whole message,
  or, with _Drop suppressed recipients_ on in Cloudflare, is dropped without notice.
- Cloudflare rewrites `Message-ID`. Reply matching relies on the replying client
  propagating `References` (RFC 5322 §3.6.4), which every mainstream client does.
- The whole message must fit Cloudflare's 5 MiB limit. Attachments owned by the business
  record are linked instead of embedded above `Maximum Email Size` (stock Odoo);
  attachments added in the composer are always embedded, and a message that still
  exceeds the limit fails with a clear reason before any request is made.
- A mail forced onto a Cloudflare server (`mail_server_id`) whose `From` is not on the
  onboarded domain is sent as is and refused by Cloudflare — stock Odoo only rewrites
  `From` when the server is chosen through `FROM Filtering`.
- Messages without a `Message-Id` cannot be deduplicated on retry.
- Uninstalling the module resets Cloudflare-typed servers to the default type with no
  host — archive them first.
- Zero-code alternative for sending only: a stock SMTP server at
  `smtp.mx.cloudflare.net:465` (SSL/TLS, user `api_token`, password = the token). No
  per-recipient result, and whether `Message-ID` survives is unverified.

## Tests

In an odoo-nix dev shell, with the dev mail catcher off — it is server-wide and would
otherwise swallow every send the tests make:

```sh
ODOO_MAILCATCH_ENABLED=0 python odoo/odoo-bin -c odoo.conf -d mc_test \
  -i mail_cloudflare --test-enable --test-tags /mail_cloudflare --stop-after-init
```

The test harness (`tests/common.py`) never opens a connection: `MockCloudflareCase`
scripts the REST responses and captures every request, and the controller tests sign
real HTTP requests against the running test server.

## Related

- [`Avunu/email-relay-worker`](https://github.com/Avunu/email-relay-worker) — the Worker
  this module sends through and receives from, and the full wire contract.
- [Cloudflare Email Service docs](https://developers.cloudflare.com/email-service/) —
  sending API, header allow-list, limits, Email Routing.
