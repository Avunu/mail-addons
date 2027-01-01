# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
"""A neutralized copy of the database (``odoo neutralize``): what it sends,
and to whom.

Base's neutralization switches every outgoing mail server off and adds a dummy
one that sends nowhere. A Cloudflare server marked to send when neutralized is
switched back on, so a copy such as a pull request's preview can still email
its sign-in codes. On a neutralized copy it sends only to internal users: the
copy holds production's contacts, and Odoo sends a mail it cannot match to any
server through the server of its notifications address.
"""

from odoo.modules import neutralize
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.base.models.ir_mail_server import MailDeliveryException
from odoo.addons.mail_cloudflare.tests.common import CloudflareCommon


@tagged("post_install", "-at_install")
class TestNeutralize(CloudflareCommon):
    def setUp(self):
        super().setUp()
        self.assertTrue(self.mail_server_cloudflare, "no Cloudflare authentication")
        self.staff = self.user_employee.email_normalized
        self.assertTrue(self.staff, "the employee has no email")

    def _neutralize(self):
        """``odoo neutralize``, in this test's transaction, on what the test
        wrote."""
        self.env.flush_all()
        neutralize.neutralize_database(self.env.cr)
        self.env.invalidate_all()
        # The raw SQL set database.is_neutralized behind get_param's cache.
        self.env.registry.clear_cache()

    def _send(self, email_from, email_to, notifications=None, email_cc=None):
        IrMailServer = self.env["ir.mail_server"]
        if notifications:
            IrMailServer = IrMailServer.with_context(
                domain_notifications_email=notifications
            )
        message = IrMailServer.build_email(
            email_from=email_from,
            email_to=email_to,
            email_cc=email_cc,
            subject="Your sign-in code",
            body="<p>123456</p>",
            subtype="html",
        )
        with self.mock_cloudflare():
            IrMailServer.send_email(message)
        return [
            address
            for request in self.cf_requests
            for address in self._cf_recipients(request)
        ]

    def test_a_marked_server_sends_sign_in_codes_to_staff(self):
        self.mail_server_cloudflare.cloudflare_send_when_neutralized = True
        self._neutralize()
        self.assertTrue(self.mail_server_cloudflare.active)
        self.assertEqual(
            self._send("Fund <fund@cf.example.com>", [self.staff]), [self.staff]
        )

    def test_a_neutralized_copy_mails_no_one_outside_the_staff(self):
        self.mail_server_cloudflare.cloudflare_send_when_neutralized = True
        self._neutralize()
        # From a domain no server matches: Odoo sends it as the notifications
        # address, through the marked server when that is the alias domain.
        recipients = self._send(
            "someone@elsewhere.example.com",
            [self.staff, "member@example.com"],
            notifications="notifications@cf.example.com",
        )
        self.assertEqual(recipients, [self.staff])

    def test_staff_copied_on_a_mail_to_a_member_still_get_it(self):
        self.mail_server_cloudflare.cloudflare_send_when_neutralized = True
        self._neutralize()
        recipients = self._send(
            "Fund <fund@cf.example.com>",
            ["member@example.com"],
            email_cc=[self.staff],
        )
        self.assertEqual(recipients, [self.staff])
        self.assertEqual(
            [entry["address"] for entry in self.cf_requests[0]["json"]["to"]],
            [self.staff],
        )

    @mute_logger("odoo.addons.base.models.ir_mail_server")
    def test_a_mail_to_no_staff_is_not_sent(self):
        self.mail_server_cloudflare.cloudflare_send_when_neutralized = True
        self._neutralize()
        with self.assertRaises(MailDeliveryException):
            self._send("Fund <fund@cf.example.com>", ["member@example.com"])
        self.assertEqual(self.cf_requests, [])

    def test_an_unmarked_server_is_switched_off_without_its_token(self):
        self._neutralize()
        server = self.mail_server_cloudflare.sudo()
        self.assertFalse(server.active)
        self.assertFalse(server.cloudflare_api_token)
        found, _email_from = server._find_mail_server("Fund <fund@cf.example.com>")
        self.assertEqual(found.name, "neutralization - disable emails")

    def test_an_unmarked_relay_server_loses_its_address_and_secret(self):
        outgoing, incoming = self._create_cloudflare_relay_servers()
        self._neutralize()
        self.assertFalse(outgoing.active)
        self.assertFalse(outgoing.cloudflare_relay_url)
        self.assertFalse(incoming.cloudflare_webhook_secret)

    def test_a_marked_relay_server_keeps_sending_to_staff(self):
        outgoing, incoming = self._create_cloudflare_relay_servers(
            cloudflare_send_when_neutralized=True
        )
        _other, unused = self._create_cloudflare_relay_servers()
        secret = incoming.cloudflare_webhook_secret
        self._neutralize()
        self.assertTrue(outgoing.active)
        self.assertEqual(incoming.cloudflare_webhook_secret, secret)
        self.assertFalse(unused.cloudflare_webhook_secret)
        self.assertEqual(
            self._send(
                "Fund <fund@relay.example.com>", [self.staff, "member@example.com"]
            ),
            [self.staff],
        )
        self.assertEqual(self.cf_requests[0]["url"], self.CF_RELAY_URL)

    def test_production_not_yet_upgraded_is_neutralized(self):
        """A preview neutralizes its copy before upgrading it: the copy can
        lack the column this module adds."""
        self.env.flush_all()
        self.env.cr.execute(
            """ALTER TABLE ir_mail_server
                DROP COLUMN cloudflare_send_when_neutralized,
                DROP COLUMN cloudflare_relay_url,
                DROP COLUMN cloudflare_relay_server_id"""
        )
        neutralize.neutralize_database(self.env.cr)
        self.env.cr.execute(
            "SELECT active, cloudflare_api_token FROM ir_mail_server WHERE id = %s",
            [self.mail_server_cloudflare.id],
        )
        self.assertEqual(self.env.cr.fetchone(), (False, None))
        self.env.invalidate_all(flush=False)
