import os
import unittest

import pytsk3

from core import ForenseCore


NTFS_IMAGE = os.environ.get("ENA_NTFS_IMAGE")


class FilesystemIntegrationTests(unittest.TestCase):
    @unittest.skipUnless(
        NTFS_IMAGE,
        "Defina ENA_NTFS_IMAGE para executar a integração com a imagem NTFS NPS.",
    )
    def test_nps_ntfs_image_is_recognized_and_root_is_listable(self):
        core = ForenseCore()
        try:
            opened, message = core.abrir_imagem(NTFS_IMAGE)
            self.assertTrue(opened, message)
            self.assertEqual(core.fs.info.ftype, pytsk3.TSK_FS_TYPE_NTFS)
            self.assertEqual(core.tamanho_imagem, 516554752)

            listed, entries = core.listar_diretorio("/")
            self.assertTrue(listed, entries)
            entries_by_name = {entry["nome"]: entry for entry in entries}
            self.assertTrue({"RAW", "Compressed", "Encrypted"}.issubset(entries_by_name))
            self.assertEqual(
                entries_by_name["$AttrDef"],
                {
                    "nome": "$AttrDef",
                    "tamanho": 2560,
                    "diretorio": False,
                    "eliminado": False,
                },
            )

            listed, raw_entries = core.listar_diretorio("/RAW")
            self.assertTrue(listed, raw_entries)
            self.assertEqual(raw_entries, [])
        finally:
            core.fechar()


if __name__ == "__main__":
    unittest.main()
