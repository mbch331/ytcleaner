import unittest
from unittest import mock

import requests

from ytcleaner import youtube
from ytcleaner.check_removals import Removal, read_removals
from ytcleaner.cleaner import Cleaner
from ytcleaner.wikidata import ApiError, WikidataApi, statement_guid

CHANNEL = "UCdGMGx9dmSSYTOh1896g2wQ"
CHANNEL_PAGE = (
    '<html><head><meta property="og:url" '
    f'content="https://www.youtube.com/channel/{CHANNEL}"></head></html>'
)


def response(status=200, text=""):
    r = mock.Mock(status_code=status, text=text, ok=200 <= status < 400)
    return r


def row(value, snak="mainsnak", vtype="literal", entity="Q42"):
    return {
        "item": {"type": "uri", "value": f"http://www.wikidata.org/entity/{entity}"},
        "YouTube": {"type": vtype, "value": value},
        "YouTubeEntity": {
            "type": "uri",
            "value": "http://www.wikidata.org/entity/statement/"
            f"{entity}-0e2f5ab4-4a1b-8f3c-1d2e-3f4a5b6c7d8e",
        },
        "snak": {"type": "literal", "value": snak},
    }


class ResolveTest(unittest.TestCase):
    def setUp(self):
        self.session = mock.Mock()

    def test_channel_id_in_value(self):
        url = f"https://www.youtube.com/channel/{CHANNEL}/videos"
        self.assertEqual(youtube.resolve_channel_id(url, self.session), CHANNEL)
        self.session.get.assert_not_called()

    def test_video_is_removed(self):
        self.assertEqual(
            youtube.resolve_channel_id(
                "https://www.youtube.com/watch?v=abc", self.session
            ),
            "",
        )

    def test_handle_is_fetched(self):
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        self.assertEqual(
            youtube.resolve_channel_id("@iae_break", self.session), CHANNEL
        )
        self.assertEqual(
            self.session.get.call_args.args[0], "https://www.youtube.com/@iae_break"
        )

    def test_full_url_is_fetched_as_is(self):
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        youtube.resolve_channel_id("https://www.youtube.com/@Umaralyani", self.session)
        self.assertEqual(
            self.session.get.call_args.args[0], "https://www.youtube.com/@Umaralyani"
        )

    def test_bare_name_candidates(self):
        self.assertEqual(
            youtube.page_urls("Museum Multatuli"),
            [
                "https://www.youtube.com/Museum+Multatuli",
                "https://www.youtube.com/@Museum+Multatuli",
                "https://www.youtube.com/user/Museum+Multatuli",
                "https://www.youtube.com/c/Museum+Multatuli",
            ],
        )

    def test_path_is_used_as_is(self):
        self.assertEqual(
            youtube.page_urls("user/google"), ["https://www.youtube.com/user/google"]
        )

    def test_handle_without_at(self):
        # youtube.com/nuriaanyo is a 404, youtube.com/@nuriaanyo exists
        self.session.get.side_effect = [response(404), response(text=CHANNEL_PAGE)]
        self.assertEqual(youtube.resolve_channel_id("nuriaanyo", self.session), CHANNEL)
        self.assertEqual(
            self.session.get.call_args.args[0], "https://www.youtube.com/@nuriaanyo"
        )

    def test_bare_name_is_looked_up_as_url_first(self):
        # @google could be another channel than youtube.com/google
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        self.assertEqual(youtube.resolve_channel_id("google", self.session), CHANNEL)
        self.session.get.assert_called_once()
        self.assertEqual(
            self.session.get.call_args.args[0], "https://www.youtube.com/google"
        )

    def test_username_after_missing_url_and_handle(self):
        self.session.get.side_effect = [
            response(404),
            response(404),
            response(text=CHANNEL_PAGE),
        ]
        self.assertEqual(youtube.resolve_channel_id("google", self.session), CHANNEL)

    def test_bare_name_removed_only_when_all_candidates_missing(self):
        self.session.get.return_value = response(404)
        self.assertEqual(youtube.resolve_channel_id("nobody", self.session), "")
        self.assertEqual(self.session.get.call_count, 4)

    def test_not_found_is_removed(self):
        self.session.get.return_value = response(404)
        self.assertEqual(youtube.resolve_channel_id("nobody", self.session), "")

    def test_page_without_channel_is_skipped(self):
        self.session.get.return_value = response(text="<html></html>")
        self.assertIsNone(youtube.resolve_channel_id("something", self.session))

    def test_server_error_raises(self):
        self.session.get.return_value = response(503)
        with self.assertRaises(youtube.ChannelLookupError):
            youtube.resolve_channel_id("something", self.session)


