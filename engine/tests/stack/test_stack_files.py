"""compose.yaml and the settings script: only this computer, no clash with other projects, nothing secret in git."""

import json
import re
import resource
import shutil
import signal
import subprocess

import pytest

from conftest import REPO

TAKEN = {"3000", "5432", "8000", "8001"}  # OpsAgent and its helpdesk
ONE_SHOT = {"migrate"}


@pytest.fixture(scope="module")
def stack():
    out = subprocess.run(
        ["docker", "compose", "--env-file", ".env.example", "config", "--format", "json"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)


def test_services(stack):
    assert {"postgres", "redis", "migrate", "engine"} <= set(stack["services"])


def test_the_auditor_and_the_dashboard_start_with_the_rest(stack):
    """Issue 4: one command starts them too, after the tables exist and with their own database logins."""
    for name in ("auditor", "dashboard"):
        service = stack["services"][name]
        assert service["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
        assert f"//sentinel_{name}:" in service["environment"]["DATABASE_URL"]
    assert [p["published"] for p in stack["services"]["auditor"]["ports"]] == ["8101"]
    assert [p["published"] for p in stack["services"]["dashboard"]["ports"]] == ["3100"]


def test_a_groq_key_is_optional(stack):
    assert stack["services"]["auditor"]["environment"]["GROQ_API_KEY"] == ""


def test_only_the_step_that_builds_the_database_gets_the_app_key(stack):
    """It keeps the key's hash there. Not even the engine gets the key itself (FR-001). Without it the stack doesn't start."""
    assert [name for name, s in stack["services"].items() if "SENTINEL_APP_KEY" in s.get("environment", {})] == ["migrate"]
    text = (REPO / "compose.yaml").read_text()
    assert "SENTINEL_APP_KEY: ${SENTINEL_APP_KEY:?" in text


def test_only_the_engine_gets_the_key_that_signs_models(stack):
    """Whoever else has it could write a model that the engine opens (D-087). Without it the stack doesn't start."""
    assert [name for name, s in stack["services"].items() if "MODEL_SIGNING_KEY" in s.get("environment", {})] == ["engine"]
    assert "MODEL_SIGNING_KEY: ${MODEL_SIGNING_KEY:?" in (REPO / "compose.yaml").read_text()


def test_only_the_dashboard_is_told_where_the_engine_is(stack):
    """For the console that tries a test key (issue 60). It gets no app key."""
    assert stack["services"]["dashboard"]["environment"]["SENTINEL_ENGINE_URL"] == "http://engine:8000"
    assert "SENTINEL_ENGINE_URL" not in stack["services"]["auditor"]["environment"]


def test_ports_are_open_on_this_computer_only(stack):
    ports = [p for s in stack["services"].values() for p in s.get("ports", [])]
    assert ports
    assert all(p["host_ip"] == "127.0.0.1" for p in ports)
    assert not TAKEN & {p["published"] for p in ports}


def test_every_service_has_a_memory_limit(stack):
    limits = {name: int(s.get("mem_limit", 0)) for name, s in stack["services"].items()}
    assert all(limits.values()), limits
    assert sum(limits.values()) <= 3 * 1024**3  # SC-002


def test_long_running_services_have_health_checks(stack):
    for name, service in stack["services"].items():
        assert name in ONE_SHOT or service.get("healthcheck"), name


def test_images_have_exact_versions(stack):
    images = [s["image"] for s in stack["services"].values() if "build" not in s]
    images += re.findall(r"^FROM (\S+)", (REPO / "engine" / "Dockerfile").read_text(), re.M)
    assert images
    for image in images:
        assert re.search(r":\d+\.\d+\.\d+", image), image


@pytest.mark.parametrize("folder", ["auditor/api", "auditor/dashboard"])
def test_the_auditors_images_have_exact_versions(folder):
    images = re.findall(r"^FROM (\S+)", (REPO / folder / "Dockerfile").read_text(), re.M)
    assert images
    for image in images:
        assert re.search(r":\d+\.\d+\.\d+", image), image


def test_data_is_in_named_volumes(stack):
    for name in ("postgres", "redis"):
        assert [v["type"] for v in stack["services"][name]["volumes"]].count("volume") == 1


def test_create_env(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / ".env.example", tmp_path)
    shutil.copy(REPO / "scripts" / "create-env.sh", tmp_path / "scripts")
    run = lambda: subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True)

    assert run().returncode == 0
    made = tmp_path / ".env"
    text = made.read_text()
    passwords = re.findall(r"^\w+_PASSWORD=(.*)$", text, re.M)
    assert len(passwords) == len(set(passwords)) == 5
    assert all(len(p) >= 32 and p.isalnum() for p in passwords)
    [key] = re.findall(r"^SENTINEL_APP_KEY=(.*)$", text, re.M)
    assert len(key) >= 32 and key.isalnum() and key not in passwords
    [signs] = re.findall(r"^MODEL_SIGNING_KEY=(.*)$", text, re.M)
    assert len(signs) >= 32 and signs.isalnum() and signs not in [*passwords, key]
    assert made.stat().st_mode & 0o777 == 0o600

    assert run().returncode != 0
    assert made.read_text() == text


def test_create_env_adds_what_an_older_env_misses(tmp_path):
    """A setting that came later is added; the passwords the database was made with stay."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / ".env.example", tmp_path)
    shutil.copy(REPO / "scripts" / "create-env.sh", tmp_path / "scripts")
    old = "POSTGRES_PASSWORD=kept\nREDIS_PASSWORD=also-kept"  # no new line at the end
    (tmp_path / ".env").write_text(old)

    done = subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True)
    assert done.returncode == 0
    text = (tmp_path / ".env").read_text()
    assert text.startswith(old + "\n")
    names = lambda t: sorted(re.findall(r"^(\w+)=", t, re.M))
    assert names(text) == names((REPO / ".env.example").read_text())
    assert "change-me" not in text
    assert "kept" not in done.stdout + done.stderr


@pytest.mark.parametrize("empty", ["SENTINEL_APP_KEY=", 'SENTINEL_APP_KEY=""', "SENTINEL_APP_KEY=  ", "SENTINEL_APP_KEY=change-me"])
def test_create_env_fills_an_empty_key(tmp_path, empty):
    """Compose says "run scripts/create-env.sh first" for an empty key, so that one step must be enough."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / ".env.example", tmp_path)
    shutil.copy(REPO / "scripts" / "create-env.sh", tmp_path / "scripts")
    run = lambda: subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True)
    assert run().returncode == 0
    made = tmp_path / ".env"
    before = made.read_text()
    [line] = re.findall(r"^SENTINEL_APP_KEY=.*$", before, re.M)
    made.write_text(before.replace(line, empty))

    done = run()
    assert done.returncode == 0, done.stderr
    [key] = re.findall(r"^SENTINEL_APP_KEY=(.*)$", made.read_text(), re.M)
    assert len(key) == 48 and key.isalnum() and key not in line
    assert made.read_text().replace(key, "") == before.replace(line, "SENTINEL_APP_KEY=")  # nothing else changed
    assert made.stat().st_mode & 0o777 == 0o600
    assert key not in done.stdout + done.stderr


