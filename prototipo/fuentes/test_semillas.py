from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json, student


class Seeds(TestCase):
    def test_merges_groups(self):
        with TemporaryDirectory() as tmp:
            main=Path(tmp)/'student.json'
            main.write_text(json.dumps(dict(directories=[1],events=[2])))
            (Path(tmp)/'semillas').mkdir()
            (Path(tmp)/'semillas/norte.json').write_text(json.dumps(dict(directories=[3],agregadores=[4])))
            with patch.object(student,'CONFIG',main):
                self.assertEqual(student.load(),dict(directories=[1,3],events=[2],agregadores=[4]))
