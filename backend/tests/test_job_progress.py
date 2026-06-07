from app.storage.jobs import JobStore


def test_job_store_records_progress_events_in_order(tmp_path):
    store = JobStore(tmp_path / "jobs.sqlite3")
    store.init()
    store.create("job-1", "https://example.test", "extract tables")

    store.add_progress("job-1", "crawl:start", "Fetching entry page", {"url": "https://example.test"})
    store.add_progress("job-1", "crawl:done", "Entry page fetched", {"links": 3})

    job = store.get("job-1")

    assert job is not None
    assert [event.step for event in job.progress] == ["created", "crawl:start", "crawl:done"]
    assert job.progress[-1].message == "Entry page fetched"
    assert job.progress[-1].metadata == {"links": 3}