class GuidTest(unittest.TestCase):
    def test_item(self):
        self.assertEqual(
            statement_guid(
                "http://www.wikidata.org/entity/statement/"
                "Q42-0E2F5AB4-4A1B-8F3C-1D2E-3F4A5B6C7D8E"
            ),
            "Q42$0E2F5AB4-4A1B-8F3C-1D2E-3F4A5B6C7D8E",
        )

    def test_lexeme_form(self):
        self.assertEqual(
            statement_guid(
                "http://www.wikidata.org/entity/statement/"
                "L7-F2-0e2f5ab4-4a1b-8f3c-1d2e-3f4a5b6c7d8e"
            ),
            "L7-F2$0e2f5ab4-4a1b-8f3c-1d2e-3f4a5b6c7d8e",
        )


def api_response(data, headers=None):
    r = mock.Mock(headers=headers or {})
    r.json.return_value = data
    return r


LAGGED = {"error": {"code": "maxlag", "info": "Waiting for 10.0.0.1: 8 seconds lagged"}}


@mock.patch("ytcleaner.wikidata.time.sleep")
class MaxlagTest(unittest.TestCase):
    def test_retries_until_lag_is_gone(self, sleep):
        session = mock.Mock()
        session.get.side_effect = [
            api_response(LAGGED),
            api_response(LAGGED),
            api_response({"ok": True}),
        ]
        self.assertEqual(WikidataApi(session)._request("GET", {}), {"ok": True})
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [5, 10])

    def test_gives_up_after_max_wait(self, sleep):
        session = mock.Mock()
        session.get.return_value = api_response(LAGGED)
        with self.assertRaises(ApiError) as cm:
            WikidataApi(session)._request("GET", {})
        self.assertEqual(cm.exception.code, "maxlag")
        self.assertGreaterEqual(
            sum(c.args[0] for c in sleep.call_args_list), WikidataApi.MAX_LAG_WAIT
        )


class NetworkErrorTest(unittest.TestCase):
    """A network error skips one item, not the rest of the run."""

    def setUp(self):
        self.session = mock.Mock()
        self.api = WikidataApi(self.session)
        self.api._csrf = "token"

    def test_errors_become_api_errors(self):
        unavailable = requests.Response()
        unavailable.status_code = 503
        not_json = requests.Response()
        not_json.status_code = 200
        not_json._content = b"<html>"
        for result in (requests.ReadTimeout("slow"), unavailable, not_json):
            with self.subTest(result):
                self.session.get.side_effect = [result]
                with self.assertRaises(ApiError) as cm:
                    self.api._request("GET", {})
                self.assertEqual(cm.exception.code, "network-error")

    def test_run_continues(self):
        self.session.post.side_effect = [
            api_response({}),
            requests.ReadTimeout("slow"),
            api_response({}),
        ]
        self.session.get.return_value = response(404)
        tsv = mock.Mock()
        report = Cleaner(self.session, self.api, tsv).run(
            [row("a", entity="Q1"), row("b", entity="Q2"), row("c", entity="Q3")]
        )
        self.assertEqual(
            [c.args[3] for c in tsv.write.call_args_list],
            ["Succeeded", "network-error: ReadTimeout: slow", "Succeeded"],
        )
        self.assertIn("failed", report.lines[1])
        self.assertEqual(report.lines[-1], "Finished updating")


def claim(guid, value, **extra):
    return {"id": guid, "rank": "normal", "mainsnak": p2397(value), **extra}