def old_env(tmp_path, change=lambda text: text):
    """A copy of the script with an .env that someone copied by hand: every password really is change-me. The app key is missing."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / ".env.example", tmp_path)
    shutil.copy(REPO / "scripts" / "create-env.sh", tmp_path / "scripts")
    text = change(re.sub(r"^SENTINEL_APP_KEY=.*\n", "", (REPO / ".env.example").read_text(), flags=re.M))
    (tmp_path / ".env").write_text(text)
    return tmp_path / ".env", text


@pytest.mark.parametrize("change", [lambda t: t, lambda t: t + "SENTINEL_APP_KEY=\n", lambda t: t + "\n\n", lambda t: t.rstrip("\n")],
                         ids=["key missing", "key empty", "empty lines at the end", "no line break at the end"])
def test_create_env_keeps_passwords_that_really_are_change_me(tmp_path, change):
    env, before = old_env(tmp_path, change)
    env.chmod(0o644)
    done = subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    after = env.read_text()
    [key] = re.findall(r"^SENTINEL_APP_KEY=(.+)$", after, re.M)
    assert len(key) == 48 and key not in done.stdout + done.stderr
    if "SENTINEL_APP_KEY=" in before:
        assert after.replace(key, "") == before
    else:
        assert after.startswith(before)
        assert re.findall(r"^\w+=", after[len(before):], re.M) == ["SENTINEL_APP_KEY="]
    assert "change-me" in done.stderr and "POSTGRES_PASSWORD" in done.stderr  # a warning
    assert env.stat().st_mode & 0o777 == 0o600
    assert sorted(f.name for f in tmp_path.iterdir()) == [".env", ".env.example", "scripts"]


def test_create_env_loses_nothing_when_the_disk_is_full(tmp_path):
    env, before = old_env(tmp_path, lambda t: t + "SENTINEL_APP_KEY=\n")

    def no_room():  # every write to a file fails, as on a full disk
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))

    done = subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True, preexec_fn=no_room, restore_signals=False)
    assert done.returncode != 0
    assert env.read_text() == before


def test_create_env_does_not_make_up_a_password_for_an_old_database(tmp_path):
    """The database was made with the old password, so a new one would not fit it."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / ".env.example", tmp_path)
    shutil.copy(REPO / "scripts" / "create-env.sh", tmp_path / "scripts")
    run = lambda: subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True)
    assert run().returncode == 0
    made = tmp_path / ".env"
    broken = re.sub(r"^REDIS_PASSWORD=.*$", "REDIS_PASSWORD=", made.read_text(), flags=re.M)
    made.write_text(broken)
    done = run()
    assert done.returncode != 0 and "REDIS_PASSWORD" in done.stderr
    assert made.read_text() == broken


@pytest.mark.parametrize("path", [".env", ".env.new", "engine/.env", "engine/assets/GeoLite2-City.mmdb"])
def test_private_files_are_ignored_by_git(path):
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO).returncode == 0
