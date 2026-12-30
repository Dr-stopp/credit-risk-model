"""Tests for the file check. The keys here are made up.

They are written in two halves so that the check doesn't refuse this file.
"""

import pytest

import check_files

CODE = b"def add(a, b):\n    return a + b\n"


@pytest.mark.parametrize("path", ["loans.csv", "data/LOANS.CSV", "loans.csv.gz"])
def test_refuses_data_files(path):
    assert check_files.find_problems(path, b"id,loan_amnt\n1,5000\n")


@pytest.mark.parametrize("path", [".env", "app/.env.local", ".streamlit/secrets.toml"])
def test_refuses_key_files(path):
    assert check_files.find_problems(path, b"")


@pytest.mark.parametrize(
    "line",
    [
        "ghp_" + "a1B2c3D4e5" * 4,
        "AKIA" + "ABCDEFGH12345678",
        "-----BEGIN RSA " + "PRIVATE KEY-----",
        "api_key = " + "'x7Kq92mPzL40vTnB81wY'",
    ],
)
@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_refuses_keys_inside_normal_files(line, encoding):
    assert check_files.find_problems("settings.py", f"x = 1\n{line}\n".encode(encoding))


def test_refuses_files_over_5_mb():
    assert check_files.find_problems("notes.txt", b"a" * (check_files.MAX_BYTES + 1))


@pytest.mark.parametrize("path", ["src/credit_risk/model.py", "README.md", ".env.example"])
def test_accepts_normal_files(path):
    assert check_files.find_problems(path, CODE) == []


def test_every_file_in_the_repository_passes():
    assert check_files.main(staged_only=False) == 0


def test_mac_can_run_the_commit_hook():
    # Mac and Linux skip a hook that isn't marked as a program (mode 100755).
    assert check_files.git("ls-files", "--stage", ".githooks/pre-commit").startswith(b"100755")
