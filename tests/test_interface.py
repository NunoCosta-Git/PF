import hashlib
import os
import tempfile
import threading
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QMainWindow, QPushButton

from core import ForenseCore
from interface import AppEna
from persistence import PersistenceStore


class AppEnaInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        database = Path(self.temporary_directory.name) / "ena.sqlite3"
        self.store = PersistenceStore(database)
        self.window = AppEna(core=ForenseCore(), store=self.store)

    def tearDown(self):
        self.window.close()
        self.temporary_directory.cleanup()

    def test_main_window_uses_qt_and_disables_evidence_actions_until_open(self):
        self.assertIsInstance(self.window, QMainWindow)
        self.assertIsInstance(self.window.combo_casos, QComboBox)
        self.assertIsInstance(self.window.btn_hash, QPushButton)
        self.assertFalse(self.window.btn_hash.isEnabled())
        self.assertFalse(self.window.btn_comparar_hash.isEnabled())
        self.assertFalse(self.window.btn_carving.isEnabled())
        self.assertFalse(self.window.btn_registry.isEnabled())

    def test_case_creation_and_selection_update_case_controls(self):
        case_id = self.store.create_case("Caso teste", "Operador teste")

        self.window._atualizar_casos(selecionar_id=case_id)
        self.assertEqual(self.window._case_id, case_id)
        self.assertTrue(self.window.btn_auditoria.isEnabled())
        self.assertTrue(self.window.btn_registry.isEnabled())

    def test_worker_returns_results_to_the_gui_thread(self):
        loop = QEventLoop()
        main_thread = threading.current_thread()
        result = []

        def finish(value):
            result.append((value, threading.current_thread()))
            self.window._definir_ocupado(False)
            loop.quit()

        self.window._definir_ocupado(True)
        self.window._start_worker(lambda: ("success", 42), finish)
        QTimer.singleShot(5000, loop.quit)
        loop.exec()

        self.assertEqual(result[0][0], ("success", 42))
        self.assertIs(result[0][1], main_thread)

    def test_external_image_import_registers_evidence_and_audit(self):
        image = Path(self.temporary_directory.name) / "imagem_externa.dd"
        image_bytes = b"imagem previamente adquirida"
        image.write_bytes(image_bytes)
        case_id = self.store.create_case("Caso importacao", "Operador")

        sucesso, mensagem, entradas, evidence_id, returned_case_id = (
            self.window._abrir_e_listar(str(image), case_id)
        )

        self.assertTrue(sucesso, mensagem)
        self.assertEqual(entradas, [])
        self.assertIsNotNone(evidence_id)
        self.assertEqual(returned_case_id, case_id)
        self.assertEqual(image.read_bytes(), image_bytes)

        events = self.store.list_events(case_id)
        self.assertEqual(
            [event["action"] for event in events],
            ["case_created", "evidence_opened", "directory_list_unavailable"],
        )
        imported = events[1]
        self.assertEqual(
            imported["details"]["parameters"]["path"], str(image.resolve())
        )
        self.assertEqual(
            imported["details"]["result"]["size_bytes"], len(image_bytes)
        )

    def test_failed_external_image_import_is_audited(self):
        image = Path(self.temporary_directory.name) / "inexistente.dd"
        case_id = self.store.create_case("Caso importacao", "Operador")

        sucesso, mensagem, entradas, evidence_id, returned_case_id = (
            self.window._abrir_e_listar(str(image), case_id)
        )

        self.assertFalse(sucesso)
        self.assertIn("não existe", mensagem)
        self.assertEqual(entradas, [])
        self.assertIsNone(evidence_id)
        self.assertIsNone(returned_case_id)
        events = self.store.list_events(case_id)
        self.assertEqual(
            [event["action"] for event in events],
            ["case_created", "image_open_failed"],
        )
        self.assertEqual(
            events[-1]["details"]["parameters"]["path"], str(image)
        )
        self.assertIn("error", events[-1]["details"]["result"])

    def test_registry_hive_is_registered_and_parsed_result_is_audited(self):
        hive = Path(__file__).parent / "fixtures" / "registry_issue22.hive"
        case_id = self.store.create_case("Caso Registry", "Operador")

        sucesso, resultado = self.window._executar_parse_registry(
            str(hive), "", case_id
        )

        self.assertTrue(sucesso, resultado)
        values_by_name = {
            value["name"]: value for value in resultado["values"]
        }
        self.assertEqual(
            values_by_name["TimeZoneKeyName"]["data"],
            "W. Europe Standard Time",
        )
        events = self.store.list_events(case_id)
        self.assertEqual(
            [event["action"] for event in events],
            ["case_created", "evidence_opened", "registry_key_parsed"],
        )
        self.assertEqual(
            events[-1]["details"]["parameters"]["path"], str(hive.resolve())
        )
        self.assertEqual(
            events[-1]["details"]["result"]["values"],
            resultado["values"],
        )

    def test_registry_parse_failure_is_audited_against_imported_hive(self):
        hive = Path(__file__).parent / "fixtures" / "registry_issue22.hive"
        case_id = self.store.create_case("Caso Registry", "Operador")

        sucesso, mensagem = self.window._executar_parse_registry(
            str(hive), "Chave\\Inexistente", case_id
        )

        self.assertFalse(sucesso)
        self.assertIn("Registry key not found", mensagem)
        events = self.store.list_events(case_id)
        self.assertEqual(
            [event["action"] for event in events],
            ["case_created", "evidence_opened", "registry_parse_failed"],
        )
        self.assertEqual(
            events[-1]["details"]["parameters"]["key_path"],
            "Chave\\Inexistente",
        )
        self.assertIn("error", events[-1]["details"]["result"])

    def test_hash_comparison_calculates_persists_and_audits_reference(self):
        image = Path(self.temporary_directory.name) / "evidencia.dd"
        image.write_bytes(b"conteudo de teste")
        case_id = self.store.create_case("Caso", "Operador")
        evidence_id = self.store.register_evidence(case_id, image, image.stat().st_size)
        self.window.core.img = object()
        self.window._definir_ocupado(False)

        self.assertTrue(self.window.btn_comparar_hash.isEnabled())
        success, result = self.window._executar_comparacao_hash(
            str(image), case_id, evidence_id,
            hashlib.sha256(image.read_bytes()).hexdigest(),
        )

        self.assertTrue(success, result)
        self.assertTrue(result["comparacao"]["matches"])
        self.assertEqual(result["comparacao"]["algorithm"], "sha256")
        events = self.store.list_events(case_id)
        self.assertEqual(events[-2]["action"], "hashes_calculated")
        self.assertEqual(events[-1]["action"], "hash_reference_compared")
        comparison_details = events[-1]["details"]
        self.assertEqual(comparison_details["parameters"]["algorithm"], "sha256")
        self.assertTrue(comparison_details["result"]["matches"])


if __name__ == "__main__":
    unittest.main()
