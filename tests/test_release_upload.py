from scripts.publish_a4_package import incomplete_upload, upload_chunks


def test_recovery_never_removes_a_completed_or_nonempty_asset():
    assert incomplete_upload({"state": "starter", "size": 0})
    assert not incomplete_upload({"state": "uploaded", "size": 0})
    assert not incomplete_upload({"state": "uploaded", "size": 22})
    assert not incomplete_upload({"state": "starter", "size": 22})
    assert not incomplete_upload({"size": 0})


def test_stream_preserves_all_zip_bytes_in_bounded_writes():
    raw = b"fictional artifact bytes" * 8000
    chunks = list(upload_chunks(raw))
    assert b"".join(chunks) == raw
    assert all(0 < len(chunk) <= 64 * 1024 for chunk in chunks)
