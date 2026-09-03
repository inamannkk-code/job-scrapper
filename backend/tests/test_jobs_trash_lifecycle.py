import pytest
from app.models.job import Job, JobStatus
from app.models.workspace import Workspace


@pytest.mark.asyncio
async def test_job_trash_soft_delete_and_restore(db_session):
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    job = Job(
        workspace_id=ws.id,
        title="Tax Associate",
        company="PwC",
        hiring_company="PwC",
        apply_url="https://example.com/apply/1",
        status=JobStatus.INBOX,
        dedup_hash="hash_tax_assoc_1",
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    assert job.status == JobStatus.INBOX

    # Move to trash
    job.status = JobStatus.TRASH
    await db_session.commit()
    await db_session.refresh(job)
    assert job.status == JobStatus.TRASH

    # Restore
    job.status = JobStatus.INBOX
    await db_session.commit()
    await db_session.refresh(job)
    assert job.status == JobStatus.INBOX

    # Permanent delete
    await db_session.delete(job)
    await db_session.commit()

    deleted = await db_session.get(Job, job.id)
    assert deleted is None
