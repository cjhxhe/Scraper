import logging
import os
import re
from datetime import datetime, date
from flask import Flask, request, render_template, send_from_directory, flash, redirect, url_for
from werkzeug.utils import secure_filename
from openpyxl import load_workbook
from docx import Document
from zipfile import ZipFile

UPLOAD_FOLDER = 'uploads'
RESULT_FOLDER = 'results'
TEMPLATE_FILE = '欠税管理方案模板.docx'
ALLOWED_EXTENSIONS = {'xlsx'}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESULT_FOLDER, exist_ok=True)

app = Flask(__name__)
app.secret_key = 'supersecret'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['RESULT_FOLDER'] = RESULT_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# 替换占位符函数
def replace_text_in_runs(runs, pattern, mapping):
    for run in runs:
        text = run.text
        matches = pattern.findall(text)
        for match in matches:
            key = match.strip()
            if ':' in key:
                real_key, default_val = key.split(':',1)
                real_key, default_val = real_key.strip(), default_val.strip()
            else:
                real_key, default_val = key, ""
            val = mapping.get(real_key,"")
            if not val and default_val:
                val = default_val
            if isinstance(val,(datetime,date)):
                val = val.strftime("%Y-%m-%d")
            if isinstance(val,(int,float)) and real_key not in ["登记序号","社会信用代码"]:
                val = f"{round(val,2):,.2f}"
            elif isinstance(val,str) and re.match(r"^\d+(\.\d+)?$",val) and real_key not in ["登记序号","社会信用代码"]:
                val = f"{round(float(val),2):,.2f}"
            text = text.replace(f"<{key}>",str(val))
        run.text = text

def replace_placeholders(doc: Document, mapping: dict):
    pattern = re.compile(r"<(.*?)>")
    def replace_in_text(text:str) -> str:
        matches = pattern.findall(text)
        for match in matches:
            key = match.strip()
            if ':' in key:
                real_key, default_val = key.split(':',1)
                real_key, default_val = real_key.strip(), default_val.strip()
            else:
                real_key, default_val = key, ""
            val = mapping.get(real_key,"")
            if not val and default_val:
                val = default_val
            if isinstance(val,(datetime,date)):
                val = val.strftime("%Y-%m-%d")
            if isinstance(val,(int,float)) and real_key not in ["登记序号","社会信用代码"]:
                val = f"{round(val,2):,.2f}"
            elif isinstance(val,str) and re.match(r"^\d+(\.\d+)?$",val) and real_key not in ["登记序号","社会信用代码"]:
                val = f"{float(val):,}"
            text = text.replace(f"<{match}>", str(val))
        return text
    for paragraph in doc.paragraphs:
        if "<" in paragraph.text and ">" in paragraph.text:
            full_text = "".join(run.text for run in paragraph.runs)
            new_text = replace_in_text(full_text)
            if new_text != full_text:
                for run in paragraph.runs:
                    run.text = ""
                if paragraph.runs:
                    paragraph.runs[0].text = new_text
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    if "<" in paragraph.text and ">" in paragraph.text:
                        full_text = "".join(run.text for run in paragraph.runs)
                        new_text = replace_in_text(full_text)
                        if new_text != full_text:
                            for run in paragraph.runs:
                                run.text = ""
                            if paragraph.runs:
                                paragraph.runs[0].text = new_text

# Word 生成逻辑
def generate_word(excel_path):
    wb = load_workbook(excel_path)
    ws = wb['按户透视'] if '按户透视' in wb.sheetnames else wb[wb.sheetnames[-1]]
    headers = []
    for col in range(1, ws.max_column+1):
        first = ws.cell(row=1,column=col).value
        second = ws.cell(row=2,column=col).value
        headers.append((second or first or f"列{col}").strip())
    data_rows = []
    for r in range(3, ws.max_row+1):
        row_data = {}
        for c, header in enumerate(headers, start=1):
            val = ws.cell(row=r,column=c).value
            if isinstance(val,(datetime,date)):
                val = val.strftime("%Y-%m-%d")
            elif isinstance(val,str) and re.match(r"\d{4}-\d{1,2}-\d{1,2}", val):
                val = val[:10]
            elif isinstance(val,(int,float)) and header not in ["登记序号","社会信用代码"]:
                val = f"{round(val,2):,.2f}"
            row_data[header] = val or ""
        data_rows.append(row_data)
        print(row_data)
    generated_files = []
    for row in data_rows:
        doc = Document(TEMPLATE_FILE)
        replace_placeholders(doc,row)
        raw_date = row.get("维护日期","")
        if isinstance(raw_date,(datetime,date)):
            clean_date = raw_date.strftime("%Y-%m-%d")
        else:
            clean_date = str(raw_date)[:10]
        file_name = f"{clean_date}-{row.get('催欠状态','未知')}-欠税管理方案（{row.get('纳税人名称','未知')}）.docx"
        file_name = file_name.replace(":","").replace("/","-").replace("\\","-")
        output_path = os.path.join(RESULT_FOLDER,file_name)
        doc.save(output_path)
        generated_files.append(file_name)
    # 打包成 zip 返回
    zip_name = "生成结果.zip"
    zip_path = os.path.join(RESULT_FOLDER, zip_name)
    with ZipFile(zip_path,'w') as zipf:
        for f in generated_files:
            zipf.write(os.path.join(RESULT_FOLDER,f), f)
    return zip_name

@app.route('/', methods=['GET','POST'])
def index():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('没有文件上传')
            return redirect(request.url)
        file = request.files['file']
        if file.filename == '':
            flash('未选择文件')
            return redirect(request.url)
        if file and allowed_file(file.filename):
            # filename = secure_filename(file.filename)
            filename = file.filename
            upload_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(upload_path)
            zip_name = generate_word(upload_path)
            return redirect(url_for('download_file',filename=zip_name))
        else:
            flash('只允许上传 Excel 文件 (.xlsx)')
            return redirect(request.url)
    return render_template('index.html')

@app.route('/download/<filename>')
def download_file(filename):
    return send_from_directory(app.config['RESULT_FOLDER'], filename, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)