class DuplicateTest(unittest.TestCase):
    GUID = "Q42$0e2f5ab4-4a1b-8f3c-1d2e-3f4a5b6c7d8e"

    def setUp(self):
        self.session = mock.Mock()
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        self.api = mock.Mock()

    def run_with(self, *claims):
        self.api.get_claims.return_value = list(claims)
        return Cleaner(self.session, self.api, mock.Mock()).run([row("@name")])

    def assert_no_edit(self):
        self.api.set_claim_value.assert_not_called()
        self.api.remove_claim.assert_not_called()

    def test_removed_when_channel_is_present(self):
        self.run_with(claim(self.GUID, "@name"), claim("Q42$other", CHANNEL))
        self.api.remove_claim.assert_called_once_with(self.GUID, mock.ANY)
        self.api.set_claim_value.assert_not_called()

    def test_listed_when_details_would_get_lost(self):
        for extra in ({"qualifiers": {"P580": [{}]}}, {"references": [{}]}):
            with self.subTest(extra):
                report = self.run_with(
                    claim(self.GUID, "@name", **extra), claim("Q42$other", CHANNEL)
                )
                self.assert_no_edit()
                self.assertIn("Merge by hand", report.lines[0])

    def test_deprecated_statement_does_not_count(self):
        self.run_with(
            claim(self.GUID, "@name"),
            claim("Q42$other", CHANNEL, rank="deprecated"),
        )
        self.api.set_claim_value.assert_called_once()

    def test_value_corrected_meanwhile_is_kept(self):
        # Must not be taken for its own duplicate
        self.run_with(claim(self.GUID, CHANNEL))
        self.assert_no_edit()

    def test_statement_removed_meanwhile(self):
        self.run_with(claim("Q42$other", CHANNEL))
        self.assert_no_edit()

    def test_read_error(self):
        self.api.get_claims.side_effect = ApiError("internal", "oops")
        report = Cleaner(self.session, self.api, mock.Mock()).run([row("@name")])
        self.assert_no_edit()
        self.assertIn("Reading", report.lines[0])


class LaggedTest(unittest.TestCase):
    """After one maxlag timeout the rest waits for the next run."""

    def setUp(self):
        self.session = mock.Mock()
        self.session.get.return_value = response(404)
        self.api = mock.Mock()

    def run_rows(self, *rows):
        return Cleaner(self.session, self.api, mock.Mock()).run(list(rows)).lines

    def test_run_stops(self):
        self.api.remove_claim.side_effect = ApiError("maxlag", "lagged")
        lines = self.run_rows(
            row("a", entity="Q1"),
            row("b", entity="Q2"),
            row("c", entity="Q3", snak="qualifier"),
        )
        self.api.remove_claim.assert_called_once()
        self.api.get_claim.assert_not_called()
        self.assertEqual(len(lines), 2)
        self.assertIn("failed", lines[0])
        self.assertIn("next run", lines[1])

    def test_other_references_of_the_statement_are_not_tried(self):
        self.api.remove_reference.side_effect = ApiError("maxlag", "lagged")
        self.api.get_claim.return_value = {
            "references": [
                {"hash": h, "snaks": {"P2397": [p2397("nobody")]}} for h in "ab"
            ]
        }
        self.run_rows(row("nobody", snak="reference"))
        self.api.remove_reference.assert_called_once()

    def test_other_errors_do_not_stop_the_run(self):
        self.api.remove_claim.side_effect = ApiError("no-such-claim", "gone")
        self.run_rows(row("a", entity="Q1"), row("b", entity="Q2"))
        self.assertEqual(self.api.remove_claim.call_count, 2)


class ThrottleTest(unittest.TestCase):
    def test_no_lookups_after_429(self):
        session, api = mock.Mock(), mock.Mock()
        session.get.return_value = response(429)
        report = Cleaner(session, api, mock.Mock()).run(
            [
                row("a", entity="Q1"),
                row("b", entity="Q2"),
                row("https://youtu.be/dQw4w9WgXcQ", entity="Q3"),
            ]
        )
        session.get.assert_called_once()
        self.assertIn("throttling", report.lines[1])
        # Doesn't need a lookup
        api.remove_claim.assert_called_once()

    def test_pause_before_every_request(self):
        session = mock.Mock()
        session.get.return_value = response(404)
        with (
            mock.patch.object(youtube, "REQUEST_DELAY", 2),
            mock.patch("ytcleaner.youtube.time.sleep") as sleep,
        ):
            youtube.resolve_channel_id("nobody", session)
        self.assertEqual(sleep.call_args_list, [mock.call(2)] * 4)


