import unittest
from copy import deepcopy
from unittest.mock import patch

from tests.test_atlas import corpus, guide_sample, sample
from tools import changes, github, records


class LiveValidation(unittest.TestCase):
    def test_owner_task_holds_block_online_validation_only(self):
        before = corpus()
        after = deepcopy(before)
        files = {}
        for group, record in (("findings", sample()), ("guides", guide_sample())):
            after[group][record["id"]] = record
            files[f"data/{group}/{record['id']}.json"] = "A"
        row = dict(
            user=dict(login=github.OWNER),
            state="open",
            body="### Question ID\n\ntriangular-numbers/hundred",
            labels=[dict(name="atlas-ready")],
        )
        with (
            patch.object(changes, "tree", return_value=before),
            patch.object(changes, "diff", return_value=files),
            patch.object(github, "request", return_value=row) as read,
        ):
            changes.check_change("HEAD", local=after)
            read.assert_not_called()
            self.assertIn("Matched #1", changes.check_change("HEAD", local=after, online=True))
            for label in ("Hold", "do not merge", "DO-NOT-MERGE", "security"):
                row["labels"] = [dict(name="atlas-ready"), dict(name=label)]
                with self.subTest(label=label), self.assertRaisesRegex(records.Invalid, "hold"):
                    changes.check_change("HEAD", local=after, online=True)
