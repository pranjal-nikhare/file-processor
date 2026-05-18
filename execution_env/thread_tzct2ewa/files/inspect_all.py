files = [{'file_path': '/Users/pranjal/Documents/Phase 2/DEV/sync/file-processor/execution_env/thread_tzct2ewa/files/CSV Data.xlsx', 'file_name': 'CSV Data.xlsx', 'result': {'file_type': 'excel', 'extension': 'xlsx', 'size_bytes': None, 'encoding': None, 'is_corrupt': False, 'warnings': [], 'metadata': {'sheet_count': None, 'sheet_names': None, 'rows_per_sheet': None, 'columns_per_sheet': None, 'has_merged_cells': None, 'has_formulas': None}}}]

import openpyxl

for _f in files:
    _file_path = _f["file_path"]
    _file_name = _f["file_name"]
    _result = _f["result"]
    _ext = _result["extension"]

    if _ext in ("xlsx", "xlsm", "xltx", "xltm"):
        _wb = None

        try:
            _wb = openpyxl.load_workbook(_file_path, read_only=False, data_only=False)
        except Exception as e:
            _result["is_corrupt"] = True
            _result["warnings"].append(f"Excel workbook open failed: {e}")

        if _wb is not None:
            try:
                _result["metadata"]["sheet_count"] = len(_wb.sheetnames)
            except Exception as e:
                _result["warnings"].append(f"Excel sheet_count probe failed: {e}")

            try:
                _result["metadata"]["sheet_names"] = list(_wb.sheetnames)
            except Exception as e:
                _result["warnings"].append(f"Excel sheet_names probe failed: {e}")

            try:
                _rows_per_sheet = {}
                for _sheet_name in _wb.sheetnames:
                    _ws = _wb[_sheet_name]
                    _rows_per_sheet[_sheet_name] = _ws.max_row
                _result["metadata"]["rows_per_sheet"] = _rows_per_sheet
            except Exception as e:
                _result["warnings"].append(f"Excel rows_per_sheet probe failed: {e}")

            try:
                _columns_per_sheet = {}
                for _sheet_name in _wb.sheetnames:
                    _ws = _wb[_sheet_name]
                    _headers = []
                    for _cell in _ws[1]:
                        _headers.append(_cell.value)
                    _columns_per_sheet[_sheet_name] = _headers
                _result["metadata"]["columns_per_sheet"] = _columns_per_sheet
            except Exception as e:
                _result["warnings"].append(f"Excel columns_per_sheet probe failed: {e}")

            try:
                _has_merged = False
                for _sheet_name in _wb.sheetnames:
                    _ws = _wb[_sheet_name]
                    if getattr(_ws, "merged_cells", None) and len(_ws.merged_cells.ranges) > 0:
                        _has_merged = True
                        break
                _result["metadata"]["has_merged_cells"] = _has_merged
            except Exception as e:
                _result["warnings"].append(f"Excel has_merged_cells probe failed: {e}")

            try:
                _has_formulas = False
                for _sheet_name in _wb.sheetnames:
                    _ws = _wb[_sheet_name]
                    for _row in _ws.iter_rows():
                        for _cell in _row:
                            if isinstance(_cell.value, str) and _cell.value.startswith("="):
                                _has_formulas = True
                                break
                        if _has_formulas:
                            break
                    if _has_formulas:
                        break
                _result["metadata"]["has_formulas"] = _has_formulas
            except Exception as e:
                _result["warnings"].append(f"Excel has_formulas probe failed: {e}")

            try:
                _wb.close()
            except Exception:
                pass
import json; print(json.dumps({f["file_name"]: f["result"] for f in files}))
