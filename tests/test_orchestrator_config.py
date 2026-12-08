import tempfile
from pathlib import Path

import pytest

from orchestrator.config import ExperimentConfig, KeyMode, load_config

pytestmark = pytest.mark.unit


class TestExperimentConfigDefaults:
    def test_default_values(self):
        config = ExperimentConfig()
        assert config.server_url == "http://localhost:8000"
        assert config.key_mode == KeyMode.UNIQUE
        assert config.num_files == 10
        assert config.shared_key_name == "master"
        assert config.key_size == 32
        assert config.seed == 42
        assert config.output_dir == "results"
        assert config.algorithm == "AES-256-GCM"
        assert config.num_workers == 1
        assert config.latency_ms == 0

    def test_custom_values(self):
        config = ExperimentConfig(
            server_url="http://example.com:9000",
            key_mode=KeyMode.SHARED,
            num_files=500,
            shared_key_name="team_key",
            key_size=64,
            output_dir="/tmp/results",
        )
        assert config.server_url == "http://example.com:9000"
        assert config.key_mode == KeyMode.SHARED
        assert config.num_files == 500
        assert config.shared_key_name == "team_key"
        assert config.key_size == 64

    def test_frozen(self):
        config = ExperimentConfig()
        with pytest.raises(AttributeError):
            config.num_files = 50


class TestExperimentConfigValidation:
    def test_num_files_must_be_positive(self):
        with pytest.raises(ValueError, match="num_files"):
            ExperimentConfig(num_files=0)

    def test_key_size_must_be_32_or_64(self):
        with pytest.raises(ValueError, match="key_size"):
            ExperimentConfig(key_size=16)

    def test_seed_must_be_non_negative(self):
        with pytest.raises(ValueError, match="seed"):
            ExperimentConfig(seed=-1)

    def test_file_size_must_be_non_negative(self):
        with pytest.raises(ValueError, match="file_size_bytes"):
            ExperimentConfig(file_size_bytes=-1)

    def test_num_workers_must_be_positive(self):
        with pytest.raises(ValueError, match="num_workers"):
            ExperimentConfig(num_workers=0)

    def test_latency_must_be_non_negative(self):
        with pytest.raises(ValueError, match="latency_ms"):
            ExperimentConfig(latency_ms=-5)

    def test_server_url_must_not_be_empty(self):
        with pytest.raises(ValueError, match="server_url"):
            ExperimentConfig(server_url="")


class TestLoadConfig:
    def _write_yaml(self, content: str) -> Path:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False)
        f.write(content)
        f.close()
        return Path(f.name)

    def test_load_minimal_config(self):
        path = self._write_yaml("num_files: 50\n")
        config = load_config(path)
        assert config.num_files == 50
        assert config.key_mode == KeyMode.UNIQUE
        assert config.server_url == "http://localhost:8000"

    def test_load_shared_mode(self):
        path = self._write_yaml('key_mode: "shared"\nshared_key_name: "team_alpha"\n')
        config = load_config(path)
        assert config.key_mode == KeyMode.SHARED
        assert config.shared_key_name == "team_alpha"

    def test_load_key_size(self):
        path = self._write_yaml("key_size: 64\n")
        config = load_config(path)
        assert config.key_size == 64

    def test_load_ignores_unknown_keys(self):
        path = self._write_yaml("num_files: 20\nsome_future_field: true\n")
        config = load_config(path)
        assert config.num_files == 20

    def test_load_nonexistent_file(self):
        with pytest.raises(FileNotFoundError):
            load_config("/does/not/exist.yaml")

    def test_load_invalid_yaml_content(self):
        path = self._write_yaml("just a string")
        with pytest.raises(ValueError, match="YAML mapping"):
            load_config(path)

    def test_load_example_config(self):
        """Verify the shipped example config loads without error."""
        path = (
            Path(__file__).resolve().parents[1] / "experiments" / "example_config.yaml"
        )
        if path.exists():
            config = load_config(path)
            assert config.num_files == 100


class TestLoadConfigEnvOverride:
    def _write_yaml(self, content: str) -> Path:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False)
        f.write(content)
        f.close()
        return Path(f.name)

    def test_key_server_url_overrides_yaml(self, monkeypatch):
        monkeypatch.setenv("KEY_SERVER_URL", "http://server:8000")
        path = self._write_yaml('server_url: "http://localhost:8000"\nnum_files: 5\n')
        config = load_config(path)
        assert config.server_url == "http://server:8000"
        assert config.num_files == 5

    def test_key_server_url_overrides_default(self, monkeypatch):
        monkeypatch.setenv("KEY_SERVER_URL", "http://otherhost:9999")
        path = self._write_yaml("num_files: 5\n")
        config = load_config(path)
        assert config.server_url == "http://otherhost:9999"

    def test_unset_key_server_url_keeps_yaml_value(self, monkeypatch):
        monkeypatch.delenv("KEY_SERVER_URL", raising=False)
        path = self._write_yaml('server_url: "http://yaml-host:1234"\nnum_files: 5\n')
        config = load_config(path)
        assert config.server_url == "http://yaml-host:1234"

    def test_empty_key_server_url_is_ignored(self, monkeypatch):
        monkeypatch.setenv("KEY_SERVER_URL", "")
        path = self._write_yaml('server_url: "http://yaml-host:1234"\nnum_files: 5\n')
        config = load_config(path)
        assert config.server_url == "http://yaml-host:1234"
