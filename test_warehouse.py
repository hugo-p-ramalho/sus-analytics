from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from warehouse import publish, query


class WarehouseTest(unittest.TestCase):
    def test_replay_and_rollback_keep_active(self):
        with TemporaryDirectory() as directory:
            db = Path(directory)/"indicadores.db"
            facts = [("3550308", "registros", "linhas", 4)]
            version = publish(db, "pilot", {"ano": 2014}, facts)
            self.assertEqual(publish(db, "pilot", {"ano": 2014}, facts), version)
            with sqlite3.connect(db) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0], 1)
            with self.assertRaises(sqlite3.IntegrityError):
                publish(db, "pilot", {"ano": 2014}, facts*2)
            self.assertEqual(query(db, "pilot"), (version, {"ano": 2014},
                                                   [("3550308", "registros", "linhas", 4)]))
            with sqlite3.connect(db) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0], 1)
