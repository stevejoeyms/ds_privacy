"""本地单文件导出。永不覆盖原件，不在摘要中返回原路径。"""

import codecs
import csv
import io
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .rules import Scope, field_type

MAX_BYTES = 64 * 1024 * 1024
FORMATS = {".txt", ".log", ".md", ".markdown", ".csv", ".tsv", ".xlsx"}


@dataclass
class Export:
    path: Path = field(repr=False)
    counts: dict
    warnings: tuple


def decode(data):
    if b"\0" in data:
        raise ValueError("请选择纯文本")
    encodings = (
        ["utf-8-sig"] if data.startswith(codecs.BOM_UTF8) else ["utf-8", "gb18030"]
    )
    for encoding in encodings:
        try:
            text = data.decode(encoding)
            if text.encode(encoding) == data:
                return text, encoding
        except UnicodeError:
            continue
    raise ValueError("无法确认文本编码")


def safe_cell(value):
    stripped = value.lstrip()
    if stripped.startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ) and not re.fullmatch(r"-?\d+(?:\.\d+)?", stripped):
        return "'" + value
    return value


def table(text, delimiter, scope):
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter=delimiter)
    headers = []
    for i, row in enumerate(
        csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    ):
        if i == 0:
            headers = row
        writer.writerow(
            [
                safe_cell(
                    scope.mask(
                        value, field=headers[j] if i and j < len(headers) else ""
                    )
                )
                for j, value in enumerate(row)
            ]
        )
    return out.getvalue()


def validate_zip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if (
            len(entries) > 10000
            or sum(item.file_size for item in entries) > MAX_BYTES * 4
        ):
            raise ValueError("工作簿解压后过大")
        for item in entries:
            name = item.filename.lower()
            if (
                item.flag_bits & 1
                or name.endswith(".bin")
                or name.startswith(
                    ("xl/embeddings/", "xl/media/", "xl/activex/", "xl/charts/")
                )
            ):
                raise ValueError("无法检查嵌入对象或加密内容")
            if name.endswith((".xml", ".rels")):
                content = archive.read(item).replace(b"\0", b"").upper()
                if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
                    raise ValueError("不支持含外部声明的 XML")


def excel(data, scope, warnings, verify=False):
    import openpyxl
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        validate_zip(data)
        original = openpyxl.load_workbook(io.BytesIO(data), keep_links=False)
    except (zipfile.BadZipFile, InvalidFileException, KeyError) as exc:
        raise ValueError("无法打开工作簿") from exc
    book = openpyxl.Workbook()
    book.remove(book.active)
    if original.chartsheets:
        raise ValueError("无法检查图表工作表")
    warnings.add(
        "仅保留单元格数据和隐藏状态，表名已替换，样式、批注、链接和元数据已移除"
    )
    for idx, src in enumerate(original.worksheets, 1):
        sheet = book.create_sheet(f"Sheet{idx}")
        sheet.sheet_state = src.sheet_state
        if src.max_row * src.max_column > 2000000:
            raise ValueError("表格过大，未完成检查")
        for row, dim in src.row_dimensions.items():
            if dim.hidden:
                sheet.row_dimensions[row].hidden = True
        for key, dim in src.column_dimensions.items():
            if dim.hidden:
                sheet.column_dimensions.group(
                    key, get_column_letter(dim.max or dim.min), hidden=True
                )
        for row in src.iter_rows():
            for cell in row:
                value = cell.value
                if value is None:
                    continue
                label = (
                    str(src.cell(1, cell.column).value or "") if cell.row > 1 else ""
                )
                if cell.data_type == "f":
                    if verify:
                        raise ValueError("复扫发现公式")
                    warnings.add("公式及其缓存已清空，需复核计算列")
                    continue
                if (
                    isinstance(value, str)
                    or type(value) in (int, float)
                    or field_type(label)
                ):
                    raw = str(value)
                    masked = scope.mask(raw, field=label)
                    if masked != raw:
                        value = masked
                    if isinstance(value, str) and len(value) > 32767:
                        raise ValueError("脱敏结果超出单元格长度")
                dest = sheet.cell(cell.row, cell.column, value)
                if isinstance(value, str):
                    dest.data_type = "s"
    if not verify:
        buffer = io.BytesIO()
        book.save(buffer)
        return buffer.getvalue()


def convert(data, suffix, scope, warnings, verify=False):
    if suffix == ".xlsx":
        return excel(data, scope, warnings, verify)
    text, encoding = decode(data)
    if suffix in (".tsv", ".csv"):
        try:
            output = table(text, "\t" if suffix == ".tsv" else ",", scope)
        except csv.Error as exc:
            raise ValueError("表格解析失败") from exc
        warnings.add("首行按列名识别，危险公式前加单引号，记录换行统一为 CRLF")
    else:
        output = scope.mask(text)
    return output.encode(encoding)


def export_copy(source):
    source = Path(source)
    suffix = source.suffix.lower()
    if suffix not in FORMATS or source.is_symlink() or not source.is_file():
        raise ValueError("请选择受支持的本地普通文件")
    with source.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("文件超过 64 MiB")
    scope = Scope()
    scan = Scope()
    warnings = {"请人工复核姓名、地址、密钥等未覆盖内容，副本不会自动外发"}
    try:
        output = convert(data, suffix, scope, warnings)
        if scope.uncertain:
            warnings.add("存在格式不明、精度可能丢失或已遮罩的字段，不可用于关联")
        with tempfile.NamedTemporaryFile(dir=source.parent, delete=False) as temp:
            path = Path(temp.name)
            try:
                temp.write(output)
                temp.flush()
                os.fsync(temp.fileno())
            except BaseException:
                temp.close()
                path.unlink(missing_ok=True)
                raise
        try:
            convert(path.read_bytes(), suffix, scan, warnings, verify=True)
            if scan.counts:
                raise ValueError("复扫仍有命中，已停止导出")
            for index in range(1, 10001):
                dest = source.with_name(f"privacy-copy-{index}{suffix}")
                try:
                    os.link(path, dest)
                except FileExistsError:
                    continue
                return Export(dest, dict(scope.counts), tuple(sorted(warnings)))
            raise FileExistsError("没有可用的副本名称")
        finally:
            path.unlink(missing_ok=True)
    finally:
        scope.close()
        scan.close()
