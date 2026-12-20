import pytest

from bot.music.queue import LoopMode, MusicQueue, QueueFull


def make(*items, **kwargs):
    q = MusicQueue(**kwargs)
    for item in items:
        q.add(item)
    return q


def test_plays_in_order_then_stops():
    q = make("a", "b")
    assert q.advance() == "a"
    assert q.advance() == "b"
    assert q.advance() is None
    assert q.current is None


def test_loop_track_repeats_until_skipped():
    q = make("a", "b")
    q.loop = LoopMode.TRACK
    assert q.advance() == "a"
    assert q.advance() == "a"
    q.skip()
    assert q.advance() == "b"


def test_loop_queue_sends_finished_song_to_the_back():
    q = make("a", "b")
    q.loop = LoopMode.QUEUE
    assert [q.advance() for _ in range(5)] == ["a", "b", "a", "b", "a"]


def test_skip_with_loop_queue_still_requeues():
    q = make("a", "b")
    q.loop = LoopMode.QUEUE
    q.advance()
    q.skip()
    assert q.advance() == "b"
    assert q.upcoming == ["a"]


def test_drop_current_beats_every_loop_mode():
    for mode in LoopMode:
        q = make("a", "b")
        q.loop = mode
        q.advance()
        q.drop_current()
        assert q.advance() == "b"
        assert "a" not in q.upcoming


def test_remove_by_position():
    q = make("a", "b", "c")
    assert q.remove(2) == "b"
    assert q.upcoming == ["a", "c"]
    with pytest.raises(IndexError):
        q.remove(3)
    with pytest.raises(IndexError):
        q.remove(0)


def test_move():
    q = make("a", "b", "c", "d")
    assert q.move(4, 1) == "d"
    assert q.upcoming == ["d", "a", "b", "c"]
    q.move(1, 99)  # past the end goes last
    assert q.upcoming == ["a", "b", "c", "d"]


def test_full_queue():
    q = make("a", "b", max_size=2)
    with pytest.raises(QueueFull):
        q.add("c")
    assert q.add_many(["c", "d"]) == 0
    q.advance()
    assert q.add_many(["c", "d"]) == 1


def test_shuffle_keeps_the_same_songs():
    q = make(*range(20))
    q.shuffle()
    assert sorted(q.upcoming) == list(range(20))


def test_clear_upcoming_keeps_current():
    q = make("a", "b", "c")
    q.advance()
    assert q.clear_upcoming() == 2
    assert q.current == "a"
    assert q.is_empty()
