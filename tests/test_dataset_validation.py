import pytest
import json
import os
from swarm.finetuning.dataset import DatasetHandler

DATASETS_ROOT = os.path.join(os.path.dirname(__file__), "..", "src", "swarm", "finetuning", "datasets")
VALID_ROLES = {"system", "user", "assistant"}
MIN_TRAIN_EXAMPLES = 100
MIN_EVAL_EXAMPLES = 20


# ============================================================
# Dynamic dataset discovery
# ============================================================

def discover_datasets():
    """Scan the datasets directory and return all (agent_name, train_path, eval_path) tuples."""
    datasets = []
    if not os.path.exists(DATASETS_ROOT):
        return datasets
    for agent_name in os.listdir(DATASETS_ROOT):
        agent_dir = os.path.join(DATASETS_ROOT, agent_name)
        if not os.path.isdir(agent_dir):
            continue
        train_path = os.path.join(agent_dir, "train.jsonl")
        eval_path = os.path.join(agent_dir, "test.jsonl")
        if os.path.exists(train_path) and os.path.exists(eval_path):
            datasets.append((agent_name, train_path, eval_path))
    return datasets


def discover_all_jsonl_files():
    """Return all (agent_name, split_name, path) for parametrizing across every file."""
    files = []
    for agent_name, train_path, eval_path in discover_datasets():
        files.append((agent_name, "train", train_path))
        files.append((agent_name, "eval", eval_path))
    return files


DISCOVERED_DATASETS = discover_datasets()
DISCOVERED_FILES = discover_all_jsonl_files()


def _load_conversations(path):
    conversations = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                conversations.append(json.loads(line))
    return conversations


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture(params=DISCOVERED_FILES, ids=[f"{agent}/{split}" for agent, split, _ in DISCOVERED_FILES])
def jsonl_path(request):
    """Yields (agent_name, split_name, path) for each dataset file."""
    return request.param


@pytest.fixture(params=DISCOVERED_FILES, ids=[f"{agent}/{split}" for agent, split, _ in DISCOVERED_FILES])
def raw_conversations(request):
    """Load all conversations as raw dicts from a JSONL file."""
    _, _, path = request.param
    return _load_conversations(path)


# ============================================================
# 1. File & loading tests
# ============================================================

class TestDatasetLoading:

    @pytest.mark.parametrize(
        "agent_name, train_path, eval_path",
        DISCOVERED_DATASETS,
        ids=[agent for agent, _, _ in DISCOVERED_DATASETS],
    )
    def test_both_files_exist(self, agent_name, train_path, eval_path):
        assert os.path.exists(train_path), f"{agent_name}: train.jsonl not found"
        assert os.path.exists(eval_path), f"{agent_name}: test.jsonl not found"

    def test_load_dataset_returns_dataset(self, jsonl_path):
        agent_name, split_name, path = jsonl_path
        handler = DatasetHandler(path)
        dataset = handler.load_dataset()
        assert dataset is not None, f"{agent_name}/{split_name}: load_dataset returned None"
        assert dataset.num_rows > 0, f"{agent_name}/{split_name}: dataset is empty"

    def test_dataset_has_messages_column(self, jsonl_path):
        _, _, path = jsonl_path
        handler = DatasetHandler(path)
        dataset = handler.load_dataset()
        assert "messages" in dataset.column_names

    @pytest.mark.parametrize(
        "agent_name, train_path, eval_path",
        DISCOVERED_DATASETS,
        ids=[agent for agent, _, _ in DISCOVERED_DATASETS],
    )
    def test_train_has_minimum_examples(self, agent_name, train_path, eval_path):
        handler = DatasetHandler(train_path)
        dataset = handler.load_dataset()
        assert dataset.num_rows >= MIN_TRAIN_EXAMPLES, (
            f"{agent_name}: train set too small ({dataset.num_rows} examples, need {MIN_TRAIN_EXAMPLES})"
        )

    @pytest.mark.parametrize(
        "agent_name, train_path, eval_path",
        DISCOVERED_DATASETS,
        ids=[agent for agent, _, _ in DISCOVERED_DATASETS],
    )
    def test_eval_has_minimum_examples(self, agent_name, train_path, eval_path):
        handler = DatasetHandler(eval_path)
        dataset = handler.load_dataset()
        assert dataset.num_rows >= MIN_EVAL_EXAMPLES, (
            f"{agent_name}: eval set too small ({dataset.num_rows} examples, need {MIN_EVAL_EXAMPLES})"
        )


# ============================================================
# 2. Schema validation tests
# ============================================================

class TestSchemaValidation:

    def test_every_entry_has_messages_key(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            assert "messages" in conv, f"Conversation {i+1} missing 'messages' key"

    def test_messages_is_a_list(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            assert isinstance(conv["messages"], list), f"Conversation {i+1}: 'messages' is not a list"

    def test_every_message_has_role_and_content(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            for j, msg in enumerate(conv["messages"]):
                assert "role" in msg, f"Conversation {i+1}, message {j+1}: missing 'role'"
                assert "content" in msg, f"Conversation {i+1}, message {j+1}: missing 'content'"

    def test_roles_are_valid(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            for j, msg in enumerate(conv["messages"]):
                assert msg["role"] in VALID_ROLES, (
                    f"Conversation {i+1}, message {j+1}: invalid role '{msg['role']}'"
                )

    def test_content_is_non_empty_string(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            for j, msg in enumerate(conv["messages"]):
                assert isinstance(msg["content"], str), (
                    f"Conversation {i+1}, message {j+1}: content is not a string"
                )
                assert len(msg["content"].strip()) > 0, (
                    f"Conversation {i+1}, message {j+1}: content is empty"
                )


# ============================================================
# 3. Conversation structure tests
# ============================================================

class TestConversationStructure:

    def test_first_message_is_system(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            assert conv["messages"][0]["role"] == "system", (
                f"Conversation {i+1}: first message role is '{conv['messages'][0]['role']}', expected 'system'"
            )

    def test_last_message_is_assistant(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            assert conv["messages"][-1]["role"] == "assistant", (
                f"Conversation {i+1}: last message role is '{conv['messages'][-1]['role']}', expected 'assistant'"
            )

    def test_minimum_three_messages(self, raw_conversations):
        """Each conversation needs at least: system + user + assistant."""
        for i, conv in enumerate(raw_conversations):
            assert len(conv["messages"]) >= 3, (
                f"Conversation {i+1}: only {len(conv['messages'])} messages, need at least 3"
            )

    def test_roles_alternate_after_system(self, raw_conversations):
        """After the system message, roles should alternate user/assistant."""
        for i, conv in enumerate(raw_conversations):
            messages = conv["messages"]
            non_system = messages[1:]
            for j in range(len(non_system)):
                expected = "user" if j % 2 == 0 else "assistant"
                actual = non_system[j]["role"]
                assert actual == expected, (
                    f"Conversation {i+1}, position {j+2}: expected '{expected}', got '{actual}'"
                )

    def test_only_one_system_message(self, raw_conversations):
        for i, conv in enumerate(raw_conversations):
            system_count = sum(1 for msg in conv["messages"] if msg["role"] == "system")
            assert system_count == 1, (
                f"Conversation {i+1}: has {system_count} system messages, expected 1"
            )