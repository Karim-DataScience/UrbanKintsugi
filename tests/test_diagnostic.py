from urbankintsugi.diagnostic import links, video_of, weak_videos
from urbankintsugi.poses import verdict


def image(name, *points):
    pose = ["1", "1", "0", "0", "0", "0", "0", "0", "1", name]
    return pose, [value for point in points for value in ("0", "0", point)]


def test_links_between_videos():
    images = [image("dubai_02_000001.jpg", "1", "2", "-1"), image("dubai_02_000002.jpg", "3"),
              image("dubai_05_000001.jpg", "2", "3"), image("dubai_07_000001.jpg", "9")]
    counts, points, shared = links(images)

    assert video_of("dubai_10_004196.jpg") == "dubai_10"
    assert counts == {"dubai_02": 2, "dubai_05": 1, "dubai_07": 1}
    assert points["dubai_02"] == {"1", "2", "3"}
    assert shared[("dubai_02", "dubai_05")] == 2
    assert shared[("dubai_05", "dubai_07")] == 0


def test_weakly_linked_video_is_reported():
    core = [str(i) for i in range(20)]
    images = [image("a_000001.jpg", *core), image("b_000001.jpg", *core),
              image("c_000001.jpg", "0", *[str(i) for i in range(100, 130)])]

    assert weak_videos(images) == ["c"]
    assert weak_videos(images[:1]) == []
    message = verdict({"images_alignees": 40, "taux_alignement": 1.0, "videos_mal_reliees": ["c"]})
    assert "mal reliées" in message and "c" in message
