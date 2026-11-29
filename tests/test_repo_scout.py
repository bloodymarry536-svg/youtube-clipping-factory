"""Regression tests for conservative zero-cost repository eligibility."""
from scripts.repo_scout import is_free_repo


def repository(**overrides):
    repo = {
        "name": "local-video-tool",
        "description": "Self-hosted text-to-video toolkit",
        "homepage": "",
        "topics": ["text-to-video", "local-inference"],
        "license": {"spdx_id": "MIT"},
        "archived": False,
    }
    repo.update(overrides)
    return repo


def test_accepts_active_mit_local_project():
    assert is_free_repo(repository(), "Run inference locally with Python and FFmpeg.")


def test_accepts_apache_two_project():
    assert is_free_repo(repository(license={"spdx_id": "Apache-2.0"}))


def test_rejects_unlicensed_or_nonpermissive_project():
    assert not is_free_repo(repository(license={"spdx_id": "GPL-3.0"}))
    assert not is_free_repo(repository(license=None))


def test_rejects_archived_project():
    assert not is_free_repo(repository(archived=True))


def test_rejects_paid_only_hosted_service_from_description():
    assert not is_free_repo(repository(description="Paid-only hosted text-to-video service"))


def test_rejects_paid_only_requirement_in_readme():
    assert not is_free_repo(repository(), "A subscription is required to use this service.")


def test_rejects_commercial_api_wrapper():
    assert not is_free_repo(
        repository(name="commercial-api-wrapper", description="Thin wrapper for paid cloud API"),
        "Requires a commercial API account.",
    )


def test_does_not_reject_generic_api_or_cloud_mentions():
    assert is_free_repo(
        repository(description="Open source API for self-hosted cloud video workflows"),
        "The API is local and does not require a hosted service.",
    )
