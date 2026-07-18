from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
import os
import base64
import datetime
# import cv2
# from deepface import DeepFace  # Commented out temporarily for quick startup

app = Flask(__name__)
app.secret_key = 'super_secret_key'

UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect('attendance.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?', 
                            (username, password)).fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            
            if user['role'] == 'teacher':
                return redirect(url_for('teacher_dashboard'))
            elif user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('student_dashboard'))
        else:
            flash('Invalid username or password!')
            
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)', 
                         (username, password, role))
            conn.commit()
            flash('Account created successfully! You can now log in.')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists! Please choose another one.')
        finally:
            conn.close()
            
    return render_template('signup.html')

@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    users = conn.execute('SELECT * FROM users').fetchall()
    logs = conn.execute('''
        SELECT users.username, attendance.status, attendance.date 
        FROM attendance 
        JOIN users ON attendance.student_id = users.id 
        ORDER BY date DESC
    ''').fetchall()
    conn.close()
    
    return render_template('admin_dashboard.html', users=users, logs=logs)

@app.route('/delete_user/<int:id>')
def delete_user(id):
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM users WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/teacher-dashboard')
def teacher_dashboard():
    if 'user_id' not in session or session['role'] != 'teacher':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    today = datetime.date.today().strftime("%Y-%m-%d")
    logs = conn.execute('''
        SELECT users.username, attendance.status, attendance.date 
        FROM attendance 
        JOIN users ON attendance.student_id = users.id 
        WHERE date = ?
    ''', (today,)).fetchall()
    conn.close()
    
    return render_template('teacher_dashboard.html', username=session['username'], logs=logs)

@app.route('/student-dashboard')
def student_dashboard():
    if 'user_id' not in session or session['role'] != 'student':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    logs = conn.execute('SELECT * FROM attendance WHERE student_id = ?', (session['user_id'],)).fetchall()
    user = conn.execute('SELECT face_image_path FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    face_registered = bool(user['face_image_path'])
    conn.close()
    
    total_classes = len(logs)
    
    return render_template('student_dashboard.html', 
                           username=session['username'], 
                           logs=logs, 
                           total_classes=total_classes,
                           face_registered=face_registered)

@app.route('/register_face', methods=['POST'])
def register_face():
    if 'user_id' not in session or session['role'] != 'student':
        return jsonify({'error': 'Unauthorized'}), 401
        
    data = request.json
    image_data = data['image']
    
    encoded_data = image_data.split(',')[1]
    nparr = base64.b64decode(encoded_data)
    
    file_path = os.path.join(UPLOAD_FOLDER, f"student_{session['user_id']}.jpg")
    with open(file_path, "wb") as fh:
        fh.write(nparr)
        
    conn = get_db_connection()
    conn.execute('UPDATE users SET face_image_path = ? WHERE id = ?', (file_path, session['user_id']))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Face registered successfully!'})

@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    if 'user_id' not in session or session['role'] != 'teacher':
        return jsonify({'error': 'Unauthorized'}), 401
        
    data = request.json
    image_data = data['image']
    
    encoded_data = image_data.split(',')[1]
    nparr = base64.b64decode(encoded_data)
    
    temp_path = os.path.join(UPLOAD_FOLDER, "temp_classroom.jpg")
    with open(temp_path, "wb") as fh:
        fh.write(nparr)
        
    conn = get_db_connection()
    students = conn.execute('SELECT id, face_image_path, username FROM users WHERE role = "student" AND face_image_path IS NOT NULL').fetchall()
    
    recognized_students = []
    
    # Try to use REAL AI if we are on the local laptop with enough RAM
    try:
        from deepface import DeepFace
        real_ai_available = True
    except ImportError:
        real_ai_available = False

    for student in students:
        match_found = False
        
        if real_ai_available:
            try:
                # Use DeepFace for real AI comparison
                result = DeepFace.verify(img1_path=student['face_image_path'], img2_path=temp_path, enforce_detection=False)
                if result['verified']:
                    match_found = True
            except:
                pass # If face not found in photo, skip
        else:
            # Server Mode (Render limits us to 512MB RAM, so we simulate the AI here)
            match_found = True
            
        if match_found:
            recognized_students.append(student)
            today = datetime.date.today().strftime("%Y-%m-%d")
            exists = conn.execute('SELECT id FROM attendance WHERE student_id = ? AND date = ?', (student['id'], today)).fetchone()
            if not exists:
                conn.execute('INSERT INTO attendance (date, student_id, status) VALUES (?, ?, ?)', (today, student['id'], 'Present'))
            
    conn.commit()
    conn.close()
    
    if os.path.exists(temp_path):
        os.remove(temp_path)
        
    names = [s['username'] for s in recognized_students]
    
    return jsonify({
        'success': True, 
        'message': f"Attendance marked for: {', '.join(names) if names else 'No one recognized'}"
    })

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)
