<!-- odoo-nix:begin header -->

<div align="center">

<img src="mail_cloudflare/static/description/icon.svg" width="80" alt="">

# Avunu mail addons

Email through Cloudflare and two-way SMS through Twilio for Odoo

[![CI](https://github.com/Avunu/mail-addons/actions/workflows/ci.yml/badge.svg?branch=18.0)](https://github.com/Avunu/mail-addons/actions/workflows/ci.yml)
[![License: AGPL-3](https://img.shields.io/badge/license-AGPL--3-blue)](LICENSE)
[![Odoo 18.0](https://img.shields.io/badge/Odoo-18.0-blue)](https://github.com/odoo/odoo/tree/18.0)
[![Documentation](https://img.shields.io/badge/docs-docs.avunu.net-blue)](https://docs.avunu.net/mail-addons/)

</div>

<!-- odoo-nix:end header -->

## Overview

These addons connect Odoo's messaging to Cloudflare and Twilio. `mail_cloudflare` is the Odoo part of a set of projects that give business systems email without SMTP credentials or IMAP polling:

- [email-relay-worker](https://github.com/Avunu/email-relay-worker): the Worker that stores inbound mail, delivers it to the right system, and sends outbound mail for it
- [cloudflare_email_delivery](https://github.com/Avunu/cloudflare_email_delivery): the same for Frappe and ERPNext
- [wordpress-cloudflare-email](https://github.com/Avunu/wordpress-cloudflare-email): outbound mail for WordPress

<!-- odoo-nix:begin addons -->

## Addons

### [Cloudflare Email Transport](mail_cloudflare/README.md)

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

### [Mail Twilio Gateway](mail_gateway_twilio/README.md)

`mail_gateway_twilio`

Two-way **SMS/MMS** for Odoo 18 via [Twilio](https://www.twilio.com), built on the OCA
[`mail_gateway`](https://github.com/OCA/social) framework. Inbound messages land as a
conversation in **Discuss** (one thread per contact); replying in that thread sends an
SMS back. Delivery status is tracked, and inbound picture/media messages (MMS) arrive as
attachments.

### [Twilio Gateway - SMS Mirror](mail_gateway_twilio_sms_mirror/README.md)

`mail_gateway_twilio_sms_mirror`

Bridges Odoo's core SMS pipeline into `mail_gateway_twilio` threads. Every outbound
**core-notification SMS** and **SMS Marketing** message is mirrored into the recipient's
per-contact Twilio gateway channel, so the customer's inbound replies (captured by the
gateway webhook) thread together with the message they are answering — one unified
history in Discuss.

<!-- odoo-nix:end addons -->

<!-- odoo-nix:begin installation -->

## Installation

In a project built with [odoo-nix](https://github.com/Avunu/odoo-nix):

```sh
odoo module add Avunu/mail-addons 18.0-release
```

Anywhere else, clone the repository and add it to your `addons_path`:

```sh
git clone --branch 18.0-release https://github.com/Avunu/mail-addons.git
```

Each addon is also a zip and a wheel on the [releases page](https://github.com/Avunu/mail-addons/releases).

The addons build on others from [OCA/social](https://github.com/OCA/social). Each addon's `__manifest__.py` lists what it needs.

<!-- odoo-nix:end installation -->

<!-- odoo-nix:begin support -->

## Support

- Documentation: [docs.avunu.net/mail-addons/](https://docs.avunu.net/mail-addons/)
- Bug reports and questions: [GitHub issues](https://github.com/Avunu/mail-addons/issues)
- E-mail: <mail@avu.nu>

<!-- odoo-nix:end support -->

<!-- odoo-nix:begin development -->

## Development

```sh
direnv allow         # or: nix develop --no-pure-eval
devenv up            # PostgreSQL, Odoo and Mailpit
odoo db provision    # a database with every addon here installed
odoo test mail_cloudflare
```

Pull requests go to `18.0`. The managed files, checks and release flow are described in the [standards documentation](https://docs.avunu.net/odoo-nix/docs/standards/).

<!-- odoo-nix:end development -->

<!-- odoo-nix:begin license -->

## License

AGPL-3, Copyright (c) Avunu LLC → [LICENSE](LICENSE)

<!-- odoo-nix:end license -->
