import unittest
import json
import os

class TestEnterpriseAgent(unittest.TestCase):
    def setUp(self):
        # Load the golden dataset
        dataset_path = "tests/eval/dataset.json"
        if os.path.exists(dataset_path):
            with open(dataset_path, "r") as f:
                self.dataset = json.load(f)
        else:
            self.dataset = {"test_cases": []}

    def test_dataset_loading(self):
        """Verify that the evaluation dataset loads correctly."""
        self.assertIsNotNone(self.dataset)
        self.assertIn("test_cases", self.dataset)

    def test_evaluate_cases(self):
        """Verify the test cases have required structural fields."""
        for case in self.dataset.get("test_cases", []):
            self.assertIn("input", case)
            self.assertIn("expected", case)
            self.assertIn("session_id", case["input"])

if __name__ == "__main__":
    unittest.main()
