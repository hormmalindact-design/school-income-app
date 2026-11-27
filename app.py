import csv
import os
from datetime import datetime
from flask import Flask, request

app = Flask(__name__)

# កំណត់ឱ្យឯកសារ records.csv រក្សាទុកនៅក្នុង Folder តែមួយជាមួយ app.py ជានិច្ច
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(BASE_DIR, "records.csv")

@app.route("/", methods=["GET", "POST"])
def home():
    result_html = ""
    
    if request.method == "POST":
        student_name = request.form.get("student_name")
        total_fee = int(request.form.get("total_fee"))
        
        teacher_share = int(total_fee * 0.80)
        school_share = int(total_fee * 0.20)
        date_now = datetime.now().strftime("%Y-%m-%d %H:%M")

        file_exists = os.path.isfile(CSV_FILE)
        with open(CSV_FILE, mode="a", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["កាលបរិច្ឆេទ", "ឈ្មោះសិស្ស", "ប្រាក់បង់សរុប (រៀល)", "ចំណែកគ្រូ 80%", "ចំណែកសាលា 20%"])
            
            writer.writerow([date_now, student_name, total_fee, teacher_share, school_share])
        
        result_html = f"""
        <div style="margin-top: 20px; padding: 15px; background-color: #e8f0fe; border-radius: 8px; text-align: left;">
            <h3 style="color: #1a73e8; margin-top: 0;">លទ្ធផលបែងចែកចំណូល៖</h3>
            <p><strong>ឈ្មោះសិស្ស៖</strong> {student_name}</p>
            <p><strong>ប្រាក់បង់សរុប៖</strong> {total_fee:,} ៛</p>
            <p style="color: green;"><strong>ចំណែកគ្រូ (80%)៖</strong> {teacher_share:,} ៛</p>
            <p style="color: #d93025;"><strong>ចំណែកសាលា (20%)៖</strong> {school_share:,} ៛</p>
            <p style="color: #0b8043; font-size: 14px; margin-bottom: 0;">✓ បានរក្សាទុកចូលក្នុងឯកសារ records.csv រួចរាល់!</p>
        </div>
        """

    return f"""
    <div style="font-family: 'Khmer OS Siemreap', sans-serif; max-width: 450px; margin: 50px auto; padding: 25px; border: 1px solid #ddd; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
        <h2 style="color: #1a73e8; text-align: center;">ប្រព័ន្ធគណនាចំណូលសិក្សា</h2>
        
        <form method="POST">
            <label>ឈ្មោះសិស្ស៖</label><br>
            <input type="text" name="student_name" required style="width: 100%; padding: 8px; margin: 8px 0 15px 0; box-sizing: border-box;"><br>
            
            <label>ចំនួនទឹកប្រាក់សរុប (រៀល)៖</label><br>
            <input type="number" step="100" name="total_fee" required style="width: 100%; padding: 8px; margin: 8px 0 20px 0; box-sizing: border-box;"><br>
            
            <button type="submit" style="width: 100%; padding: 10px; background-color: #1a73e8; color: white; border: none; border-radius: 5px; font-size: 16px; cursor: pointer;">
                គណនា និងរក្សាទុក
            </button>
        </form>
        
        {result_html}
    </div>
    """

if __name__ == "__main__":
    app.run(debug=True)