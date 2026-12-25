from urbankintsugi.diagnostic import links, video_of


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
