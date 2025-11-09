import os
import re
import sys
import threading
from datetime import datetime, date
from pathlib import Path

from openpyxl import load_workbook
from docx import Document
import PySimpleGUIQt as sg
import PySide6.QtWidgets as QtWidgets

# === 全局变量（用于线程通信） ===
progress_value = 0
done_flag = False
error_message = None

# === 文件选择函数（Qt 原生对话框） ===
def browse_file():
    app = QtWidgets.QApplication.instance()
    if not app:
        app = QtWidgets.QApplication([])
    file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
        None,
        "选择Excel文件",
        "",
        "Excel Files (*.xlsx)"
    )
    return file_path

# === Word 占位符替换 ===
def replace_placeholders(doc: Document, mapping: dict):
    pattern = re.compile(r"<(.*?)>")
    for paragraph in doc.paragraphs:
        if "<" in paragraph.text and ">" in paragraph.text:
            full_text = "".join(run.text for run in paragraph.runs)
            new_text = full_text
            matches = pattern.findall(full_text)
            for match in matches:
                key = match.strip()
                if ":" in key:
                    real_key, default_val = key.split(":", 1)
                    real_key, default_val = real_key.strip(), default_val.strip()
                else:
                    real_key, default_val = key, ""
                val = mapping.get(real_key, "")
                if not val and default_val:
                    val = default_val
                if isinstance(val, (datetime, date)):
                    val = val.strftime("%Y-%m-%d")
                if real_key in ["登记序号", "社会信用代码"]:
                    val = str(val)
                elif isinstance(val, (int, float)):
                    val = f"{round(val, 2):,.2f}"
                elif isinstance(val, str) and re.match(r"^\d+(\.\d+)?$", val):
                    val = f"{float(val):,}"
                new_text = new_text.replace(f"<{match}>", str(val))
            if new_text != full_text:
                for run in paragraph.runs:
                    run.text = ""
                paragraph.runs[0].text = new_text
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    if "<" in paragraph.text and ">" in paragraph.text:
                        full_text = "".join(run.text for run in paragraph.runs)
                        new_text = full_text
                        matches = pattern.findall(full_text)
                        for match in matches:
                            key = match.strip()
                            if ":" in key:
                                real_key, default_val = key.split(":", 1)
                                real_key, default_val = real_key.strip(), default_val.strip()
                            else:
                                real_key, default_val = key, ""
                            val = mapping.get(real_key, "")
                            if not val and default_val:
                                val = default_val
                            if isinstance(val, (datetime, date)):
                                val = val.strftime("%Y-%m-%d")
                            if isinstance(val, (int, float)) and real_key not in ["登记序号", "社会信用代码"]:
                                val = f"{round(val, 2):,.2f}"
                            elif isinstance(val, str) and re.match(r"^\d+(\.\d+)?$", val):
                                val = f"{float(val):,}"
                            new_text = new_text.replace(f"<{match}>", str(val))
                        if new_text != full_text:
                            for run in paragraph.runs:
                                run.text = ""
                            paragraph.runs[0].text = new_text

