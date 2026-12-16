import threading

from snap_vanish.gui.worker import LatestFrame


def test_latest_frame_keeps_only_the_newest() -> None:
    mailbox: LatestFrame[int] = LatestFrame()

    is_first_new = mailbox.put(1)
    is_second_new = mailbox.put(2)

    assert is_first_new
    assert not is_second_new
    assert mailbox.take() == 2
    assert mailbox.take() is None


def test_latest_frame_is_safe_across_threads() -> None:
    mailbox: LatestFrame[int] = LatestFrame()
    writers = [threading.Thread(target=mailbox.put, args=(number,)) for number in range(50)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()

    assert mailbox.take() in range(50)
    assert mailbox.take() is None
