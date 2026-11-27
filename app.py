import os
import json
from datetime import datetime
from flask import Flask, request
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
sheet = client.open("School_Income_2026").sheet1

@app.route("/", methods=["GET", "POST"])
def home():
    result_html = ""
    
    if request.method == "POST":
        student_name = request.form.get("student_name")
        total_fee = int(request.form.get("total_fee"))
        
        teacher_share = int(total_fee * 0.80)
        school_share = int(total_fee * 0.20)
        date_now = datetime.now().strftime("%Y-%m-%d %H:%M")

        # បញ្ជូនទិន្នន័យចូលទៅក្នុង Google Sheets
        sheet.append_row([date_now, student_name, total_fee, teacher_share, school_share])
        
        result_html = f"""
        <div style="margin-top: 20px; padding: 15px; background-color: #e8f0fe; border-radius: 8px; text-align: left;">
            <p style="color: #0b8043; font-weight: bold; margin: 0;">✓ បានរក្សាទុកទិន្នន័យរបស់ {student_name} ({total_fee:,} ៛) ចូល Google Sheets រួចរាល់!</p>
        </div>
        """

    # ទាញទិន្នន័យទាំងអស់ពី Google Sheets មកបង្ហាញជាតារាង
    records = sheet.get_all_values()[1:]
    table_rows = ""
    grand_total = 0

    for row in records:
        if len(row) >= 5:
            date_val, name_val, fee_val, teacher_val, school_val = row[:5]
            grand_total += int(fee_val)
            table_rows += f"""
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">{date_val}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{name_val}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">{int(fee_val):,} ៛</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right; color: green;">{int(teacher_val):,} ៛</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right; color: #d93025;">{int(school_val):,} ៛</td>
            </tr>
            """

    return f"""
    <div style="font-family: 'Khmer OS Siemreap', sans-serif; max-width: 750px; margin: 30px auto; padding: 25px; border: 1px solid #ddd; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
        <h2 style="color: #1a73e8; text-align: center;">ប្រព័ន្ធគណនា និងកត់ត្រាចំណូលសិក្សា</h2>
        
        <form method="POST" style="max-width: 450px; margin: 0 auto;">
            <label>ឈ្មោះសិស្ស៖</label><br>
            <input type="text" name="student_name" required style="width: 100%; padding: 8px; margin: 8px 0 15px 0; box-sizing: border-box;"><br>
            
            <label>ចំនួនទឹកប្រាក់សរុប (រៀល)៖</label><br>
            <input type="number" step="100" name="total_fee" required style="width: 100%; padding: 8px; margin: 8px 0 20px 0; box-sizing: border-box;"><br>
            
            <button type="submit" style="width: 100%; padding: 10px; background-color: #1a73e8; color: white; border: none; border-radius: 5px; font-size: 16px; cursor: pointer;">
                គណនា និងរក្សាទុក
            </button>
        </form>
        
        {result_html}

        <hr style="margin: 30px 0; border: 0; border-top: 1px solid #eee;">

        <h3 style="color: #333;">បញ្ជីទិន្នន័យក្នុង Google Sheets (សរុបរួម៖ <span style="color: #1a73e8;">{grand_total:,} ៛</span>)</h3>
        <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
            <thead>
                <tr style="background-color: #f1f3f4; text-align: left;">
                    <th style="padding: 10px; border: 1px solid #ddd;">កាលបរិច្ឆេទ</th>
                    <th style="padding: 10px; border: 1px solid #ddd;">ឈ្មោះសិស្ស</th>
                    <th style="padding: 10px; border: 1px solid #ddd; text-align: right;">ប្រាក់បង់សរុប</th>
                    <th style="padding: 10px; border: 1px solid #ddd; text-align: right;">ចំណែកគ្រូ (80%)</th>
                    <th style="padding: 10px; border: 1px solid #ddd; text-align: right;">ចំណែកសាលា (20%)</th>
                </tr>
            </thead>
            <tbody>
                {table_rows if table_rows else '<tr><td colspan="5" style="text-align: center; padding: 15px; color: #777;">មិនទាន់មានទិន្នន័យនៅឡើយទេ</td></tr>'}
            </tbody>
        </table>
    </div>
    """

if __name__ == "__main__":
    app.run(debug=True)
