import unittest
from datetime import datetime
from unittest import mock

from ytcleaner import __main__, config, mail
from ytcleaner.wikidata import ServiceUnavailable


@mock.patch("ytcleaner.mail.smtplib.SMTP")
class MailTest(unittest.TestCase):
    def sent(self, smtp):
        return smtp.return_value.__enter__.return_value.send_message.call_args.args[0]

    def test_result_has_text_and_html(self, smtp):
        mail.send_result(["Updating <a href=\"x\">Q1</a>: 'a &amp; {b}'.", "Done"])
        msg = self.sent(smtp)
        self.assertEqual(msg["Subject"], "YTCleaner result log")
        text = msg.get_body(["plain"]).get_content()
        self.assertEqual(text, "Updating Q1: 'a & {b}'.\nDone\n")
        html = msg.get_body(["html"]).get_content()
        self.assertIn("<p>Updating <a href=\"x\">Q1</a>: 'a &amp; {b}'.</p>", html)

    def test_skipped(self, smtp):
        mail.send_skipped("WDQS down")
        self.assertIn("WDQS down", self.sent(smtp).get_content())


@mock.patch("ytcleaner.__main__.mail")
@mock.patch("ytcleaner.__main__.WikidataApi")
@mock.patch("ytcleaner.__main__.sparql", return_value=[])
@mock.patch.dict("os.environ", WIKIDATA_USER="u", WIKIDATA_PASSWORD="p")
class MainTest(unittest.TestCase):
    def setUp(self):
        for method in ("info", "warning", "exception"):
            patcher = mock.patch.object(__main__.log, method)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_mail_is_sent_without_changes(self, sparql, api, mail_):
        # Shows that the bot ran
        self.assertEqual(__main__.main([]), 0)
        api.return_value.login.assert_called_once_with("u", "p")
        mail_.send_result.assert_called_once_with(["Geen resultaten"])

    def test_dry_run_has_no_login_or_mail(self, sparql, api, mail_):
        self.assertEqual(__main__.main(["--dry-run"]), 0)
        api.return_value.login.assert_not_called()
        self.assertEqual(mail_.mock_calls, [])

    def test_unavailable_service_is_not_a_failure(self, sparql, api, mail_):
        sparql.side_effect = ServiceUnavailable("down")
        self.assertEqual(__main__.main([]), 0)
        mail_.send_skipped.assert_called_once_with("down")

    def test_error_is_mailed(self, sparql, api, mail_):
        sparql.side_effect = ValueError("oops")
        self.assertEqual(__main__.main([]), 1)
        self.assertIn("ValueError: oops", mail_.send_error.call_args.args[0])

    def test_only_at_hours(self, sparql, api, mail_):
        with mock.patch("ytcleaner.__main__.datetime") as dt:
            dt.now.return_value = datetime(2027, 1, 1, 4, tzinfo=config.TIMEZONE)
            self.assertEqual(__main__.main(["--only-at-hours", "0,3"]), 0)
            sparql.assert_not_called()
            __main__.main(["--only-at-hours", "4"])
            sparql.assert_called_once()


if __name__ == "__main__":
    unittest.main()
