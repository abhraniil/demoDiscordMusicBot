from bot.music.source import Track, _to_track, format_duration


def test_format_duration():
    assert format_duration(None) == "live"
    assert format_duration(5) == "0:05"
    assert format_duration(185) == "3:05"
    assert format_duration(3725) == "1:02:05"


def test_flat_youtube_playlist_entry_gets_a_full_url():
    track = _to_track({"ie_key": "Youtube", "url": "dQw4w9WgXcQ", "title": "Song", "duration": 212.0}, 1)
    assert isinstance(track, Track)
    assert track.page_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert track.duration == 212


def test_entry_without_a_url_is_skipped():
    assert _to_track({"title": "No link"}, 1) is None
