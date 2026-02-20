import json
import logging
from jsonschema import validate, ValidationError
from datasets import Dataset

dataset_schema = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "Generated schema for Root",
    "type": "object",
    "properties": {
        "messages": {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
            "role": {
                "enum": ["system", "user", "assistant"]
            },
            "content": {
                "type": "string"
            }
            },
            "required": [
            "role",
            "content"
            ]
        }
        }
    },
    "required": [
        "messages"
    ]
}

class DatasetHandler():
    def __init__(self, dataset_path: str):
        self.dataset_path = dataset_path

    def load_dataset(self) -> Dataset:
        try:
            with open(self.dataset_path, 'r', encoding='utf-8') as f:
                dataset = []
                for line_number, line in enumerate(f, start=1):
                    entry = json.loads(line)

                    validate(instance=entry, schema=dataset_schema)

                    dataset.append(entry)

                return Dataset.from_list(dataset)

        except FileNotFoundError as e:
            logging.error(f"Dataset file not found: {e}")
            raise FileNotFoundError(f"Dataset file not found: {e}")
        except json.JSONDecodeError as e:
            logging.error(f"Line {line_number}: Error parsing JSON: {e}")
            raise json.JSONDecodeError(f"Line {line_number}: Error parsing JSON: {e}", e.doc, e.pos)
        except ValidationError as e:
            logging.error(f"Line {line_number}: Dataset entry does not conform to schema: {e}")
            raise ValidationError(f"Line {line_number}: Dataset entry does not conform to schema: {e}")

    def split_dataset(self, eval_ratio: float = 0.1, shuffle: bool = True, seed: int = 42) -> Dataset:
        dataset = self.load_dataset()

        if eval_ratio <= 0 or eval_ratio >= 1:
            raise ValueError("eval_ratio must be between 0 and 1")

        if dataset.num_rows < 2:
            raise ValueError("Dataset must contain at least 2 samples to perform a split")

        if dataset.num_rows * eval_ratio < 1:
            raise ValueError("eval_ratio is too small for the dataset size, resulting in an empty evaluation set")

        if shuffle:
            dataset = dataset.shuffle(seed=seed)
            split_dataset = dataset.train_test_split(test_size=eval_ratio, seed=seed)

            return split_dataset['train'], split_dataset['test']

        split_dataset = dataset.train_test_split(test_size=eval_ratio, shuffle=False)
        return split_dataset['train'], split_dataset['test']
