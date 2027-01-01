---
title: "Avunu mail addons"
description:
  "Email and SMS transports for Odoo: email sent and received through Cloudflare with no
  SMTP or IMAP provider in the loop, and two-way SMS through Twilio, one Discuss thread
  per contact."
---

Email and SMS transports for Odoo: email sent and received through Cloudflare with no
SMTP or IMAP provider in the loop, and two-way SMS through Twilio, one Discuss thread
per contact. They are Odoo 18.0 modules built and maintained by
[Avunu LLC](https://avunu.net) for our own client work and published for anyone to use.
The repository is named after [OCA/mail](https://github.com/OCA/mail), where OCA keeps
the `mail_gateway` framework from 19.0; on 18.0 that framework, which the Twilio modules
build on, is in [OCA/social](https://github.com/OCA/social).

<!-- odoo-nix:begin addons -->

<!-- prettier-ignore-start -->

## Addons

### [Cloudflare Email Transport](mail_cloudflare.md)

`mail_cloudflare`

Send and receive Odoo email through Cloudflare, with no SMTP or IMAP provider in the
loop. Outbound mail goes from `ir.mail_server` to **Cloudflare Email Sending**, by way
of the **Cloudflare email relay** (the
[`@avunu/email-relay-worker`](https://github.com/Avunu/email-relay-worker) Worker,
deployed per fleet) or straight to the REST API; inbound mail arrives from the relay
over a signed HTTPS webhook. One secret, shared with the relay, signs both directions.
Inbound mail is fed to `mail.thread.message_process()` — the same path IMAP polling and
`odoo-mailgate.py` use, so aliases, reply threading, bounces and the Incoming Mail
Server options all behave as they do today.

### [Mail Twilio Gateway](mail_gateway_twilio.md)

`mail_gateway_twilio`

Two-way **SMS/MMS** for Odoo 18 via [Twilio](https://www.twilio.com), built on the OCA
[`mail_gateway`](https://github.com/OCA/social) framework. Inbound messages land as a
conversation in **Discuss** (one thread per contact); replying in that thread sends an
SMS back. Delivery status is tracked, and inbound picture/media messages (MMS) arrive as
attachments.

### [Twilio Gateway - SMS Mirror](mail_gateway_twilio_sms_mirror.md)

`mail_gateway_twilio_sms_mirror`

Bridges Odoo's core SMS pipeline into `mail_gateway_twilio` threads. Every outbound
**core-notification SMS** and **SMS Marketing** message is mirrored into the recipient's
per-contact Twilio gateway channel, so the customer's inbound replies (captured by the
gateway webhook) thread together with the message they are answering — one unified
history in Discuss.

<!-- prettier-ignore-end -->

<!-- odoo-nix:end addons -->

## Branches

`18.0` is the default branch and the one pull requests go to. Its code targets Odoo
18.0, the series named in `.odoo-series`. `18.0-release` moves only when a release is
made, and is the branch to install or pin. When a newer Odoo series is maintained, it
gets its own pair of branches (`19.0` and `19.0-release`, …).

## Install

Requires Odoo 18.0 and a PostgreSQL database. Pick the module or modules you want; each
pulls in the modules it depends on (see below), and those must be on your `addons_path`
first.

With a plain Odoo checkout, clone this repository on its `18.0-release` branch and add
it to the addons path:

```sh
git clone --branch 18.0-release https://github.com/Avunu/mail-addons.git
odoo-bin --addons-path=odoo/addons,/path/to/mail-addons,<your other addons paths> \
  -d <database> -i <module> --stop-after-init
```

With [odoo-nix](https://github.com/Avunu/odoo-nix), add the repository from the dev
shell. `odoo module add` accepts an `owner/repo` and a branch, adds it as a submodule,
and the addons path is regenerated from the folders present (run `direnv reload`
afterwards):

```sh
odoo module add Avunu/mail-addons 18.0-release
```

OCA dependencies can be added by module name, which also adds the OCA repository that
holds them: `odoo module add mail_gateway` for the Twilio modules.

## Dependencies

Each module's `__manifest__.py` is the source of truth. Besides Odoo core modules
(`mail`, `phone_validation`, `sms`), the modules depend on the following. The OCA
repository listed is the 18.0 branch; clone it if your chosen modules need it, along
with whatever its modules need in turn (their own manifests list it).

| Module                           | Needs from OCA or others                                     | Python packages |
| -------------------------------- | ------------------------------------------------------------ | --------------- |
| `mail_cloudflare`                | none beyond core                                             | none            |
| `mail_gateway_twilio`            | `mail_gateway` ([OCA/social](https://github.com/OCA/social)) | none            |
| `mail_gateway_twilio_sms_mirror` | `mail_gateway_twilio` (this repository)                      | none            |

`mass_mailing_sms` (SMS Marketing) is a soft dependency of
`mail_gateway_twilio_sms_mirror`: its messages are mirrored when it is installed, and it
is not required.

## Development

The repository carries its own development environment, built by
[odoo-nix](https://github.com/Avunu/odoo-nix) in addons mode. OCB and the repositories
these modules depend on are flake inputs pinned in `flake.lock`, and the Python
environment is locked in `nix/`. You need Nix with flakes, and optionally direnv.

```sh
git clone https://github.com/Avunu/mail-addons.git && cd mail-addons
direnv allow                  # or: nix develop --no-pure-eval
devenv up                     # PostgreSQL, Odoo and Mailpit
odoo db provision             # a database with every module here installed
odoo test mail_cloudflare
```

After `nix flake update`, or when a module gains a `depends` or a Python requirement,
run `odoo project relock` and commit `flake.lock` and `nix/`. A new dependency on
another repository also needs its input and an `externalSources` entry in `flake.nix`.
See odoo-nix's
[A repository of addons](https://github.com/Avunu/odoo-nix/blob/main/docs/scaffolding/addons-repository.md).

## Tests

Odoo runs a module's tests when you install or update it with `--test-enable`. Select a
module's tests with a `--test-tags` filter and use a throwaway database:

```sh
odoo-bin -c odoo.conf -d <testdb> -i <module> \
  --test-enable --test-tags /<module> --stop-after-init
```

All three modules have automated tests. Notes from the module READMEs:

- `mail_cloudflare` tests need the dev mail catcher off in an odoo-nix shell, because it
  is server-wide and would otherwise swallow every send the tests make: prefix the
  command with `ODOO_MAILCATCH_ENABLED=0`. The tests never contact Cloudflare: the REST
  responses are scripted and every request is captured, and the webhook tests sign real
  HTTP requests against the running test server.

## Part of the Cloudflare Email suite

Four open-source projects work together to give business systems email without SMTP
credentials or IMAP polling:

| Project                                                                           | Role                                                                                                                              |
| --------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| [email-relay-worker](https://github.com/Avunu/email-relay-worker)                 | Multi-tenant Worker: stores each inbound message in R2, delivers it with signed, retried requests, and sends for the same systems |
| [cloudflare_email_delivery](https://github.com/Avunu/cloudflare_email_delivery)   | Frappe and ERPNext adapter                                                                                                        |
| [mail_cloudflare](https://github.com/Avunu/mail-addons/tree/18.0/mail_cloudflare) | Odoo adapter                                                                                                                      |
| [wordpress-cloudflare-email](https://github.com/Avunu/wordpress-cloudflare-email) | WordPress plugin: outbound mail and a delivery log                                                                                |

Need it set up for your business? [Avunu](https://avunu.net) can help.

## Licence

Every module is licensed under the
[GNU Affero General Public License v3.0 or later](https://github.com/Avunu/mail-addons/blob/18.0/LICENSE),
as its `__manifest__.py` also states (`AGPL-3`, Odoo's identifier for version 3).

## Provenance

`mail_cloudflare`, `mail_gateway_twilio` and `mail_gateway_twilio_sms_mirror` moved
here, with their history, from
[Avunu/avunu-odoo-addons](https://github.com/Avunu/avunu-odoo-addons) in November 2026,
when Avunu split that repository into one repository per OCA area.
