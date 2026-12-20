import copy
from pathlib import Path
import tempfile
import unittest

from pixerr.engine import ValidationError, canonical, new_workspace, read_json
from scripts.m2_lab import accept, digest, prepare


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.workspace = self.root / "workspace.json"
        settings = read_json(Path(__file__).resolve().parents[1] / "experiments/m2/settings.json")
        self.workspace.write_text(canonical(new_workspace(**settings)))
        self.response = self.root / "response.json"
        self.response_data = {"version": 1, "base_revision": 0,
                              "rows": ["1" + "0" * 31] + ["0" * 32] * 31,
                              "artistic_notes": "synthetic test"}
        self.response.write_text(canonical(self.response_data))
        self.output = self.root / "candidate"

    def prepare_review(self):
        prepare(self.workspace, self.output, response=self.response)
        return digest(canonical(read_json(self.output / "review.json")).encode())

    def test_invalid_row_leaves_state_unchanged(self):
        original = self.workspace.read_bytes()
        bad = copy.deepcopy(self.response_data)
        bad["rows"][24] = "0" * 31
        self.response.write_text(canonical(bad))
        with self.assertRaises(ValidationError):
            self.prepare_review()
        self.assertEqual(self.workspace.read_bytes(), original)
        self.assertFalse(self.output.exists())

    def test_changed_proposal_or_preview_cannot_be_approved(self):
        approved = self.prepare_review()
        original = self.workspace.read_bytes()
        proposal = self.output / "proposal.json"
        original_proposal = proposal.read_bytes()
        changed = read_json(proposal)
        changed["cells"][0][2] = 2
        proposal.write_text(canonical(changed))
        with self.assertRaises(ValidationError):
            accept(self.workspace, self.output, approved)
        self.assertEqual(self.workspace.read_bytes(), original)
        proposal.write_bytes(original_proposal)
        image = self.output / "preview-8x.png"
        original_image = image.read_bytes()
        image.write_bytes(original_image + b"changed")
        with self.assertRaises(ValidationError):
            accept(self.workspace, self.output, approved)
        self.assertEqual(self.workspace.read_bytes(), original)
        image.write_bytes(original_image)
        with self.assertRaises(ValidationError):
            accept(self.workspace, self.output, "0" * 64)
        self.assertEqual(self.workspace.read_bytes(), original)
        accept(self.workspace, self.output, approved)
        result = read_json(self.workspace)
        self.assertEqual(result["revision"], 1)
        self.assertEqual(result["grid"][0][0], 1)

    def test_state_changed_after_preview(self):
        approved = self.prepare_review()
        state = read_json(self.workspace)
        state["revision"] = 1
        self.workspace.write_text(canonical(state))
        original = self.workspace.read_bytes()
        with self.assertRaises(ValidationError):
            accept(self.workspace, self.output, approved)
        self.assertEqual(self.workspace.read_bytes(), original)
        self.assertFalse((self.output / "native.png").exists())


if __name__ == "__main__":
    unittest.main()