# === Excel 处理函数 ===
def process_excel(excel_path):
    global progress_value, done_flag, error_message
    try:
        # 判断是否打包成 onefile
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS  # PyInstaller 临时解压路径
        else:
            base_path = os.path.abspath(".")

        template_path = os.path.join(base_path, "欠税管理方案模板.docx")

        # 确认文件存在
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"找不到模板文件: {template_path}")
        # template_path = "欠税管理方案模板.docx"
        try:
            output_dir = "生成结果"
            os.makedirs(output_dir, exist_ok=True)
        except Exception:
            output_dir = os.path.join(Path.home(), "生成结果")
            os.makedirs(output_dir, exist_ok=True)

        wb = load_workbook(excel_path)
        ws = wb["按户透视"] if "按户透视" in wb.sheetnames else wb[wb.sheetnames[-1]]

        headers = []
        for col in range(1, ws.max_column + 1):
            first = ws.cell(row=1, column=col).value
            second = ws.cell(row=2, column=col).value
            headers.append(str(second or first or f"列{col}").strip())

        data_rows = []
        for r in range(3, ws.max_row + 1):
            row_data = {}
            for c, header in enumerate(headers, start=1):
                val = ws.cell(row=r, column=c).value
                if isinstance(val, (datetime, date)):
                    val = val.strftime("%Y-%m-%d")
                elif isinstance(val, str) and re.match(r"\d{4}-\d{1,2}-\d{1,2}", val):
                    val = val[:10]
                elif isinstance(val, (int, float)):
                    if header not in ["登记序号", "社会信用代码"]:
                        val = f"{round(val, 2):,.2f}"
                row_data[header] = val or ""
            data_rows.append(row_data)

        total = len(data_rows)
        for i, row in enumerate(data_rows, 1):
            doc = Document(template_path)
            replace_placeholders(doc, row)
            raw_date = row.get("维护日期", "")
            clean_date = raw_date.strftime("%Y-%m-%d") if isinstance(raw_date, (datetime, date)) else str(raw_date)[:10]
            file_name = f"{clean_date}-{row.get('催欠状态', '未知')}-欠税管理方案（{row.get('纳税人名称', '未知')}）.docx"
            file_name = file_name.replace(":", "").replace("/", "-").replace("\\", "-")
            output_path = os.path.join(output_dir, file_name)
            doc.save(output_path)

            progress_value = int(i / total * 100)

        # 生成完成后打开输出目录
        try:
            if sys.platform == "win32":
                os.startfile(output_dir)
            elif sys.platform == "darwin":
                os.system(f'open "{output_dir}"')
            else:  # Linux
                os.system(f'xdg-open "{output_dir}"')
        except Exception:
            pass

        done_flag = True

    except Exception as e:
        error_message = str(e)
        done_flag = True

# === UI 布局 ===
layout = [
    # 第一行：Excel选择
    [sg.Text("请选择Excel文件:", font=("Arial", 12), size=(12,1)),
     sg.Input(key="-EXCEL-", readonly=True, size=(40, 1), font=("Arial", 12), background_color="#ffffff", text_color="#000000"),
     sg.Button("浏览", key="-BROWSE-", size=(10,1), font=("Arial",12), button_color=("#ffffff","#007ACC"), pad=(5,0))],

    # 第二行：进度条 + 生成按钮
    [sg.Text("生成文档进度:", font=("Arial", 12), size=(12,1)),
     sg.ProgressBar(100, orientation="h", size=(40,30), key="-PROG-", bar_color=("#007ACC","#d0d0d0")),
     sg.Button("生成文档", key="-RUN-", size=(10,1), font=("Arial",12), button_color=("#ffffff","#007ACC"), pad=(5,0))]
]

window = sg.Window("欠税方案文档生成工具1.0", layout)
progress_bar = window["-PROG-"]

worker_thread = None

while True:
    event, values = window.read(timeout=200)  # 每0.2秒刷新
    if event == sg.WIN_CLOSED:
        break
    elif event == "-BROWSE-":
        path = browse_file()
        if path:
            window["-EXCEL-"].update(path)
    elif event == "-RUN-":
        excel_path = values["-EXCEL-"]
        if not excel_path:
            sg.popup("请选择Excel文件！")
            continue
        progress_bar.UpdateBar(0)
        progress_value = 0
        done_flag = False
        error_message = None
        worker_thread = threading.Thread(target=process_excel, args=(excel_path,), daemon=True)
        worker_thread.start()

    # 更新进度
    if progress_value:
        progress_bar.UpdateBar(progress_value)

    # 检查完成状态
    if done_flag:
        if error_message:
            sg.popup_error(f"发生错误:\n{error_message}")
        else:
            progress_bar.UpdateBar(100)
            sg.popup("🎉 所有文档生成完毕！")
        done_flag = False  # 重置防止重复弹窗

window.close()