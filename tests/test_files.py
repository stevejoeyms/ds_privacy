import codecs
import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import openpyxl
from openpyxl.comments import Comment

from privacy_guard.files import export_copy

PHONE = "13800001234"
EMAIL = "synthetic@example.cn"


class Files(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_plain(self):
        for suffix, codec in [
            ("txt", "gb18030"),
            ("log", "utf-8-sig"),
            ("md", "utf-8"),
        ]:
            with self.subTest(suffix=suffix):
                source = self.base / (PHONE + "." + suffix)
                original = f"---\r\nphone: {PHONE}\r\n---\r\n<!--{EMAIL}-->\r\n[链接](https://invalid/?q={EMAIL})\r\n![图]({PHONE})\r\n```\r\n{PHONE}\r\n```\r\n".encode(
                    codec
                )
                source.write_bytes(original)
                result = export_copy(source)
                second = export_copy(source)
                self.assertEqual(source.read_bytes(), original)
                self.assertNotEqual(result.path, second.path)
                self.assertNotIn(PHONE, str(result))
                data = result.path.read_bytes()
                self.assertEqual(data.startswith(codecs.BOM_UTF8), codec == "utf-8-sig")
                value = data.decode(codec)
                self.assertNotIn(PHONE, value)
                self.assertNotIn(EMAIL, value)
                self.assertIn("链接", value)
                self.assertEqual(value.count("\r\n"), 9)
                self.assertNotEqual(second.path.read_bytes(), data)

    def test_tables(self):
        for suffix, delimiter in [("csv", ","), ("tsv", "\t")]:
            source = self.base / ("test." + suffix)
            with source.open("w", encoding="utf-8", newline="") as stream:
                csv.writer(stream, delimiter=delimiter).writerows(
                    [
                        ["订单号", "手机", "金额", "备注", "空列", "客户号"],
                        ["0001", PHONE, "12.50", "文本,\n" + EMAIL, "", "001"],
                        ["0002", "+86 " + PHONE, "-10", "=1+1", "", "001"],
                        ["0003", "13900001111", "40", "@SUM(1)", "", "002"],
                    ]
                )
            result = export_copy(source)
            with result.path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=delimiter))
            self.assertNotIn(PHONE + EMAIL, str(rows))
            self.assertNotIn(PHONE, str(rows))
            self.assertNotIn(EMAIL, str(rows))
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[1][1], rows[2][1])
            self.assertNotEqual(rows[2][1], rows[3][1])
            self.assertEqual(len({r[1] for r in rows[1:]}), 2)
            self.assertEqual(sum(float(r[2]) for r in rows[1:]), 42.5)
            self.assertEqual(rows[1][0], "0001")
            self.assertIn("文本,\n", rows[1][3])
            self.assertTrue(rows[2][3].startswith("'"))
            self.assertTrue(rows[3][3].startswith("'"))
            self.assertEqual(rows[2][4], "")
            self.assertEqual(rows[2][5], "001")

    def test_excel(self):
        source = self.base / "data.xlsx"
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = PHONE
        sheet.append(["手机号", "金额", "邮箱", "备注", "银行卡"])
        sheet.append([int(PHONE), 52, EMAIL, "可见", 6222021234567890123])
        sheet["D2"].comment = Comment(PHONE, EMAIL)
        sheet["D2"].hyperlink = "https://example.invalid/" + PHONE
        sheet["D3"] = '="' + PHONE + '"'
        sheet["A4"] = PHONE
        sheet.row_dimensions[4].hidden = True
        sheet.column_dimensions["C"].hidden = True
        hidden = book.create_sheet(EMAIL)
        hidden.sheet_state = "veryHidden"
        hidden["A1"] = PHONE
        book.properties.creator = EMAIL
        book.save(source)
        original = hashlib.sha256(source.read_bytes()).digest()
        result = export_copy(source)
        self.assertEqual(hashlib.sha256(source.read_bytes()).digest(), original)
        with ZipFile(result.path) as z:
            data = b"".join(z.read(n) for n in z.namelist())
            self.assertNotIn(PHONE.encode(), data)
            self.assertNotIn(EMAIL.encode(), data)
            self.assertNotIn(b"622202", data)
        out = openpyxl.load_workbook(result.path)
        self.assertEqual(len(out.worksheets), 2)
        self.assertEqual(out.worksheets[1].sheet_state, "veryHidden")
        self.assertEqual(out.active["B2"].value, 52)
        self.assertEqual(out.active["A2"].value, out.active["A4"].value)
        self.assertIsNone(out.active["D2"].comment)
        self.assertIsNone(out.active["D2"].hyperlink)
        self.assertIsNone(out.active["D3"].value)
        self.assertTrue(out.active.row_dimensions[4].hidden)
        self.assertTrue(out.active.column_dimensions["C"].hidden)
        self.assertIn("公式", str(result.warnings))

    def test_failures(self):
        for name, value in [
            ("x.pdf", b"text"),
            ("x.xlsx", b"encrypted"),
            ("x.txt", b"bad\x00data"),
            ("x.csv", b'"a,b'),
        ]:
            source = self.base / name
            source.write_bytes(value)
            with self.assertRaises(ValueError):
                export_copy(source)
        source = self.base / "embed.xlsx"
        openpyxl.Workbook().save(source)
        with ZipFile(source, "a") as z:
            z.writestr("xl/embeddings/file.bin", b"123")
        with self.assertRaises(ValueError):
            export_copy(source)
        source = self.base / "x.md"
        source.write_text(PHONE)
        before = set(self.base.iterdir())
        with (
            patch("privacy_guard.files.os.link", side_effect=PermissionError()),
            self.assertRaises(OSError),
        ):
            export_copy(source)
        self.assertEqual(before, set(self.base.iterdir()))

    def test_block_residual(self):
        source = self.base / "rescan.txt"
        source.write_text(PHONE)
        from privacy_guard.files import Scope

        original = Scope.mask
        first = True

        def broken(scope, text, **kwargs):
            nonlocal first
            if first:
                first = False
                return text
            return original(scope, text, **kwargs)

        with patch.object(Scope, "mask", broken), self.assertRaises(ValueError):
            export_copy(source)
        self.assertEqual(list(self.base.iterdir()), [source])
