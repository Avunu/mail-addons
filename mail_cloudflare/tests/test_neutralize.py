# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
"""A neutralized copy of the database (``odoo neutralize``): what it sends
through.

Base's neutralization switches every outgoing mail server off and adds a dummy
one that sends nowhere. A Cloudflare server marked to keep sending is switched
back on, so a copy such as a pull request's preview can still email its sign-in
codes; every other server stays off.
"""

from odoo.modules import neutralize
from odoo.tests import tagged

from odoo.addons.mail_cloudflare.tests.common import CloudflareCommon


@tagged("post_install", "-at_install")
class TestNeutralize(CloudflareCommon):
    def _neutralize(self):
        """What ``odoo neutralize`` runs, in this test's transaction, on what
        the test wrote."""
        self.env.flush_all()
        modules = neutralize.get_installed_modules(self.env.cr)
        for query in neutralize.get_neutralization_queries(modules):
            self.env.cr.execute(query)
        self.env.invalidate_all()

    def _server_for(self, email_from):
        server, _email_from = self.env["ir.mail_server"]._find_mail_server(email_from)
        return server

    def test_a_marked_server_keeps_sending_from_its_domain(self):
        self.assertTrue(self.mail_server_cloudflare, "no Cloudflare authentication")
        self.mail_server_cloudflare.cloudflare_keep_on_neutralize = True
        self._neutralize()
        self.assertEqual(
            self._server_for("Sender <sender@cf.example.com>"),
            self.mail_server_cloudflare,
        )
        self.assertEqual(
            self.mail_server_cloudflare.sudo().cloudflare_api_token,
            self.CF_API_TOKEN,
        )

    def test_a_marked_server_does_not_send_for_other_domains(self):
        self.assertTrue(self.mail_server_cloudflare, "no Cloudflare authentication")
        self.mail_server_cloudflare.cloudflare_keep_on_neutralize = True
        self._neutralize()
        server = self._server_for("someone@test.mycompany.com")
        self.assertEqual(server.name, "neutralization - disable emails")

    def test_an_unmarked_server_is_switched_off(self):
        self.assertTrue(self.mail_server_cloudflare, "no Cloudflare authentication")
        self._neutralize()
        self.assertFalse(self.mail_server_cloudflare.active)
        server = self._server_for("Sender <sender@cf.example.com>")
        self.assertEqual(server.name, "neutralization - disable emails")
