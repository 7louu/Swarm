import pytest
import logging
from unittest.mock import MagicMock
from swarm.finetuning.adapter_manager import AdapterManager


ADAPTER_PATH = "src/swarm/finetuning/adapters"


# ============================================================
# Integration Tests (real GPU)
# ============================================================


class TestLoadAdapterIntegration:

    def test_load_adapter_returns_peft_model(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        result = am.load_adapter("v3")
        assert result is not None

    def test_load_adapter_sets_active_model(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        am.load_adapter("v3")
        assert am.active_model is not None

    def test_loaded_adapter_appears_in_active_adapters(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        am.load_adapter("v3")
        assert "v3" in am.list_active_adapters()

    def test_loaded_adapter_appears_in_loaded_adapters(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        am.load_adapter("v3")
        assert "v3" in am.list_loaded_adapters()


class TestHotSwapAdapterIntegration:

    def test_hot_swap_changes_active_adapter(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        am.load_adapter("v1")
        am.hot_swap_adapter("v3")
        assert "v3" in am.list_active_adapters()

    def test_hot_swap_keeps_both_loaded(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        am.load_adapter("v1")
        am.hot_swap_adapter("v3")
        loaded = am.list_loaded_adapters()
        assert "v1" in loaded
        assert "v3" in loaded


class TestUnloadAdapterIntegration:

    def test_unloaded_adapter_removed_from_loaded(self, llm_service):
        am = AdapterManager(
            adapter_output_save_path=ADAPTER_PATH,
            base_model=llm_service.model
        )
        am.load_adapter("v3")
        am.unload_adapter("v3")
        assert "v3" not in am.list_loaded_adapters()


# ============================================================
# Logic Tests (mocked, no GPU)
# ============================================================


class TestListAvailableAdapters:

    def test_valid_adapters_are_included(self, tmp_path):
        adapter_dir = tmp_path / "my_adapter"
        adapter_dir.mkdir()
        (adapter_dir / "adapter_config.json").write_text("{}")
        (adapter_dir / "adapter_model.safetensors").write_bytes(b"\x00")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert "my_adapter" in am.list_available_adapters()

    def test_incomplete_adapters_are_excluded(self, tmp_path):
        adapter_dir = tmp_path / "incomplete"
        adapter_dir.mkdir()
        (adapter_dir / "adapter_config.json").write_text("{}")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert "incomplete" not in am.list_available_adapters()

    def test_incomplete_adapter_logs_warning(self, tmp_path, caplog):
        adapter_dir = tmp_path / "bad_adapter"
        adapter_dir.mkdir()
        (adapter_dir / "only_one_file.json").write_text("{}")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        with caplog.at_level(logging.WARNING):
            am.list_available_adapters()
        assert "bad_adapter" in caplog.text
        assert "missing files" in caplog.text

    def test_empty_directory_excluded(self, tmp_path):
        adapter_dir = tmp_path / "empty"
        adapter_dir.mkdir()

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert "empty" not in am.list_available_adapters()

    def test_non_directory_files_ignored(self, tmp_path):
        (tmp_path / "random_file.txt").write_text("not a directory")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert "random_file.txt" not in am.list_available_adapters()

    def test_nonexistent_path_returns_empty_list(self):
        am = AdapterManager(
            adapter_output_save_path="/nonexistent/path",
            base_model=MagicMock()
        )
        assert am.list_available_adapters() == []

    def test_multiple_valid_adapters(self, tmp_path):
        for name in ["adapter_a", "adapter_b", "adapter_c"]:
            d = tmp_path / name
            d.mkdir()
            (d / "config.json").write_text("{}")
            (d / "model.bin").write_bytes(b"\x00")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        available = am.list_available_adapters()
        assert len(available) == 3
        assert set(available) == {"adapter_a", "adapter_b", "adapter_c"}


class TestCheckAvailableAdapter:

    def test_returns_true_for_valid_adapter(self, tmp_path):
        adapter_dir = tmp_path / "valid"
        adapter_dir.mkdir()
        (adapter_dir / "config.json").write_text("{}")
        (adapter_dir / "model.bin").write_bytes(b"\x00")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert am.check_available_adapter("valid") is True

    def test_returns_false_for_incomplete_adapter(self, tmp_path):
        adapter_dir = tmp_path / "incomplete"
        adapter_dir.mkdir()
        (adapter_dir / "config.json").write_text("{}")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert am.check_available_adapter("incomplete") is False

    def test_returns_false_for_nonexistent_adapter(self, tmp_path):
        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        assert am.check_available_adapter("does_not_exist") is False


class TestLoadAdapterErrors:

    def test_nonexistent_adapter_raises_file_not_found(self, tmp_path):
        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        with pytest.raises(FileNotFoundError, match="not found"):
            am.load_adapter("nonexistent")

    def test_error_message_includes_available_adapters(self, tmp_path):
        adapter_dir = tmp_path / "existing"
        adapter_dir.mkdir()
        (adapter_dir / "config.json").write_text("{}")
        (adapter_dir / "model.bin").write_bytes(b"\x00")

        am = AdapterManager(
            adapter_output_save_path=str(tmp_path),
            base_model=MagicMock()
        )
        with pytest.raises(FileNotFoundError, match="existing"):
            am.load_adapter("nonexistent")


class TestUnloadAdapterEdgeCases:

    def test_no_active_model_logs_warning(self, caplog):
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock()
        )
        am.active_model = None

        with caplog.at_level(logging.WARNING):
            am.unload_adapter("v3")
        assert "No active PeftModel" in caplog.text

    def test_no_active_model_does_not_raise(self):
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock()
        )
        am.active_model = None
        am.unload_adapter("v3")

    def test_with_active_model_calls_delete_adapter(self):
        mock_model = MagicMock()
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock(),
            active_model=mock_model
        )

        am.unload_adapter("v3")
        mock_model.delete_adapter.assert_called_once_with("v3")


class TestHotSwapAdapterEdgeCases:

    def test_no_active_model_logs_warning(self, caplog):
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock()
        )
        am.active_model = None

        with caplog.at_level(logging.WARNING):
            am.hot_swap_adapter("v3")
        assert "No active PeftModel" in caplog.text

    def test_no_active_model_does_not_raise(self):
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock()
        )
        am.active_model = None
        am.hot_swap_adapter("v3")

    def test_already_loaded_adapter_only_calls_set(self):
        mock_model = MagicMock()
        mock_model.peft_config = {"v3": MagicMock()}

        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock(),
            active_model=mock_model
        )

        am.hot_swap_adapter("v3")
        mock_model.set_adapter.assert_called_once_with("v3")
        mock_model.load_adapter.assert_not_called()

    def test_not_loaded_adapter_loads_then_sets(self):
        mock_model = MagicMock()
        mock_model.peft_config = {"v1": MagicMock()}

        am = AdapterManager(
            adapter_output_save_path="/fake/path",
            base_model=MagicMock(),
            active_model=mock_model
        )

        am.hot_swap_adapter("v3")
        mock_model.load_adapter.assert_called_once()
        mock_model.set_adapter.assert_called_once_with("v3")


class TestListLoadedAdapters:

    def test_no_active_model_returns_empty(self):
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock()
        )
        assert am.list_loaded_adapters() == []

    def test_with_active_model_returns_peft_config_keys(self):
        mock_model = MagicMock()
        mock_model.peft_config = {"v1": MagicMock(), "v3": MagicMock()}

        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock(),
            active_model=mock_model
        )
        result = am.list_loaded_adapters()
        assert set(result) == {"v1", "v3"}


class TestListActiveAdapters:

    def test_no_active_model_returns_empty(self):
        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock()
        )
        assert am.list_active_adapters() == []

    def test_with_active_model_returns_active_adapters(self):
        mock_model = MagicMock()
        mock_model.active_adapters = ["v3"]

        am = AdapterManager(
            adapter_output_save_path="/fake",
            base_model=MagicMock(),
            active_model=mock_model
        )
        assert am.list_active_adapters() == ["v3"]
