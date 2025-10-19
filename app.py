from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, datetime
from pathlib import Path

app = Flask(__name__)
app.secret_key = "library_secret"
DB_PATH = "library.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if Path(DB_PATH).exists():
        return
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT)''')
    cur.execute('''CREATE TABLE books(id INTEGER PRIMARY KEY, title TEXT, author TEXT, total_copies INTEGER, available_copies INTEGER)''')
    cur.execute('''CREATE TABLE students(id INTEGER PRIMARY KEY, name TEXT)''')
    cur.execute('''CREATE TABLE issued(id INTEGER PRIMARY KEY, book_id INTEGER, student_id INTEGER, issue_date TEXT, return_date TEXT)''')
    cur.execute("INSERT INTO users(username,password,role) VALUES('admin','admin123','admin')")
    conn.commit()
    conn.close()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method=='POST':
        username=request.form['username']
        password=request.form['password']
        role=request.form.get('role','student')
        conn=get_db_connection()
        conn.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",(username,password,role))
        conn.commit()
        conn.close()
        flash("Account created!")
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        username=request.form['username']
        password=request.form['password']
        conn=get_db_connection()
        user=conn.execute("SELECT * FROM users WHERE username=? AND password=?",(username,password)).fetchone()
        conn.close()
        if user:
            session['user']=user['username']
            session['role']=user['role']
            flash("Welcome "+username)
            if user['role']=='admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('student_dashboard'))
        else:
            flash("Invalid credentials")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out")
    return redirect(url_for('index'))

# ------------------- Admin Routes -------------------
@app.route('/admin')
def admin_dashboard():
    if session.get('role')!='admin':
        flash("Admin only")
        return redirect(url_for('login'))
    return render_template('admin_dashboard.html')

@app.route('/admin/add_book', methods=['GET','POST'])
def add_book():
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    if request.method=='POST':
        title=request.form['title']
        author=request.form['author']
        copies=int(request.form['copies'])
        conn=get_db_connection()
        conn.execute("INSERT INTO books(title,author,total_copies,available_copies) VALUES(?,?,?,?)",(title,author,copies,copies))
        conn.commit()
        conn.close()
        flash("Book added")
        return redirect(url_for('view_books'))
    return render_template('add_book.html')

@app.route('/admin/view_books')
def view_books():
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    conn=get_db_connection()
    books=conn.execute("SELECT * FROM books").fetchall()
    conn.close()
    return render_template('view_books.html',books=books)

@app.route('/admin/add_student', methods=['GET','POST'])
def add_student():
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    if request.method=='POST':
        name=request.form['name']
        conn=get_db_connection()
        conn.execute("INSERT INTO students(name) VALUES(?)",(name,))
        conn.commit()
        conn.close()
        flash("Student added")
        return redirect(url_for('view_students'))
    return render_template('add_student.html')

@app.route('/admin/view_students')
def view_students():
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    conn=get_db_connection()
    students=conn.execute("SELECT * FROM students").fetchall()
    conn.close()
    return render_template('view_students.html',students=students)

@app.route('/admin/issue_book', methods=['GET','POST'])
def issue_book():
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    conn=get_db_connection()
    books=conn.execute("SELECT * FROM books WHERE available_copies>0").fetchall()
    students=conn.execute("SELECT * FROM students").fetchall()
    if request.method=='POST':
        student_id=int(request.form['student_id'])
        book_id=int(request.form['book_id'])
        issue_date=datetime.date.today().isoformat()
        return_date=(datetime.date.today()+datetime.timedelta(days=7)).isoformat()
        conn.execute("INSERT INTO issued(book_id,student_id,issue_date,return_date) VALUES(?,?,?,?)",(book_id,student_id,issue_date,return_date))
        conn.execute("UPDATE books SET available_copies=available_copies-1 WHERE id=?",(book_id,))
        conn.commit()
        conn.close()
        flash("Book issued")
        return redirect(url_for('view_issued'))
    conn.close()
    return render_template('issue_book.html',books=books,students=students)

@app.route('/admin/view_issued')
def view_issued():
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    conn=get_db_connection()
    issued=conn.execute('''SELECT issued.id, books.title, students.name as student_name, issued.issue_date, issued.return_date 
                           FROM issued JOIN books ON issued.book_id=books.id 
                           JOIN students ON issued.student_id=students.id''').fetchall()
    conn.close()
    return render_template('view_issued.html',issued=issued)

@app.route('/admin/return/<int:issue_id>')
def return_book(issue_id):
    if session.get('role')!='admin':
        return redirect(url_for('login'))
    conn=get_db_connection()
    row=conn.execute("SELECT * FROM issued WHERE id=?",(issue_id,)).fetchone()
    if row:
        conn.execute("UPDATE books SET available_copies=available_copies+1 WHERE id=?",(row['book_id'],))
        conn.execute("DELETE FROM issued WHERE id=?",(issue_id,))
        conn.commit()
    conn.close()
    flash("Book returned")
    return redirect(url_for('view_issued'))

# ------------------- Student Routes -------------------
@app.route('/student')
def student_dashboard():
    if session.get('role')!='student':
        return redirect(url_for('login'))
    conn=get_db_connection()
    books=conn.execute("SELECT * FROM books").fetchall()
    conn.close()
    return render_template('student_dashboard.html',books=books)

@app.route('/student/my_books')
def my_books():
    if session.get('role')!='student':
        return redirect(url_for('login'))
    conn=get_db_connection()
    user=session.get('user')
    student=conn.execute("SELECT id FROM students WHERE name=?",(user,)).fetchone()
    issued=[]
    if student:
        issued=conn.execute('''SELECT books.title, issued.issue_date, issued.return_date
                               FROM issued JOIN books ON issued.book_id=books.id
                               WHERE issued.student_id=?''',(student['id'],)).fetchall()
    conn.close()
    return render_template('my_books.html',issued=issued)

if __name__=="__main__":
    init_db()
    app.run(debug=True)
