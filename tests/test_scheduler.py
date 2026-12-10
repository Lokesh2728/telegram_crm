"""Integration tests for Scheduled Background Jobs (Phase 8)."""

from unittest.mock import AsyncMock
import pytest

from app.managers.scheduler_manager import get_scheduler_manager


@pytest.mark.asyncio
async def test_upsert_and_list_scheduled_jobs(
    async_client,
):
    """Test POST /api/v1/jobs and GET /api/v1/jobs."""
    # Create Job
    create_resp = await async_client.post(
        "/api/v1/jobs",
        json={
            "job_name": "auto_sync_channel_requests",
            "interval_seconds": 120,
            "is_enabled": True,
            "parameters": {"auto_approve": True},
        },
    )
    assert create_resp.status_code == 200
    job_data = create_resp.json()["data"]
    assert job_data["job_name"] == "auto_sync_channel_requests"
    assert job_data["interval_seconds"] == 120
    assert job_data["is_enabled"] is True

    # List Jobs
    list_resp = await async_client.get("/api/v1/jobs")
    assert list_resp.status_code == 200
    jobs = list_resp.json()["data"]["items"]
    assert any(j["job_name"] == "auto_sync_channel_requests" for j in jobs)


@pytest.mark.asyncio
async def test_toggle_scheduled_job(
    async_client,
):
    """Test POST /api/v1/jobs/{job_name}/toggle."""
    # Create job
    await async_client.post(
        "/api/v1/jobs",
        json={
            "job_name": "auto_post_sync_job",
            "interval_seconds": 300,
            "is_enabled": True,
        },
    )

    # Pause it
    pause_resp = await async_client.post(
        "/api/v1/jobs/auto_post_sync_job/toggle",
        json={"enabled": False},
    )
    assert pause_resp.status_code == 200
    assert pause_resp.json()["data"]["is_enabled"] is False
    assert pause_resp.json()["data"]["status"] == "paused"

    # Resume it
    resume_resp = await async_client.post(
        "/api/v1/jobs/auto_post_sync_job/toggle",
        json={"enabled": True},
    )
    assert resume_resp.status_code == 200
    assert resume_resp.json()["data"]["is_enabled"] is True
    assert resume_resp.json()["data"]["status"] == "idle"


@pytest.mark.asyncio
async def test_trigger_scheduled_job_now(
    async_client,
):
    """Test POST /api/v1/jobs/{job_name}/trigger."""
    scheduler = get_scheduler_manager()
    dummy_handler = AsyncMock(return_value=None)
    scheduler.register_handler("test_quick_task", dummy_handler)

    # Trigger it
    trigger_resp = await async_client.post("/api/v1/jobs/test_quick_task/trigger")
    assert trigger_resp.status_code == 200
    data = trigger_resp.json()["data"]
    assert data["job_name"] == "test_quick_task"
    assert data["success"] is True
    assert data["duration_seconds"] >= 0.0

    dummy_handler.assert_awaited_once()

