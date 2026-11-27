import os
import json
from datetime import datetime, timedelta
from flask import Flask, request, redirect, url_for
import gspread
from google.oauth2.service_account import Credentials

app = Flask(__name__)

# ភ្ជាប់ទៅកាន់ Google Sheets
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]

if os.environ.get("GOOGLE_CREDENTIALS"):
    creds_dict = json.loads(os.environ.get("GOOGLE_CREDENTIALS"))
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    creds = Credentials.from_service_account_file(os.path.join(BASE_DIR, "credentials.json"), scopes=SCOPES)

client = gspread.authorize(creds)
spreadsheet = client.open("School_Income_2026")
main_sheet = spreadsheet.sheet1

HEADERS = [
    "កាលបរិច្ឆេទ", "ខែបង់ប្រាក់", "ឈ្មោះសិស្ស", "ភេទ", "ថ្នាក់រៀន",
    "ឈ្មោះគ្រូ", "វិធីបង់ប្រាក់", "ប្រាក់បង់សរុប", "ចំណែកគ្រូ (80%)", "ចំណែកសាលា (20%)"
]

MONTHS_KH = [
    "មករា 2026", "កុម្ភៈ 2026", "មីនា 2026", "មេសា 2026",
    "ឧសភា 2026", "មិថុនា 2026", "កក្កដា 2026", "សីហា 2026",
    "កញ្ញា 2026", "តុលា 2026", "វិច្ឆិកា 2026", "ធ្នូ 2026",
    "មករា 2027", "កុម្ភៈ 2027", "មីនា 2027", "មេសា 2027",
    "ឧសភា 2027", "មិថុនា 2027", "កក្កដា 2027", "សីហា 2027",
    "កញ្ញា 2027", "តុលា 2027"
]

CLASSES_KH = ["ថ្នាក់ទី ១", "ថ្នាក់ទី ២", "ថ្នាក់ទី ៣", "ថ្នាក់ទី ៤", "ថ្នាក់ទី ៥", "ថ្នាក់ទី ៦"]

def get_or_create_month_sheet(month_name):
    try:
        ws = spreadsheet.worksheet(month_name)
    except gspread.exceptions.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=month_name, rows="500", cols="12")
        ws.append_row(HEADERS)
    return ws