class CleanerTest(unittest.TestCase):
    GUID = "Q42$0e2f5ab4-4a1b-8f3c-1d2e-3f4a5b6c7d8e"

    def setUp(self):
        self.session = mock.Mock()
        self.api = mock.Mock()
        self.tsv = mock.Mock()
        self.cleaner = Cleaner(self.session, self.api, self.tsv)

    def test_update(self):
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        self.api.get_claims.return_value = [claim(self.GUID, "@iae_break")]
        self.cleaner.run([row("@iae_break")])
        self.api.set_claim_value.assert_called_once_with(self.GUID, CHANNEL, mock.ANY)
        self.tsv.write.assert_called_once_with(
            "Q42", "@iae_break", CHANNEL, "Succeeded"
        )

    def test_no_value_is_removed(self):
        self.cleaner.run(
            [row("http://www.wikidata.org/prop/novalue/P2397", vtype="uri")]
        )
        self.api.remove_claim.assert_called_once_with(self.GUID, mock.ANY)

    def test_lookup_error_does_not_edit(self):
        self.session.get.return_value = response(500)
        report = self.cleaner.run([row("someone")])
        self.api.set_claim_value.assert_not_called()
        self.api.remove_claim.assert_not_called()
        self.assertIn("Skipped", report.lines[0])

    def test_api_error_is_logged(self):
        self.api.remove_claim.side_effect = ApiError("no-such-claim", "gone")
        self.session.get.return_value = response(404)
        report = self.cleaner.run([row("nobody")])
        self.tsv.write.assert_called_once_with(
            "Q42", "nobody", "", "no-such-claim: gone"
        )
        self.assertIn("failed", report.lines[0])

    def test_duplicate_statement_is_processed_once(self):
        self.session.get.return_value = response(404)
        self.cleaner.run([row("nobody"), row("nobody")])
        self.assertEqual(self.api.remove_claim.call_count, 1)

    def test_dry_run(self):
        self.session.get.return_value = response(404)
        report = Cleaner(self.session, self.api, None, dry_run=True).run(
            [row("nobody")]
        )
        self.api.remove_claim.assert_not_called()
        self.assertIn("[dry run]", report.lines[0])


def p2397(value=None, hash_="h1"):
    if value is None:
        return {"snaktype": "novalue", "property": "P2397", "hash": hash_}
    return {
        "snaktype": "value",
        "property": "P2397",
        "hash": hash_,
        "datatype": "external-id",
        "datavalue": {"value": value, "type": "string"},
    }


URL_SNAK = {
    "snaktype": "value",
    "property": "P854",
    "hash": "u1",
    "datatype": "url",
    "datavalue": {"value": "https://example.org", "type": "string"},
}


