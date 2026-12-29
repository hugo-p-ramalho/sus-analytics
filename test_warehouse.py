from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from warehouse import backup, publish, query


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

    def test_backup_preserves_snapshots_and_never_overwrites(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "live.db"
            target = Path(directory) / "backup.db"
            old = publish(source, "pilot", {}, [("3550308", "registros", "linhas", 1)])
            newest = publish(source, "pilot", {}, [("3550308", "registros", "linhas", 2)])
            backup(source, target)
            publish(source, "pilot", {}, [("3550308", "registros", "linhas", 3)])
            with self.assertRaises(FileExistsError):
                backup(source, target)
            self.assertEqual(query(target, "pilot")[0], newest)
            self.assertEqual(query(target, "pilot", old)[2][0][-1], 1)
            self.assertFalse((Path(directory) / "missing.db").exists())
            with self.assertRaises(sqlite3.OperationalError):
                backup(Path(directory) / "missing.db", Path(directory) / "invalid.db")
            self.assertFalse((Path(directory) / "invalid.db").exists())