@app.route("/", methods=["GET", "POST"])
def home():
    selected_month = request.args.get("month", "វិច្ឆិកា 2026")
    selected_teacher = request.args.get("teacher", "ALL")
    status_msg = request.args.get("msg", "")

    if request.method == "POST":
        pay_month = request.form.get("pay_month")
        student_name = request.form.get("student_name")
        gender = request.form.get("gender")
        student_class = request.form.get("student_class")
        teacher_name = request.form.get("teacher_name").strip()
        pay_method = request.form.get("pay_method")
        total_fee = int(request.form.get("total_fee"))

        teacher_share = int(total_fee * 0.80)
        school_share = int(total_fee * 0.20)
        
        # ម៉ោងនៅកម្ពុជា (UTC+7)
        kh_now = datetime.utcnow() + timedelta(hours=7)
        date_now = kh_now.strftime("%Y-%m-%d %H:%M")

        row_data = [
            date_now, pay_month, student_name, gender, student_class,
            teacher_name, pay_method, total_fee, teacher_share, school_share
        ]

        # ១. រក្សាទុកចូលផ្ទាំងរួម
        main_sheet.append_row(row_data)

        # ២. បង្កើត ឬបើកផ្ទាំងតាមខែនីមួយៗ រួចរក្សាទុកទិន្នន័យលម្អិត
        month_ws = get_or_create_month_sheet(pay_month)
        month_ws.append_row(row_data)

        msg = f"បានរក្សាទុកទិន្នន័យរបស់ {student_name} ({gender} - {student_class}) ចូលក្នុងបញ្ជីរួម និងផ្ទាំង '{pay_month}' រួចរាល់!"
        return redirect(url_for("home", month=pay_month, msg=msg))

    # ទាញទិន្នន័យតាមខែដែលបានជ្រើសរើស
    if selected_month == "ALL":
        raw_records = main_sheet.get_all_values()[1:]
        report_title_month = "សរុបទាំងអស់"
    else:
        try:
            ws = spreadsheet.worksheet(selected_month)
            raw_records = ws.get_all_values()[1:]
        except gspread.exceptions.WorksheetNotFound:
            raw_records = []
        report_title_month = f"ប្រចាំខែ {selected_month}"

    # ប្រមូលឈ្មោះគ្រូទាំងអស់សម្រាប់ធ្វើតម្រងរបាយការណ៍គ្រូ
    all_teachers = sorted(list({r[5].strip() for r in raw_records if len(r) >= 10 and r[5].strip() != ""}))

    # ច្រោះទិន្នន័យតាមគ្រូ (ប្រសិនបើជ្រើសរើសគ្រូជាក់លាក់)
    records = []
    for r in raw_records:
        if len(r) >= 10 and r[2].strip() != "":
            if selected_teacher == "ALL" or r[5].strip() == selected_teacher:
                records.append(r)

    table_rows = ""
    sum_total = 0
    sum_teacher = 0
    sum_school = 0
    sum_cash = 0
    sum_qr = 0
    total_students = 0
    female_students = 0
    unique_teachers = set()

    # សង្ខេបតាមគ្រូនីមួយៗសម្រាប់តារាងរបាយការណ៍គ្រូ
    teacher_summary = {}

    for idx, row in enumerate(records, start=1):
        d_val, m_val, n_val, g_val, c_val, tr_val, p_val, f_val, t_val, s_val = row[:10]
        fee_int = int(str(f_val).replace(",", "").strip() or 0)
        t_int = int(str(t_val).replace(",", "").strip() or 0)
        s_int = int(str(s_val).replace(",", "").strip() or 0)

        total_students += 1
        if g_val.strip() == "ស្រី":
            female_students += 1
        if tr_val.strip():
            unique_teachers.add(tr_val.strip())

        sum_total += fee_int
        sum_teacher += t_int
        sum_school += s_int
        if p_val.strip() == "សាច់ប្រាក់":
            sum_cash += fee_int
        else:
            sum_qr += fee_int

        # បូកសរុបតាមគ្រូនីមួយៗ
        tr_key = tr_val.strip() or "មិនបញ្ជាក់ឈ្មោះគ្រូ"
        if tr_key not in teacher_summary:
            teacher_summary[tr_key] = {"total_stu": 0, "female_stu": 0, "fee": 0, "teacher_80": 0, "school_20": 0}
        teacher_summary[tr_key]["total_stu"] += 1
        if g_val.strip() == "ស្រី":
            teacher_summary[tr_key]["female_stu"] += 1
        teacher_summary[tr_key]["fee"] += fee_int
        teacher_summary[tr_key]["teacher_80"] += t_int
        teacher_summary[tr_key]["school_20"] += s_int

        badge_color = "#137333" if p_val.strip() == "សាច់ប្រាក់" else "#1a73e8"
        gender_color = "#d93025" if g_val.strip() == "ស្រី" else "#1967d2"
        table_rows += f"""
        <tr>
            <td style="text-align: center;">{idx}</td>
            <td>{d_val}</td>
            <td><strong>{n_val}</strong></td>
            <td style="text-align: center; color: {gender_color}; font-weight: bold;">{g_val}</td>
            <td style="text-align: center;">{c_val}</td>
            <td>{tr_val}</td>
            <td style="text-align: center; color: {badge_color}; font-weight: bold;">{p_val}</td>
            <td style="text-align: right;">{fee_int:,} ៛</td>
            <td style="text-align: right; color: #137333;">{t_int:,} ៛</td>
            <td style="text-align: right; color: #c5221f;">{s_int:,} ៛</td>
        </tr>
        """

    # បង្កើតជួរតារាងសង្ខេបរបាយការណ៍គ្រូ
    teacher_rows = ""
    for t_idx, (t_name, stats) in enumerate(teacher_summary.items(), start=1):
        teacher_rows += f"""
        <tr>
            <td style="text-align: center;">{t_idx}</td>
            <td><strong>{t_name}</strong></td>
            <td style="text-align: center;">{stats['total_stu']} នាក់</td>
            <td style="text-align: center; color: #d93025; font-weight: bold;">{stats['female_stu']} នាក់</td>
            <td style="text-align: right;">{stats['fee']:,} ៛</td>
            <td style="text-align: right; color: #137333; font-weight: bold;">{stats['teacher_80']:,} ៛</td>
            <td style="text-align: right; color: #c5221f;">{stats['school_20']:,} ៛</td>
        </tr>
        """

    month_options_form = "".join([f'<option value="{m}" {"selected" if m == selected_month else ""}>{m}</option>' for m in MONTHS_KH])
    month_options_filter = f'<option value="ALL" {"selected" if selected_month == "ALL" else ""}>-- គ្រប់ខែទាំងអស់ --</option>' + month_options_form
    teacher_options_filter = f'<option value="ALL" {"selected" if selected_teacher == "ALL" else ""}>-- គ្រូទាំងអស់ ({len(all_teachers)} នាក់) --</option>' + "".join([f'<option value="{t}" {"selected" if t == selected_teacher else ""}>{t}</option>' for t in all_teachers])
    class_options = "".join([f'<option value="{c}">{c}</option>' for c in CLASSES_KH])

    report_subtitle = f" (គ្រូបង្រៀន៖ {selected_teacher})" if selected_teacher != "ALL" else ""
    alert_box = f'<div class="no-print" style="margin: 15px 0; padding: 12px; background: #e6f4ea; color: #137333; border-left: 5px solid #137333; border-radius: 5px; font-weight: bold;">✓ {status_msg}</div>' if status_msg else ""

    return f"""
    <!DOCTYPE html>
    <html lang="km">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>ប្រព័ន្ធគ្រប់គ្រងចំណូលសិក្សា - សាលាបឋមសិក្សាសម្តេចព្រះរាជអគ្គមហេសី នរោត្តមមុនីនាថសីហនុ</title>
        <link href="https://fonts.googleapis.com/css2?family=Battambang:wght@400;700&family=Moul&display=swap" rel="stylesheet">
        <style>
            body {{
                font-family: 'Battambang', 'Khmer OS Siemreap', sans-serif;
                background-color: #f4f6f9;
                margin: 0;
                padding: 20px;
                color: #202124;
            }}
            .container {{
                max-width: 1120px;
                margin: 0 auto;
                background: white;
                padding: 30px;
                border-radius: 12px;
                box-shadow: 0 4px 15px rgba(0,0,0,0.08);
            }}
            .moul {{ font-family: 'Moul', 'Khmer OS Muol Light', serif; }}
            .school-header {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                border-bottom: 2px solid #1a73e8;
                padding-bottom: 15px;
                margin-bottom: 20px;
            }}
            .clock-box {{
                background: #e8f0fe;
                color: #1a73e8;
                padding: 8px 15px;
                border-radius: 8px;
                font-weight: bold;
                font-size: 14px;
                text-align: right;
            }}
            .stats-banner {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
                gap: 12px;
                margin-bottom: 20px;
            }}
            .stat-item {{
                background: linear-gradient(135deg, #f8f9fa 0%, #eef3fc 100%);
                border: 1px solid #d2e3fc;
                border-radius: 8px;
                padding: 12px 16px;
                display: flex;
                flex-direction: column;
            }}
            .stat-label {{ font-size: 13px; color: #5f6368; font-weight: bold; }}
            .stat-value {{ font-size: 20px; font-weight: bold; margin-top: 4px; }}
            .form-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 12px;
                background: #f8f9fa;
                padding: 20px;
                border-radius: 8px;
                border: 1px solid #e0e0e0;
            }}
            label {{ font-weight: bold; font-size: 13.5px; display: block; margin-bottom: 5px; }}
            input, select {{
                width: 100%;
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 6px;
                font-family: inherit;
                font-size: 14px;
                box-sizing: border-box;
            }}
            .btn-submit {{
                background-color: #1a73e8;
                color: white;
                border: none;
                padding: 9px 15px;
                border-radius: 6px;
                font-size: 14.5px;
                font-weight: bold;
                cursor: pointer;
                width: 100%;
                margin-top: 23px;
            }}
            .btn-submit:hover {{ background-color: #1557b0; }}
            .toolbar {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
                gap: 10px;
                margin: 25px 0 15px 0;
                background: #f1f3f4;
                padding: 12px 15px;
                border-radius: 8px;
            }}
            .btn-print {{
                background-color: #0b8043;
                color: white;
                border: none;
                padding: 9px 16px;
                border-radius: 6px;
                font-family: inherit;
                font-size: 13.5px;
                font-weight: bold;
                cursor: pointer;
            }}
            .btn-print:hover {{ background-color: #086635; }}
            .btn-print-teacher {{
                background-color: #e37400;
                color: white;
                border: none;
                padding: 9px 16px;
                border-radius: 6px;
                font-family: inherit;
                font-size: 13.5px;
                font-weight: bold;
                cursor: pointer;
            }}
            .btn-print-teacher:hover {{ background-color: #c26400; }}
            table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 13px;
                margin-top: 10px;
            }}
            th, td {{
                border: 1px solid #bbb;
                padding: 7px 8px;
            }}
            th {{
                background-color: #e8f0fe;
                color: #174ea6;
            }}
            .summary-cards {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
                gap: 10px;
                margin-top: 15px;
            }}
            .card {{
                padding: 10px 15px;
                border-radius: 8px;
                border: 1px solid #ddd;
                background: #fafafa;
            }}
            .print-only {{ display: none; }}

            @media print {{
                @page {{ size: A4 portrait; margin: 10mm; }}
                body {{ background: white; padding: 0; }}
                .container {{ box-shadow: none; padding: 0; max-width: 100%; }}
                .no-print {{ display: none !important; }}
                .print-only {{ display: block !important; }}
                body.print-teacher-mode .student-detail-section {{ display: none !important; }}
                th {{ background-color: #f0f0f0 !important; color: black !important; -webkit-print-color-adjust: exact; }}
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <!-- ក្បាលទំព័រផ្លូវការសម្រាប់ព្រីន A4 -->
            <div class="print-only" style="margin-bottom: 15px;">
                <div style="text-align: center;" class="moul">
                    <div style="font-size: 14px;">ព្រះរាជាណាចក្រកម្ពុជា</div>
                    <div style="font-size: 13px;">ជាតិ សាសនា ព្រះមហាក្សត្រ</div>
                </div>
                <div style="margin-top: 8px; font-weight: bold; font-size: 13px;">
                    <div>ការិយាល័យអប់រំ យុវជន និងកីឡា</div>
                    <div>សាលាបឋមសិក្សាសម្តេចព្រះរាជអគ្គមហេសី នរោត្តមមុនីនាថសីហនុ</div>
                </div>
                <div style="text-align: center; margin-top: 12px;">
                    <div class="moul" id="print-report-title" style="font-size: 14.5px;">
                        របាយការណ៍ចំណូលសិក្សា {report_title_month}{report_subtitle}
                    </div>
                </div>
            </div>

            <!-- ក្បាលទំព័រលើអេក្រង់ Web App -->
            <div class="school-header no-print">
                <div>
                    <div style="font-size: 13px; color: #5f6368;">ប្រព័ន្ធគ្រប់គ្រងគណនេយ្យ និងចំណូលសិក្សា</div>
                    <h2 class="moul" style="color: #1a73e8; font-size: 16px; margin: 5px 0 0 0;">
                        សាលាបឋមសិក្សាសម្តេចព្រះរាជអគ្គមហេសី នរោត្តមមុនីនាថសីហនុ
                    </h2>
                </div>
                <div class="clock-box">
                    <div id="live-date" style="font-size: 12px; color: #3c4043;"></div>
                    <div id="live-clock" style="font-size: 16px;">កំពុងដំណើរការ...</div>
                </div>
            </div>

            {alert_box}

            <!-- ផ្ទាំងសង្ខេបស្ថិតិ៖ សិស្សសរុប សរុបស្រី សរុបចំនួនគ្រូ -->
            <div class="stats-banner">
                <div class="stat-item">
                    <span class="stat-label">👨‍🎓 សិស្សសរុប ({report_title_month})</span>
                    <span class="stat-value" style="color: #1a73e8;">{total_students} នាក់</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">👧 សរុបសិស្សស្រី</span>
                    <span class="stat-value" style="color: #d93025;">{female_students} នាក់</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">👨‍🏫 សរុបចំនួនគ្រូ</span>
                    <span class="stat-value" style="color: #0b8043;">{len(unique_teachers)} នាក់</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">💰 ទឹកប្រាក់សរុបរួម</span>
                    <span class="stat-value" style="color: #202124;">{sum_total:,} ៛</span>
                </div>
            </div>

            <!-- ទម្រង់បញ្ចូលទិន្នន័យ (លាក់ពេលព្រីន) -->
            <form method="POST" class="no-print">
                <div class="form-grid">
                    <div>
                        <label>ខែបង់ប្រាក់៖</label>
                        <select name="pay_month" required>
                            {month_options_form}
                        </select>
                    </div>
                    <div>
                        <label>ឈ្មោះសិស្ស៖</label>
                        <input type="text" name="student_name" placeholder="វាយឈ្មោះសិស្ស..." required>
                    </div>
                    <div>
                        <label>ភេទ៖</label>
                        <select name="gender" required>
                            <option value="ប្រុស">ប្រុស</option>
                            <option value="ស្រី">ស្រី</option>
                        </select>
                    </div>
                    <div>
                        <label>ថ្នាក់រៀន៖</label>
                        <select name="student_class" required>
                            {class_options}
                        </select>
                    </div>
                    <div>
                        <label>ឈ្មោះគ្រូបង្រៀន៖</label>
                        <input type="text" name="teacher_name" placeholder="វាយឈ្មោះគ្រូ..." required>
                    </div>
                    <div>
                        <label>វិធីសាស្ត្របង់ប្រាក់៖</label>
                        <select name="pay_method" required>
                            <option value="សាច់ប្រាក់">សាច់ប្រាក់ (Cash)</option>
                            <option value="QR">ស្កេន QR (Bank)</option>
                        </select>
                    </div>
                    <div>
                        <label>ប្រាក់បង់សរុប (រៀល)៖</label>
                        <input type="number" step="100" name="total_fee" placeholder="ឧ. 80000" required>
                    </div>
                    <div>
                        <button type="submit" class="btn-submit">+ គណនា និងរក្សាទុក</button>
                    </div>
                </div>
            </form>

            <!-- របារច្រោះតាមខែ តាមគ្រូ និងប៊ូតុងព្រីន A4 -->
            <div class="toolbar no-print">
                <form method="GET" style="display: flex; align-items: center; flex-wrap: wrap; gap: 10px;">
                    <label style="margin: 0;">ខែ៖</label>
                    <select name="month" onchange="this.form.submit()" style="width: 170px;">
                        {month_options_filter}
                    </select>
                    <label style="margin: 0;">គ្រូ៖</label>
                    <select name="teacher" onchange="this.form.submit()" style="width: 210px;">
                        {teacher_options_filter}
                    </select>
                </form>
                <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                    <button type="button" onclick="printAllReport()" class="btn-print">
                        🖨️ ព្រីនបញ្ជីលម្អិត (A4)
                    </button>
                    <button type="button" onclick="printTeacherReport()" class="btn-print-teacher">
                        📋 ព្រីនរបាយការណ៍គ្រូ (A4)
                    </button>
                </div>
            </div>

            <!-- តារាងទី ១៖ បញ្ជីលម្អិតសិស្សបង់ប្រាក់ -->
            <div class="student-detail-section">
                <h4 style="margin: 15px 0 5px 0; color: #1a73e8;">១. បញ្ជីលម្អិតសិស្សបង់ប្រាក់</h4>
                <table>
                    <thead>
                        <tr>
                            <th style="width: 35px;">ល.រ</th>
                            <th>កាលបរិច្ឆេទ</th>
                            <th>ឈ្មោះសិស្ស</th>
                            <th style="width: 45px;">ភេទ</th>
                            <th>ថ្នាក់រៀន</th>
                            <th>ឈ្មោះគ្រូ</th>
                            <th>វិធីបង់ប្រាក់</th>
                            <th style="text-align: right;">ប្រាក់បង់សរុប</th>
                            <th style="text-align: right;">ចំណែកគ្រូ (80%)</th>
                            <th style="text-align: right;">ចំណែកសាលា (20%)</th>
                        </tr>
                    </thead>
                    <tbody>
                        {table_rows if table_rows else '<tr><td colspan="10" style="text-align: center; padding: 20px; color: #777;">មិនទាន់មានទិន្នន័យសិស្សបង់ប្រាក់សម្រាប់ខែនេះនៅឡើយទេ</td></tr>'}
                    </tbody>
                    <tfoot>
                        <tr style="background-color: #f8f9fa; font-weight: bold;">
                            <td colspan="7" style="text-align: right;">សរុបរួម ({total_students} នាក់ / ស្រី {female_students} នាក់)៖</td>
                            <td style="text-align: right; color: #1a73e8;">{sum_total:,} ៛</td>
                            <td style="text-align: right; color: #137333;">{sum_teacher:,} ៛</td>
                            <td style="text-align: right; color: #c5221f;">{sum_school:,} ៛</td>
                        </tr>
                    </tfoot>
                </table>
            </div>

            <!-- តារាងទី ២៖ របាយការណ៍សង្ខេបតាមគ្រូបង្រៀន -->
            <div style="margin-top: 25px;">
                <h4 style="margin: 15px 0 5px 0; color: #e37400;">២. របាយការណ៍សង្ខេបតាមគ្រូបង្រៀន (សរុបគ្រូ៖ {len(unique_teachers)} នាក់)</h4>
                <table>
                    <thead>
                        <tr>
                            <th style="width: 35px;">ល.រ</th>
                            <th>ឈ្មោះគ្រូបង្រៀន</th>
                            <th style="text-align: center;">សិស្សសរុប</th>
                            <th style="text-align: center;">សិស្សស្រី</th>
                            <th style="text-align: right;">ប្រាក់បង់សរុប</th>
                            <th style="text-align: right;">ចំណែកគ្រូ (80%)</th>
                            <th style="text-align: right;">ចំណែកសាលា (20%)</th>
                        </tr>
                    </thead>
                    <tbody>
                        {teacher_rows if teacher_rows else '<tr><td colspan="7" style="text-align: center; padding: 15px; color: #777;">មិនទាន់មានទិន្នន័យគ្រូនៅឡើយទេ</td></tr>'}
                    </tbody>
                    <tfoot>
                        <tr style="background-color: #f8f9fa; font-weight: bold;">
                            <td colspan="2" style="text-align: right;">សរុបរួម ({len(unique_teachers)} នាក់)៖</td>
                            <td style="text-align: center;">{total_students} នាក់</td>
                            <td style="text-align: center; color: #d93025;">{female_students} នាក់</td>
                            <td style="text-align: right; color: #1a73e8;">{sum_total:,} ៛</td>
                            <td style="text-align: right; color: #137333;">{sum_teacher:,} ៛</td>
                            <td style="text-align: right; color: #c5221f;">{sum_school:,} ៛</td>
                        </tr>
                    </tfoot>
                </table>
            </div>

            <!-- សង្ខេបសាច់ប្រាក់ និង QR -->
            <div class="summary-cards">
                <div class="card">
                    <div style="font-size: 12px; color: #555;">សរុបសាច់ប្រាក់ (Cash)</div>
                    <div style="font-size: 16px; font-weight: bold; color: #137333;">{sum_cash:,} ៛</div>
                </div>
                <div class="card">
                    <div style="font-size: 12px; color: #555;">សរុបស្កេន QR (Bank)</div>
                    <div style="font-size: 16px; font-weight: bold; color: #1a73e8;">{sum_qr:,} ៛</div>
                </div>
                <div class="card">
                    <div style="font-size: 12px; color: #555;">ចំណែកគ្រូសរុប (80%)</div>
                    <div style="font-size: 16px; font-weight: bold; color: #137333;">{sum_teacher:,} ៛</div>
                </div>
                <div class="card">
                    <div style="font-size: 12px; color: #555;">ចំណែកសាលាសរុប (20%)</div>
                    <div style="font-size: 16px; font-weight: bold; color: #c5221f;">{sum_school:,} ៛</div>
                </div>
            </div>

            <!-- ហត្ថលេខាផ្លូវការសម្រាប់ព្រីន A4 -->
            <div class="print-only" style="margin-top: 35px;">
                <div style="display: flex; justify-content: space-between; text-align: center; font-size: 13px;">
                    <div style="width: 45%;">
                        <div>បានឃើញ និងឯកភាព</div>
                        <div class="moul" style="font-size: 12px; margin-top: 5px;">នាយកសាលា</div>
                    </div>
                    <div style="width: 45%;">
                        <div>ថ្ងៃ............ខែ............ឆ្នាំ........ ព.ស. ២៥៧០</div>
                        <div>ធ្វើនៅ...................... ថ្ងៃទី....... ខែ............ ឆ្នាំ ២០២៦</div>
                        <div class="moul" style="font-size: 12px; margin-top: 5px;">គណនេយ្យករ</div>
                    </div>
                </div>
            </div>
        </div>

        <script>
            function updateClock() {{
                const now = new Date();
                const optionsDate = {{ weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' }};
                document.getElementById('live-date').innerText = now.toLocaleDateString('km-KH', optionsDate);
                document.getElementById('live-clock').innerText = now.toLocaleTimeString('en-US', {{ hour12: true }});
            }}
            setInterval(updateClock, 1000);
            updateClock();

            function printAllReport() {{
                document.body.classList.remove('print-teacher-mode');
                document.getElementById('print-report-title').innerText = "របាយការណ៍ចំណូលសិក្សាលម្អិត {report_title_month}{report_subtitle}";
                window.print();
            }}

            function printTeacherReport() {{
                document.body.classList.add('print-teacher-mode');
                document.getElementById('print-report-title').innerText = "របាយការណ៍សង្ខេបចំណូលតាមគ្រូបង្រៀន {report_title_month}";
                window.print();
            }}
        </script>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(debug=True)
