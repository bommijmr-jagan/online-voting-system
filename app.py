import sqlite3
import random
import string
from datetime import datetime, date
from flask import Flask, render_template, request, redirect, url_for, session, flash
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'super-secure-vote-secret'
DB_FILE = os.environ.get(
    'DATABASE_PATH',
    '/tmp/voting.db' if os.environ.get('VERCEL') else 'voting.db'
)
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    # Voters
    c.execute('''CREATE TABLE IF NOT EXISTS voters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        aadhar TEXT UNIQUE,
        name TEXT,
        dob TEXT,
        email TEXT,
        phone TEXT,
        voter_id TEXT UNIQUE,
        password TEXT,
        status TEXT DEFAULT 'pending',
        has_voted BOOLEAN DEFAULT 0
    )''')
    # Candidates
    c.execute('''CREATE TABLE IF NOT EXISTS candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        aadhar TEXT UNIQUE,
        name TEXT,
        dob TEXT,
        party TEXT,
        qualification TEXT,
        party_symbol TEXT,
        status TEXT DEFAULT 'pending',
        votes INTEGER DEFAULT 0
    )''')
    # OTPs
    c.execute('''CREATE TABLE IF NOT EXISTS otps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        voter_id TEXT,
        otp TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    # Election Settings
    c.execute('''CREATE TABLE IF NOT EXISTS election_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        is_open BOOLEAN DEFAULT 0
    )''')
    
    # Init settings if empty
    c.execute('SELECT COUNT(*) FROM election_settings')
    if c.fetchone()[0] == 0:
        c.execute('INSERT INTO election_settings (is_open) VALUES (0)')
        
    conn.commit()
    conn.close()

init_db()

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def calculate_age(born_str):
    born = datetime.strptime(born_str, '%Y-%m-%d').date()
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/voter/register', methods=['GET', 'POST'])
def voter_register():
    today = date.today()
    # Handle leap years safely
    try:
        max_date = today.replace(year=today.year - 18).strftime('%Y-%m-%d')
    except ValueError:
        max_date = today.replace(year=today.year - 18, month=2, day=28).strftime('%Y-%m-%d')

    if request.method == 'POST':
        name = request.form['name']
        aadhar = request.form['aadhar']
        dob = request.form['dob']
        email = request.form['email']
        phone = request.form['phone']
        
        if len(aadhar) != 12 or not aadhar.isdigit():
            flash("Aadhar must be exactly 12 digits.", "danger")
            return redirect(url_for('voter_register'))
            
        age = calculate_age(dob)
        if age < 18:
            flash("You must be at least 18 years old to register as a voter.", "danger")
            return redirect(url_for('voter_register'))
            
        try:
            conn = get_db()
            conn.execute('INSERT INTO voters (aadhar, name, dob, email, phone) VALUES (?, ?, ?, ?, ?)', 
                         (aadhar, name, dob, email, phone))
            conn.commit()
            conn.close()
            flash("Application submitted successfully! Wait for admin approval.", "success")
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            conn.close()
            flash("Aadhar already registered.", "danger")
            
    return render_template('voter_register.html', max_date=max_date)

@app.route('/candidate/register', methods=['GET', 'POST'])
def candidate_register():
    today = date.today()
    try:
        max_date = today.replace(year=today.year - 25).strftime('%Y-%m-%d')
    except ValueError:
        max_date = today.replace(year=today.year - 25, month=2, day=28).strftime('%Y-%m-%d')

    if request.method == 'POST':
        name = request.form['name']
        aadhar = request.form['aadhar']
        dob = request.form['dob']
        party = request.form['party']
        qual = request.form['qualification']
        
        party_symbol_path = None
        if 'party_symbol' in request.files:
            file = request.files['party_symbol']
            if file.filename != '':
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                party_symbol_path = filename
        
        if len(aadhar) != 12 or not aadhar.isdigit():
            flash("Aadhar must be exactly 12 digits.", "danger")
            return redirect(url_for('candidate_register'))
            
        age = calculate_age(dob)
        if age < 25:
            flash("You must be at least 25 years old to register as a candidate.", "danger")
            return redirect(url_for('candidate_register'))
            
        try:
            conn = get_db()
            conn.execute('INSERT INTO candidates (aadhar, name, dob, party, qualification, party_symbol) VALUES (?, ?, ?, ?, ?, ?)', 
                         (aadhar, name, dob, party, qual, party_symbol_path))
            conn.commit()
            conn.close()
            flash("Nomination submitted successfully! Wait for admin approval.", "success")
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            conn.close()
            flash("Aadhar already registered.", "danger")
            
    return render_template('candidate_register.html', max_date=max_date)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if request.form['username'] == 'admin' and request.form['password'] == 'admin123':
            session['admin'] = True
            return redirect(url_for('admin_dashboard'))
        flash("Invalid admin credentials.", "danger")
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin'):
        return redirect(url_for('admin_login'))
        
    conn = get_db()
    pending_voters_raw = conn.execute("SELECT * FROM voters WHERE status='pending'").fetchall()
    pending_candidates = conn.execute("SELECT * FROM candidates WHERE status='pending'").fetchall()
    approved_voters = conn.execute("SELECT * FROM voters WHERE status='approved'").fetchall()
    election = conn.execute("SELECT * FROM election_settings ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    
    # Calculate age for display
    voters = []
    for v in pending_voters_raw:
        v_dict = dict(v)
        v_dict['age'] = calculate_age(v['dob'])
        voters.append(v_dict)
    
    return render_template('admin_dashboard.html', voters=voters, candidates=pending_candidates, approved_voters=approved_voters, is_open=election['is_open'])

@app.route('/admin/approve_voter/<int:id>')
def approve_voter(id):
    if not session.get('admin'): return redirect(url_for('admin_login'))
    voter_id = 'VTR' + str(random.randint(100000, 999999))
    password = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
    
    conn = get_db()
    conn.execute("UPDATE voters SET status='approved', voter_id=?, password=? WHERE id=?", (voter_id, password, id))
    conn.commit()
    conn.close()
    flash(f"Voter Approved! ID: {voter_id}, Password: {password} (Write this down!)", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/reject_voter/<int:id>')
def reject_voter(id):
    if not session.get('admin'): return redirect(url_for('admin_login'))
    conn = get_db()
    conn.execute("UPDATE voters SET status='rejected' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash("Voter Rejected.", "info")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/approve_candidate/<int:id>')
def approve_candidate(id):
    if not session.get('admin'): return redirect(url_for('admin_login'))
    conn = get_db()
    conn.execute("UPDATE candidates SET status='approved' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash("Candidate Approved!", "success")
    return redirect(url_for('admin_dashboard'))
    
@app.route('/admin/reject_candidate/<int:id>')
def reject_candidate(id):
    if not session.get('admin'): return redirect(url_for('admin_login'))
    conn = get_db()
    conn.execute("UPDATE candidates SET status='rejected' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash("Candidate Rejected.", "info")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/toggle_election')
def toggle_election():
    if not session.get('admin'): return redirect(url_for('admin_login'))
    conn = get_db()
    current = conn.execute("SELECT is_open FROM election_settings ORDER BY id DESC LIMIT 1").fetchone()['is_open']
    conn.execute("UPDATE election_settings SET is_open=?", (not current,))
    conn.commit()
    conn.close()
    flash("Election status changed.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/voter/login', methods=['GET', 'POST'])
def voter_login():
    if request.method == 'POST':
        v_id = request.form['voter_id']
        pwd = request.form['password']
        
        conn = get_db()
        voter = conn.execute("SELECT * FROM voters WHERE voter_id=? AND password=? AND status='approved'", (v_id, pwd)).fetchone()
        
        if voter:
            if voter['has_voted']:
                conn.close()
                flash("You have already cast your vote.", "warning")
                return redirect(url_for('index'))
                
            otp = str(random.randint(100000, 999999))
            conn.execute("INSERT INTO otps (voter_id, otp) VALUES (?, ?)", (v_id, otp))
            conn.commit()
            conn.close()
            
            session['pending_voter_id'] = v_id
            flash(f"DEMO OTP: {otp}", "info")
            return redirect(url_for('voter_otp'))
            
        flash("Invalid Voter ID or Password.", "danger")
        conn.close()
    return render_template('voter_login.html')

@app.route('/voter/otp', methods=['GET', 'POST'])
def voter_otp():
    if 'pending_voter_id' not in session: return redirect(url_for('voter_login'))
    
    if request.method == 'POST':
        otp = request.form['otp']
        v_id = session['pending_voter_id']
        
        conn = get_db()
        stored_otp = conn.execute("SELECT * FROM otps WHERE voter_id=? ORDER BY id DESC LIMIT 1", (v_id,)).fetchone()
        
        if stored_otp and stored_otp['otp'] == otp:
            conn.execute("DELETE FROM otps WHERE voter_id=?", (v_id,))
            conn.commit()
            conn.close()
            session['authenticated_voter'] = v_id
            return redirect(url_for('cast_vote'))
            
        flash("Invalid OTP.", "danger")
        if stored_otp:
            flash(f"DEMO OTP: {stored_otp['otp']}", "info")
        conn.close()
    return render_template('voter_otp.html')

@app.route('/cast_vote', methods=['GET', 'POST'])
def cast_vote():
    if 'authenticated_voter' not in session: return redirect(url_for('index'))
    v_id = session['authenticated_voter']
    
    conn = get_db()
    election = conn.execute("SELECT is_open FROM election_settings ORDER BY id DESC LIMIT 1").fetchone()
    
    if not election['is_open']:
        conn.close()
        return render_template('election_closed.html')
        
    voter = conn.execute("SELECT has_voted FROM voters WHERE voter_id=?", (v_id,)).fetchone()
    if voter['has_voted']:
        conn.close()
        flash("You have already voted.", "warning")
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        candidate_id = request.form['candidate_id']
        conn.execute("UPDATE candidates SET votes = votes + 1 WHERE id=?", (candidate_id,))
        conn.execute("UPDATE voters SET has_voted = 1 WHERE voter_id=?", (v_id,))
        conn.commit()
        conn.close()
        session.clear()
        return render_template('vote_success.html')
        
    candidates = conn.execute("SELECT * FROM candidates WHERE status='approved'").fetchall()
    conn.close()
    return render_template('cast_vote.html', candidates=candidates)

@app.route('/results')
def results():
    if not session.get('admin'):
        flash("Only Administrators can view the election results.", "warning")
        return redirect(url_for('index'))
        
    conn = get_db()
    candidates = conn.execute("SELECT * FROM candidates WHERE status='approved'").fetchall()
    conn.close()
    return render_template('results.html', candidates=candidates)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
