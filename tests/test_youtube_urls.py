import unittest
from unittest import mock

from ytcleaner import youtube

from .test_ytcleaner import CHANNEL, CHANNEL_PAGE, response


class YoutubeUrlTest(unittest.TestCase):
    def setUp(self):
        self.session = mock.Mock()

    def test_url_without_scheme(self):
        # Used to be looked up as youtube.com/youtube.com/@Umaralyani
        for value in (
            "youtube.com/@Umaralyani",
            "www.youtube.com/@Umaralyani",
            "//www.youtube.com/@Umaralyani",
            "YouTube.com/@Umaralyani",
        ):
            with self.subTest(value):
                self.assertEqual(
                    youtube.page_urls(value), [f"https://{value.lstrip('/')}"]
                )

    def test_url_without_scheme_is_fixed(self):
        def get(url, **kwargs):
            exists = url == "https://youtube.com/@Umaralyani"
            return response(text=CHANNEL_PAGE) if exists else response(404)

        self.session.get.side_effect = get
        self.assertEqual(
            youtube.resolve_channel_id("youtube.com/@Umaralyani", self.session), CHANNEL
        )

    def test_url_on_other_youtube_host(self):
        for value in (
            "https://music.youtube.com/@Umaralyani",
            "https://youtu.be/@Umaralyani",
        ):
            with self.subTest(value):
                self.assertEqual(youtube.page_urls(value), [value])

    def test_short_video_url_is_removed(self):
        self.session.get.return_value = response(404)
        for value in ("https://youtu.be/dQw4w9WgXcQ", "youtu.be/dQw4w9WgXcQ?t=10"):
            with self.subTest(value):
                self.assertEqual(youtube.resolve_channel_id(value, self.session), "")
        self.session.get.assert_not_called()

    def test_other_site_is_not_a_youtube_url(self):
        self.assertEqual(
            youtube.page_urls("notyoutube.com/@name"),
            ["https://www.youtube.com/notyoutube.com/@name"],
        )

    def test_url_with_bare_name_candidates(self):
        for value in (
            "https://www.youtube.com/nuriaanyo",
            "youtube.com/nuriaanyo/",
            "https://www.youtube.com/nuriaanyo?sub_confirmation=1",
        ):
            with self.subTest(value):
                self.assertEqual(
                    youtube.page_urls(value)[1:],
                    [
                        "https://www.youtube.com/@nuriaanyo",
                        "https://www.youtube.com/user/nuriaanyo",
                        "https://www.youtube.com/c/nuriaanyo",
                    ],
                )

    def test_url_with_bare_name_is_fixed(self):
        self.session.get.side_effect = [response(404), response(text=CHANNEL_PAGE)]
        self.assertEqual(
            youtube.resolve_channel_id("youtube.com/nuriaanyo", self.session), CHANNEL
        )

    def test_existing_page_is_not_taken_for_a_name(self):
        # youtube.com/premium is a YouTube page, not the channel @premium
        self.session.get.side_effect = [
            response(text="<html></html>"),
            response(text=CHANNEL_PAGE),
        ]
        self.assertIsNone(
            youtube.resolve_channel_id("https://www.youtube.com/premium", self.session)
        )

    def test_url_without_name_has_no_other_candidates(self):
        for value in (
            "https://www.youtube.com/",
            "https://www.youtube.com/channel/",
            "https://www.youtube.com/user",
            "https://youtu.be/name",
        ):
            with self.subTest(value):
                self.assertEqual(youtube.page_urls(value), [value])


if __name__ == "__main__":
    unittest.main()