class NonMainSnakTest(unittest.TestCase):
    GUID = CleanerTest.GUID

    def setUp(self):
        self.session = mock.Mock()
        self.api = mock.Mock()
        self.cleaner = Cleaner(self.session, self.api, mock.Mock())

    def statement(self, qualifiers=(), references=()):
        self.api.get_claim.return_value = {
            "qualifiers": {"P2397": list(qualifiers)} if qualifiers else {},
            "references": list(references),
        }

    def test_qualifier_is_updated(self):
        self.statement(qualifiers=[p2397("@iae_break", "qh"), p2397(CHANNEL, "ok")])
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        self.cleaner.run([row("@iae_break", snak="qualifier")])
        self.api.set_qualifier.assert_called_once_with(
            self.GUID, "qh", "P2397", CHANNEL, mock.ANY
        )

    def test_qualifier_without_channel_is_removed(self):
        self.statement(qualifiers=[p2397(None, "qh")])
        self.cleaner.run([row("novalue", snak="qualifier", vtype="uri")])
        self.api.remove_qualifier.assert_called_once_with(self.GUID, "qh", mock.ANY)

    def test_reference_value_is_replaced_keeping_other_snaks(self):
        self.statement(
            references=[
                {
                    "hash": "rh",
                    "snaks": {"P854": [URL_SNAK], "P2397": [p2397("@iae_break")]},
                    "snaks-order": ["P854", "P2397"],
                }
            ]
        )
        self.session.get.return_value = response(text=CHANNEL_PAGE)
        self.cleaner.run([row("@iae_break", snak="reference")])
        guid, ref_hash, snaks, order, _ = self.api.set_reference.call_args.args
        self.assertEqual((guid, ref_hash, order), (self.GUID, "rh", ["P854", "P2397"]))
        self.assertEqual(snaks["P2397"][0]["datavalue"]["value"], CHANNEL)
        self.assertEqual(snaks["P854"][0]["datavalue"]["value"], "https://example.org")
        self.assertNotIn("hash", snaks["P854"][0])

    def test_unfixable_snak_is_dropped_from_reference(self):
        self.statement(
            references=[
                {
                    "hash": "rh",
                    "snaks": {"P854": [URL_SNAK], "P2397": [p2397("nobody")]},
                    "snaks-order": ["P854", "P2397"],
                }
            ]
        )
        self.session.get.return_value = response(404)
        self.cleaner.run([row("nobody", snak="reference")])
        _, _, snaks, order, _ = self.api.set_reference.call_args.args
        self.assertEqual(list(snaks), ["P854"])
        self.assertEqual(order, ["P854"])
        self.api.remove_reference.assert_not_called()

    def test_empty_reference_is_removed(self):
        self.statement(
            references=[
                {
                    "hash": "rh",
                    "snaks": {"P2397": [p2397("nobody")]},
                    "snaks-order": ["P2397"],
                }
            ]
        )
        self.session.get.return_value = response(404)
        self.cleaner.run([row("nobody", snak="reference")])
        self.api.remove_reference.assert_called_once_with(self.GUID, "rh", mock.ANY)
        self.api.set_reference.assert_not_called()

    def test_reference_left_alone_on_lookup_error(self):
        self.statement(
            references=[
                {
                    "hash": "rh",
                    "snaks": {"P2397": [p2397("someone")]},
                    "snaks-order": ["P2397"],
                }
            ]
        )
        self.session.get.return_value = response(503)
        self.cleaner.run([row("someone", snak="reference")])
        self.api.set_reference.assert_not_called()
        self.api.remove_reference.assert_not_called()

    def test_removed_statement_is_not_revisited(self):
        self.session.get.return_value = response(404)
        self.cleaner.run([row("nobody", snak="qualifier"), row("nobody")])
        self.api.remove_claim.assert_called_once()
        self.api.get_claim.assert_not_called()

    def test_empty(self):
        self.assertEqual(self.cleaner.run([]).lines, ["Geen resultaten"])


class ReadRemovalsTest(unittest.TestCase):
    LINES = [
        "2018-11-02 13:01 CET\tQ1$4f72d3c4\tIRLlull\t\tSucceeded\n",
        "Message: continuation of a multi-line error\n",
        "2024-05-28 14:00 CEST\tQ97195136\tMuseum Multatuli\t\tSucceeded\n",
        "2024-05-29 14:00 CEST\tQ2\t@x\tUCrQ_gVJvIHxN6JHd2bmpxgw\tSucceeded\n",
        "2024-05-29 14:00 CEST\tQ3\tfoo\t\tNo revision\n",
    ]

    def test_only_successful_removals(self):
        self.assertEqual(
            list(read_removals(self.LINES)),
            [
                Removal("2018-11-02 13:01 CET", "Q1", "IRLlull"),
                Removal("2024-05-28 14:00 CEST", "Q97195136", "Museum Multatuli"),
            ],
        )

    def test_since(self):
        removals = list(read_removals(self.LINES, since="2024-01-01"))
        self.assertEqual([r.entity_id for r in removals], ["Q97195136"])


if __name__ == "__main__":
    unittest.main()
