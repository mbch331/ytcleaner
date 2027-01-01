import unittest
from unittest import mock

import requests

from ytcleaner.wikidata import (
    SPARQL_MAX_WAIT,
    ApiError,
    ServiceUnavailable,
    WikidataApi,
    sparql,
)

from .test_ytcleaner import api_response

ROWS = [{"item": {"value": "Q1"}}]


def http(status, body=b"", headers=None):
    r = requests.Response()
    r.status_code = status
    r._content = body
    r.headers.update(headers or {})
    return r


OK = http(200, b'{"results": {"bindings": [{"item": {"value": "Q1"}}]}}')


@mock.patch("ytcleaner.wikidata.time.sleep")
class SparqlTest(unittest.TestCase):
    def setUp(self):
        self.session = mock.Mock()

    def test_temporary_problems_are_retried(self, sleep):
        for problem in (
            http(503),
            http(200, b'{"results": {"bindings": [{"item"\nTimeoutException'),
            requests.ReadTimeout(),
            requests.ConnectionError(),
            requests.exceptions.ChunkedEncodingError(),
        ):
            with self.subTest(problem):
                self.session.post.side_effect = [problem, OK]
                self.assertEqual(sparql(self.session, "q"), ROWS)
                sleep.assert_called_with(30)

    def test_retry_after_is_honoured(self, sleep):
        self.session.post.side_effect = [http(429, headers={"Retry-After": "600"}), OK]
        self.assertEqual(sparql(self.session, "q"), ROWS)
        sleep.assert_called_once_with(600)

    def test_gives_up_when_retry_after_is_too_long(self, sleep):
        headers = {"Retry-After": str(SPARQL_MAX_WAIT + 1)}
        self.session.post.return_value = http(429, headers=headers)
        with self.assertRaises(ServiceUnavailable):
            sparql(self.session, "q")
        sleep.assert_not_called()

    def test_gives_up_after_max_wait(self, sleep):
        now = [0]
        sleep.side_effect = lambda s: now.__setitem__(0, now[0] + s)
        self.session.post.return_value = http(503)
        with mock.patch("ytcleaner.wikidata.time.monotonic", lambda: now[0]):
            with self.assertRaises(ServiceUnavailable):
                sparql(self.session, "q")
        self.assertGreaterEqual(now[0], SPARQL_MAX_WAIT)

    def test_bad_query_is_not_retried(self, sleep):
        self.session.post.return_value = http(400)
        with self.assertRaises(requests.HTTPError):
            sparql(self.session, "q")
        sleep.assert_not_called()


def token(kind, value="t"):
    return api_response({"query": {"tokens": {f"{kind}token": value}}})


def error(code):
    return api_response({"error": {"code": code, "info": ""}})


class LoginTest(unittest.TestCase):
    def login(self, result, rights=("bot",)):
        session = mock.Mock()
        session.get.side_effect = [
            token("login", "logintoken"),
            api_response({"query": {"userinfo": {"name": "B", "rights": [*rights]}}}),
        ]
        session.post.return_value = api_response({"login": result})
        WikidataApi(session).login("user", "pw")
        return session

    def test_success(self):
        data = self.login({"result": "Success"}).post.call_args.kwargs["data"]
        self.assertEqual(
            (data["lgname"], data["lgpassword"], data["lgtoken"]),
            ("user", "pw", "logintoken"),
        )

    def test_wrong_password(self):
        with self.assertRaises(ApiError) as cm:
            self.login({"result": "Failed", "reason": "Wrong password"})
        self.assertEqual(cm.exception.code, "login-failed")

    def test_account_without_bot_right(self):
        with self.assertRaises(ApiError) as cm:
            self.login({"result": "Success"}, rights=("edit",))
        self.assertEqual(cm.exception.code, "no-bot-right")


class EditTest(unittest.TestCase):
    def setUp(self):
        self.session = mock.Mock()
        self.api = WikidataApi(self.session)

    def test_expired_token_is_renewed(self):
        self.session.get.side_effect = [token("csrf", "old"), token("csrf", "new")]
        self.session.post.side_effect = [error("badtoken"), api_response({"ok": 1})]
        self.assertEqual(self.api.remove_claim("Q1$a", "s"), {"ok": 1})
        data = self.session.post.call_args.kwargs["data"]
        self.assertEqual((data["token"], data["assert"]), ("new", "bot"))

    def test_abusefilter_warning_is_confirmed_once(self):
        self.session.get.return_value = token("csrf")
        self.session.post.return_value = error("abusefilter-warning-x")
        with self.assertRaises(ApiError):
            self.api.remove_claim("Q1$a", "s")
        self.assertEqual(self.session.post.call_count, 2)

    def test_get_claims(self):
        for data, expected in (
            ({"claims": {"P2397": [{"id": "a"}]}}, [{"id": "a"}]),
            ({"claims": {}}, []),
            ({"claims": []}, []),
        ):
            with self.subTest(data):
                self.session.get.return_value = api_response(data)
                self.assertEqual(self.api.get_claims("Q1", "P2397"), expected)


if __name__ == "__main__":
    unittest.main()
