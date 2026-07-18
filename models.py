import sqlite3
import os

DB_NAME = "attendance.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Create Users table (added face_image_path)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            face_image_path TEXT
        )
    ''')
    
    # Create Attendance table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            student_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES users(id)
        )
    ''')
    
    # Insert some dummy data for testing if table is empty
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO users (username, password, role) VALUES ('admin', 'admin123', 'admin')")
        cursor.execute("INSERT INTO users (username, password, role) VALUES ('teacher1', 'pass123', 'teacher')")
        cursor.execute("INSERT INTO users (username, password, role) VALUES ('student1', 'pass123', 'student')")
        
    conn.commit()
    conn.close()

if __name__ == "__main__":
    # If the DB already exists, we might need to delete it so the new schema applies for beginners
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
        print("Old database removed.")
        
    init_db()
    print("New Database initialized successfully with Attendance tracking!")
