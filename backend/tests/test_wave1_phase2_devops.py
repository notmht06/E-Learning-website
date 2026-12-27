# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 Item 11 checks: log rotation, manual deploy.yml, and restore script contract."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_compose_files_have_log_rotation_on_all_services():
    for fname, expected_count in (("docker-compose.4gb.yml", 6), ("docker-compose.prod.yml", 10)):
        text = (ROOT / fname).read_text(encoding="utf-8")
        assert 'max-size: "10m"' in text
        assert 'max-file: "3"' in text
        assert text.count("logging: *default-logging") == expected_count, (
            f"{fname} expected {expected_count} services with log rotation"
        )
        assert "S3_BUCKET_NAME:" in text


def test_deploy_workflow_is_manual_only_and_forbids_tofu_keyscan():
    text = (ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in text
    assert "workflow_run:" not in text
    assert "ssh-keyscan -p" not in text
    assert "SSH_KNOWN_HOSTS" in text


def test_restore_script_exists_and_verifies_gzip_and_confirmation():
    script = (ROOT / "scripts/restore_production.sh").read_text(encoding="utf-8")
    assert "gzip -t" in script
    assert "ON_ERROR_STOP=1" in script
    assert "Type RESTORE to continue" in script
    assert "DROP SCHEMA IF EXISTS public CASCADE" in script
