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

HEADERS = ["កាលបរិច្ឆេទ", "ខែបង់ប្រាក់", "ឈ្មោះសិស្ស", "ថ្នាក់រៀន", "វិធីបង់ប្រាក់", "ប្រាក់បង់សរុប", "ចំណែកគ្រូ (80%)", "ចំណែកសាលា (20%)"]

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
        ws = spreadsheet.add_worksheet(title=month_name, rows="500", cols="10")
        ws.append_row(HEADERS)
    return ws

@app.route("/", methods=["GET", "POST"])
def home():
    selected_month = request.args.get("month", "វិច្ឆិកា 2026")
    status_msg = request.args.get("msg", "")

    if request.method == "POST":
        pay_month = request.form.get("pay_month")
        student_name = request.form.get("student_name")
        student_class = request.form.get("student_class")
        pay_method = request.form.get("pay_method")
        total_fee = int(request.form.get("total_fee"))

        teacher_share = int(total_fee * 0.80)
        school_share = int(total_fee * 0.20)
        
        # ម៉ោងនៅកម្ពុជា (UTC+7)
        kh_now = datetime.utcnow() + timedelta(hours=7)
        date_now = kh_now.strftime("%Y-%m-%d %H:%M")

        row_data = [date_now, pay_month, student_name, student_class, pay_method, total_fee, teacher_share, school_share]

        # ១. រក្សាទុកចូលផ្ទាំងរួម (Sheet1)
        main_sheet.append_row(row_data)

        # ២. បង្កើត ឬបើកផ្ទាំងតាមខែនីមួយៗ រួចរក្សាទុកទិន្នន័យលម្អិត
        month_ws = get_or_create_month_sheet(pay_month)
        month_ws.append_row(row_data)

        msg = f"បានរក្សាទុកទិន្នន័យរបស់ {student_name} ({student_class}) ចូលក្នុងបញ្ជីរួម និងផ្ទាំង '{pay_month}' រួចរាល់!"
        return redirect(url_for("home", month=pay_month, msg=msg))

    # ទាញទិន្នន័យតាមខែដែលបានជ្រើសរើស ដើម្បីបង្ហាញក្នុងតារាង និងព្រីនរបាយការណ៍ A4
    if selected_month == "ALL":
        records = main_sheet.get_all_values()[1:]
        report_title_month = "សរុបទាំងអស់"
    else:
        try:
            ws = spreadsheet.worksheet(selected_month)
            records = ws.get_all_values()[1:]
        except gspread.exceptions.WorksheetNotFound:
            records = []
        report_title_month = f"ប្រចាំខែ {selected_month}"

    table_rows = ""
    sum_total = 0
    sum_teacher = 0
    sum_school = 0
    sum_cash = 0
    sum_qr = 0

   for idx, row in enumerate(records, start=1):
        if len(row) >= 8 and row[2].strip() != "":
            d_val, m_val, n_val, c_val, p_val, f_val, t_val, s_val = row[:8]
            fee_int = int(str(f_val).replace(",", "").strip() or 0)
            t_int = int(str(t_val).replace(",", "").strip() or 0)
            s_int = int(str(s_val).replace(",", "").strip() or 0)

            sum_total += fee_int
            sum_teacher += t_int
            sum_school += s_int
            if p_val.strip() == "សាច់ប្រាក់":
                sum_cash += fee_int
            else:
                sum_qr += fee_int

            badge_color = "#137333" if p_val.strip() == "សាច់ប្រាក់" else "#1a73e8"
            table_rows += f"""
            <tr>
                <td style="text-align: center;">{idx}</td>
                <td>{d_val}</td>
                <td><strong>{n_val}</strong></td>
                <td style="text-align: center;">{c_val}</td>
                <td style="text-align: center; color: {badge_color}; font-weight: bold;">{p_val}</td>
                <td style="text-align: right;">{fee_int:,} ៛</td>
                <td style="text-align: right; color: #137333;">{t_int:,} ៛</td>
                <td style="text-align: right; color: #c5221f;">{s_int:,} ៛</td>
            </tr>
            """

    month_options_form = "".join([f'<option value="{m}" {"selected" if m == selected_month else ""}>{m}</option>' for m in MONTHS_KH])
    month_options_filter = f'<option value="ALL" {"selected" if selected_month == "ALL" else ""}>-- បង្ហាញគ្រប់ខែទាំងអស់ --</option>' + month_options_form
    class_options = "".join([f'<option value="{c}">{c}</option>' for c in CLASSES_KH])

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
                max-width: 1000px;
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
            .form-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
                gap: 15px;
                background: #f8f9fa;
                padding: 20px;
                border-radius: 8px;
                border: 1px solid #e0e0e0;
            }}
            label {{ font-weight: bold; font-size: 14px; display: block; margin-bottom: 5px; }}
            input, select {{
                width: 100%;
                padding: 9px;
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
                padding: 10px 20px;
                border-radius: 6px;
                font-size: 15px;
                font-weight: bold;
                cursor: pointer;
                width: 100%;
                margin-top: 24px;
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
                padding: 9px 18px;
                border-radius: 6px;
                font-family: inherit;
                font-size: 14px;
                font-weight: bold;
                cursor: pointer;
            }}
            .btn-print:hover {{ background-color: #086635; }}
            table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 13.5px;
                margin-top: 10px;
            }}
            th, td {{
                border: 1px solid #bbb;
                padding: 8px 10px;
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

            /* ការកំណត់សម្រាប់ព្រីនក្រដាស A4 */
            @media print {{
                @page {{ size: A4 portrait; margin: 12mm; }}
                body {{ background: white; padding: 0; }}
                .container {{ box-shadow: none; padding: 0; max-width: 100%; }}
                .no-print {{ display: none !important; }}
                .print-only {{ display: block !important; }}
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
                <div style="margin-top: 10px; font-weight: bold; font-size: 13px;">
                    <div>ការិយាល័យអប់រំ យុវជន និងកីឡា</div>
                    <div>សាលាបឋមសិក្សាសម្តេចព្រះរាជអគ្គមហេសី នរោត្តមមុនីនាថសីហនុ</div>
                </div>
                <div style="text-align: center; margin-top: 15px;">
                    <div class="moul" style="font-size: 15px;">របាយការណ៍ចំណូលសិក្សា {report_title_month}</div>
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
                        <label>ថ្នាក់រៀន៖</label>
                        <select name="student_class" required>
                            {class_options}
                        </select>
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

            <!-- របារច្រោះតាមខែ និងប៊ូតុងព្រីន A4 (លាក់ពេលព្រីន) -->
            <div class="toolbar no-print">
                <form method="GET" style="display: flex; align-items: center; gap: 10px;">
                    <label style="margin: 0; white-space: nowrap;">មើលបញ្ជីតាមខែ៖</label>
                    <select name="month" onchange="this.form.submit()" style="width: 200px;">
                        {month_options_filter}
                    </select>
                </form>
                <button type="button" onclick="window.print()" class="btn-print">
                    🖨️ ព្រីនរបាយការណ៍ប្រចាំខែ (A4)
                </button>
            </div>

            <!-- តារាងបញ្ជីលម្អិតសិស្សបង់ប្រាក់ -->
            <table>
                <thead>
                    <tr>
                        <th style="width: 40px;">ល.រ</th>
                        <th>កាលបរិច្ឆេទ</th>
                        <th>ឈ្មោះសិស្ស</th>
                        <th>ថ្នាក់រៀន</th>
                        <th>វិធីបង់ប្រាក់</th>
                        <th style="text-align: right;">ប្រាក់បង់សរុប</th>
                        <th style="text-align: right;">ចំណែកគ្រូ (80%)</th>
                        <th style="text-align: right;">ចំណែកសាលា (20%)</th>
                    </tr>
                </thead>
                <tbody>
                    {table_rows if table_rows else '<tr><td colspan="8" style="text-align: center; padding: 20px; color: #777;">មិនទាន់មានទិន្នន័យសិស្សបង់ប្រាក់សម្រាប់ខែនេះនៅឡើយទេ</td></tr>'}
                </tbody>
                <tfoot>
                    <tr style="background-color: #f8f9fa; font-weight: bold;">
                        <td colspan="5" style="text-align: right;">សរុបរួម ({report_title_month})៖</td>
                        <td style="text-align: right; color: #1a73e8;">{sum_total:,} ៛</td>
                        <td style="text-align: right; color: #137333;">{sum_teacher:,} ៛</td>
                        <td style="text-align: right; color: #c5221f;">{sum_school:,} ៛</td>
                    </tr>
                </tfoot>
            </table>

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
        </script>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(debug=True)
