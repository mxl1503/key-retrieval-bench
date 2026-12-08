import pytest

from orchestrator.config import ExperimentConfig, KeyMode
from orchestrator.generate import generate_experiment_data

pytestmark = pytest.mark.unit


class TestGenerateUniqueMode:
    def test_generates_correct_number_of_file_ids(self):
        config = ExperimentConfig(num_files=25)
        data = generate_experiment_data(config)
        assert len(data.file_ids) == 25

    def test_file_ids_are_sequential(self):
        config = ExperimentConfig(num_files=3)
        data = generate_experiment_data(config)
        assert data.file_ids == ["file_0", "file_1", "file_2"]

    def test_key_ids_match_file_ids(self):
        config = ExperimentConfig(num_files=10)
        data = generate_experiment_data(config)
        assert data.key_ids == data.file_ids

    def test_no_shared_ids_in_unique_mode(self):
        config = ExperimentConfig(key_mode=KeyMode.UNIQUE, num_files=5)
        data = generate_experiment_data(config)
        assert data.shared_ids == []

    def test_key_size_forwarded(self):
        config = ExperimentConfig(key_size=64)
        data = generate_experiment_data(config)
        assert data.key_size == 64


class TestGenerateSharedMode:
    def test_shared_ids_contains_key_name(self):
        config = ExperimentConfig(key_mode=KeyMode.SHARED, num_files=10)
        data = generate_experiment_data(config)
        assert data.shared_ids == ["master"]

    def test_custom_shared_key_name(self):
        config = ExperimentConfig(key_mode=KeyMode.SHARED, shared_key_name="team_alpha")
        data = generate_experiment_data(config)
        assert data.shared_ids == ["team_alpha"]

    def test_no_key_ids_in_shared_mode(self):
        config = ExperimentConfig(key_mode=KeyMode.SHARED, num_files=5)
        data = generate_experiment_data(config)
        assert data.key_ids == []

    def test_still_generates_file_ids(self):
        config = ExperimentConfig(key_mode=KeyMode.SHARED, num_files=15)
        data = generate_experiment_data(config)
        assert len(data.file_ids) == 15
