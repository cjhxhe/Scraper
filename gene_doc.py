import re
import os
from datetime import datetime, date
from openpyxl import load_workbook
from docx import Document

# === 文件路径 ===
excel_path = "欠税数据分析.xlsx"
template_path = "欠税管理方案模板.docx"
output_dir = "生成结果"
os.makedirs(output_dir, exist_ok=True)

# === 读取 Excel 并构造数据 ===
wb = load_workbook(excel_path)
# ws = wb.active
if '按户透视' in wb.sheetnames:
    ws = wb['按户透视']
else:
    ws = wb[wb.sheetnames[-1]]

headers = []
for col in range(1, ws.max_column + 1):
    first = ws.cell(row=1, column=col).value
    second = ws.cell(row=2, column=col).value
    headers.append((second or first or f"列{col}").strip())

data_rows = []
for r in range(3, ws.max_row + 1):
    row_data = {}
    for c, header in enumerate(headers, start=1):
        val = ws.cell(row=r, column=c).value
        # 日期处理
        if isinstance(val, (datetime, date)):
            val = val.strftime("%Y-%m-%d")
        elif isinstance(val, str) and re.match(r"\d{4}-\d{1,2}-\d{1,2}", val):
            val = val[:10]
        elif isinstance(val, (int, float)):
            # 千分位格式（登记序号和社会信用代码除外）
            if header not in ["登记序号", "社会信用代码"]:
                val = f"{round(val, 2):,.2f}"
        row_data[header] = val or ""
    data_rows.append(row_data)

# === 替换占位符（保持样式） ===
def replace_text_in_runs(runs, pattern, mapping):
    for i, run in enumerate(runs):
        text = run.text
        matches = pattern.findall(text)
        for match in matches:
            key = match.strip()
            # 支持默认值，如 <字段名:默认值>
            if ":" in key:
                real_key, default_val = key.split(":", 1)
                real_key = real_key.strip()
                default_val = default_val.strip()
            else:
                real_key, default_val = key, ""

            val = mapping.get(real_key, "")
            if not val and default_val:
                val = default_val

            # 日期格式统一
            if isinstance(val, (datetime, date)):
                val = val.strftime("%Y-%m-%d")

            # 千分位处理（数字或纯数字字符串）
            if isinstance(val, (int, float)) and real_key not in ["登记序号", "社会信用代码"]:
                val = f"{round(val, 2):,.2f}"
            elif (
                    isinstance(val, str)
                    and re.match(r"^\d+(\.\d+)?$", val)
                    and real_key not in ["登记序号", "社会信用代码"]
            ):
                val = f"{round(float(val), 2):,.2f}"

            text = text.replace(f"<{key}>", str(val))
        run.text = text

def replace_placeholders(doc: Document, mapping: dict):
    """替换 Word 文档中的 <占位符[:默认值]>，自动使用默认值并保持样式"""
    pattern = re.compile(r"<(.*?)>")

    def replace_in_text(text: str) -> str:
        matches = pattern.findall(text)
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

            # 日期处理
            if isinstance(val, (datetime, date)):
                val = val.strftime("%Y-%m-%d")

            # 千分位处理，排除特定字段
            if isinstance(val, (int, float)) and real_key not in ["登记序号", "社会信用代码"]:
                val = f"{round(val, 2):,.2f}"
            elif (
                isinstance(val, str)
                and re.match(r"^\d+(\.\d+)?$", val)
                and real_key not in ["登记序号", "社会信用代码"]
            ):
                val = f"{float(val):,}"

            text = text.replace(f"<{match}>", str(val))
        return text

    # 处理段落
    for paragraph in doc.paragraphs:
        if "<" in paragraph.text and ">" in paragraph.text:
            full_text = "".join(run.text for run in paragraph.runs)
            new_text = replace_in_text(full_text)
            if new_text != full_text:
                for i in range(len(paragraph.runs)):
                    paragraph.runs[i].text = ""
                if paragraph.runs:
                    paragraph.runs[0].text = new_text

    # 处理表格单元格
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    if "<" in paragraph.text and ">" in paragraph.text:
                        full_text = "".join(run.text for run in paragraph.runs)
                        new_text = replace_in_text(full_text)
                        if new_text != full_text:
                            for i in range(len(paragraph.runs)):
                                paragraph.runs[i].text = ""
                            if paragraph.runs:
                                paragraph.runs[0].text = new_text

# === 生成 Word 文件 ===
for row in data_rows:
    doc = Document(template_path)
    replace_placeholders(doc, row)

    # 取文件名字段
    raw_date = row.get("维护日期", "")
    if isinstance(raw_date, (datetime, date)):
        clean_date = raw_date.strftime("%Y-%m-%d")
    else:
        clean_date = str(raw_date)[:10]

    file_name = f"{clean_date}-{row.get('催欠状态', '未知')}-欠税管理方案（{row.get('纳税人名称', '未知')}）.docx"
    file_name = file_name.replace(":", "").replace("/", "-").replace("\\", "-")
    output_path = os.path.join(output_dir, file_name)

    doc.save(output_path)
    print(f"✅ 已生成: {output_path}")

print("🎉 所有文档生成完毕！")