from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, jsonify
import os
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import database as db
import stego_utils as stego
import audio_utils as audio_stego
import video_utils as video_stego
import qr_utils as qr_stego
import gps_utils as gps_stego
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'super_secret_stego_key_123'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['RESULTS_FOLDER'] = 'static/results'
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200 MB limit

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESULTS_FOLDER'], exist_ok=True)

# Helper for logging
def get_now():
    return datetime.now().strftime("%d-%m-%Y, %I:%M %p")

def log_action(user_id, action):
    now = get_now()
    conn = db.get_db_connection()
    conn.execute('INSERT INTO logs (user_id, action, timestamp) VALUES (?, ?, ?)', (user_id, action, now))
    conn.commit()
    conn.close()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = db.get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['name'] = user['name']
            
            if email == 'admin@example.com':
                session['is_admin'] = True
                return redirect(url_for('admin'))
            
            log_action(user['id'], 'Login successful')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'error')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('register.html')
            
        hashed_password = generate_password_hash(password)
        
        conn = db.get_db_connection()
        user_exists = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if user_exists:
            flash('Email already registered', 'error')
        else:
            conn.execute('INSERT INTO users (name, email, phone, password) VALUES (?, ?, ?, ?)',
                         (name, email, phone, hashed_password))
            conn.commit()
            flash('Registration successful, please login.', 'success')
            conn.close()
            return redirect(url_for('login'))
        conn.close()
        
    return render_template('register.html')

@app.route('/logout')
def logout():
    if 'user_id' in session:
        log_action(session['user_id'], 'Logout')
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', name=session['name'], is_admin=session.get('is_admin', False))

@app.route('/admin')
def admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = db.get_db_connection()
    users_count = conn.execute('SELECT COUNT(*) as count FROM users WHERE email != "admin@example.com"').fetchone()['count']
    stego_count = conn.execute('SELECT COUNT(*) as count FROM logs WHERE action LIKE "Encoded%"').fetchone()['count']
    logs = conn.execute('''
        SELECT logs.action, logs.timestamp, users.name, users.email 
        FROM logs JOIN users ON logs.user_id = users.id 
        ORDER BY logs.id DESC LIMIT 50
    ''').fetchall()

    users = conn.execute('SELECT id, name, email, phone FROM users WHERE email != "admin@example.com"').fetchall()
    conn.close()

    return render_template('admin.html', name=session['name'], total_users=users_count, total_stego=stego_count, logs=logs, users=users)

# ----- Separate Admin Login / Dashboard System -----

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))

    error = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if email == 'admin@gmail.com' and password == 'admin123':
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            error = 'Invalid email or password. Please try again.'

    return render_template('admin_login.html', error=error)

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    email_search = request.args.get('email', '').strip()
    message_search = request.args.get('message', '').strip()

    conn = db.get_db_connection()
    
    # Dashboard Counts
    total_users = conn.execute('SELECT COUNT(*) as count FROM users WHERE email != "admin@example.com"').fetchone()['count']
    total_messages = conn.execute('SELECT COUNT(*) as count FROM messages').fetchone()['count']
    text_count  = conn.execute('SELECT COUNT(*) as count FROM messages WHERE mode = "TEXT"').fetchone()['count']
    image_count = conn.execute('SELECT COUNT(*) as count FROM messages WHERE mode = "IMAGE"').fetchone()['count']
    audio_count = conn.execute('SELECT COUNT(*) as count FROM messages WHERE mode = "AUDIO"').fetchone()['count']
    video_count = conn.execute('SELECT COUNT(*) as count FROM messages WHERE mode = "VIDEO"').fetchone()['count']
    qr_count    = conn.execute('SELECT COUNT(*) as count FROM messages WHERE mode = "QR"').fetchone()['count']
    gps_count   = conn.execute('SELECT COUNT(*) as count FROM messages WHERE mode = "GPS"').fetchone()['count']

    # Filtered Messages Query
    query = 'SELECT *, timestamp as date FROM messages WHERE 1=1'
    params = []
    if email_search:
        query += ' AND user_email LIKE ?'
        params.append(f'%{email_search}%')
    if message_search:
        query += ' AND original_message LIKE ?'
        params.append(f'%{message_search}%')
    
    query += ' ORDER BY id DESC' # Newest first
    messages = conn.execute(query, params).fetchall()
    
    users = conn.execute('SELECT id, name, email, phone FROM users WHERE email != "admin@example.com"').fetchall()
    conn.close()

    return render_template(
        'admin_dashboard.html',
        total_users=total_users,
        total_messages=total_messages,
        text_count=text_count,
        image_count=image_count,
        audio_count=audio_count,
        video_count=video_count,
        qr_count=qr_count,
        gps_count=gps_count,
        messages=messages,
        users=users,
        email_search=email_search,
        message_search=message_search
    )

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin/delete/<int:id>', methods=['POST'])
def delete_message(id):
    try:
        conn = db.get_db_connection()
        conn.execute("DELETE FROM messages WHERE id=?", (id,))
        conn.commit()
        conn.close()
    except:
        pass
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_user/<int:id>', methods=['POST'])
def delete_user(id):
    try:
        conn = db.get_db_connection()
        # Cascade delete requirements
        conn.execute("DELETE FROM users WHERE id=?", (id,))
        conn.execute("DELETE FROM messages WHERE user_id=?", (id,))
        conn.execute("DELETE FROM logs WHERE user_id=?", (id,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Delete Error: {e}")
    return redirect(url_for('admin_dashboard'))

# ----- Admin Stats API -----
@app.route('/api/admin/stats')
def api_admin_stats():
    """JSON API endpoint to fetch admin statistics."""
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'error': 'Unauthorized'}), 401

    conn = db.get_db_connection()
    users_count = conn.execute(
        'SELECT COUNT(*) as count FROM users WHERE email != "admin@example.com"'
    ).fetchone()['count']

    total_encoded = conn.execute(
        'SELECT COUNT(*) as count FROM logs WHERE action LIKE "Encoded%"'
    ).fetchone()['count']

    total_decoded = conn.execute(
        'SELECT COUNT(*) as count FROM logs WHERE action LIKE "Decoded%"'
    ).fetchone()['count']

    total_operations = total_encoded + total_decoded

    recent_logs = conn.execute('''
        SELECT logs.id, logs.action, logs.timestamp, users.name, users.email 
        FROM logs JOIN users ON logs.user_id = users.id 
        ORDER BY logs.id DESC LIMIT 20
    ''').fetchall()

    logs_list = []
    for log in recent_logs:
        logs_list.append({
            'id': log['id'],
            'action': log['action'],
            'timestamp': log['timestamp'],
            'user_name': log['name'],
            'user_email': log['email']
        })

    conn.close()

    return jsonify({
        'total_users': users_count,
        'total_encoded': total_encoded,
        'total_decoded': total_decoded,
        'total_operations': total_operations,
        'recent_logs': logs_list
    })

# ----- Text Steganography Routes -----
@app.route('/api/encode_text', methods=['POST'])
def api_encode_text():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    secret_text = request.form.get('secret_text', '').strip()
    password = request.form.get('password', '').strip()

    # Validation
    if not secret_text:
        flash('Secret text cannot be empty.', 'error')
        return redirect(url_for('dashboard', tab='text_encode'))

    if not password:
        flash('Password is required for encryption.', 'error')
        return redirect(url_for('dashboard', tab='text_encode'))

    try:
        encoded_text = stego.encode_text(secret_text, password)
        now = get_now()
        log_action(session['user_id'], 'Encoded Text')
        
        # Save to messages table for admin history
        user_email = session.get('name', '') # Using name as identifier if email not in session
        conn = db.get_db_connection()
        # Find email from DB for accuracy
        user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        email = user['email'] if user else user_email
        
        conn.execute(
            'INSERT INTO messages (user_id, user_email, original_message, stego_output, mode, timestamp) VALUES (?, ?, ?, ?, ?, ?)',
            (session['user_id'], email, secret_text, encoded_text, 'TEXT', now)
        )
        conn.commit()
        conn.close()
        return render_template('dashboard.html', name=session['name'], text_result=encoded_text, tab='text_encode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('dashboard', tab='text_encode'))

@app.route('/api/decode_text', methods=['POST'])
def api_decode_text():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    encoded_text = request.form.get('encoded_text', '')
    password = request.form.get('password', '').strip()

    # Validation
    if not encoded_text:
        flash('Stego text cannot be empty.', 'error')
        return redirect(url_for('dashboard', tab='text_decode'))

    if not password:
        flash('Password is required for decryption.', 'error')
        return redirect(url_for('dashboard', tab='text_decode'))

    try:
        decoded_text = stego.decode_text(encoded_text, password)
        log_action(session['user_id'], 'Decoded Text')
        return render_template('dashboard.html', name=session['name'], text_decode_result=decoded_text, tab='text_decode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('dashboard', tab='text_decode'))

# ----- Image Steganography Routes -----
@app.route('/api/encode_image', methods=['POST'])
def api_encode_image():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'image' not in request.files:
        flash('No image file uploaded.', 'error')
        return redirect(url_for('dashboard', tab='img_encode'))
        
    file = request.files['image']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('dashboard', tab='img_encode'))
        
    secret_text = request.form.get('secret_text', '').strip()
    password = request.form.get('password', '').strip()

    # Validation
    if not secret_text:
        flash('Secret text cannot be empty.', 'error')
        return redirect(url_for('dashboard', tab='img_encode'))

    if not password:
        flash('Password is required for encryption.', 'error')
        return redirect(url_for('dashboard', tab='img_encode'))

    if file:
        filename = secure_filename(file.filename)
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(input_path)
        
        output_filename = f"encoded_{filename.rsplit('.', 1)[0]}.png"
        output_path = os.path.join(app.config['RESULTS_FOLDER'], output_filename)
        
        try:
            stego.encode_image(input_path, secret_text, password, output_path)
            now = get_now()
            log_action(session['user_id'], 'Encoded Image')
            download_url = url_for('download_file', filename=output_filename)
            
            # Save to messages table for admin history
            conn = db.get_db_connection()
            user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
            email = user['email'] if user else session.get('name', '')
            
            conn.execute(
                'INSERT INTO messages (user_id, user_email, original_message, stego_output, mode, timestamp) VALUES (?, ?, ?, ?, ?, ?)',
                (session['user_id'], email, secret_text, output_filename, 'IMAGE', now)
            )
            conn.commit()
            conn.close()
            return render_template('dashboard.html', name=session['name'], image_result=download_url, tab='img_encode', is_admin=session.get('is_admin', False))
        except Exception as e:
            flash(f'An error occurred: {str(e)}', 'error')
            return redirect(url_for('dashboard', tab='img_encode'))

@app.route('/api/decode_image', methods=['POST'])
def api_decode_image():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'image' not in request.files:
        flash('No image file uploaded.', 'error')
        return redirect(url_for('dashboard', tab='img_decode'))
        
    file = request.files['image']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('dashboard', tab='img_decode'))
        
    password = request.form.get('password', '').strip()

    # Validation
    if not password:
        flash('Password is required for decryption.', 'error')
        return redirect(url_for('dashboard', tab='img_decode'))

    if file:
        filename = secure_filename(file.filename)
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], f"decode_{filename}")
        file.save(input_path)
        
        try:
            decoded_text = stego.decode_image(input_path, password)
            log_action(session['user_id'], 'Decoded Image')
            return render_template('dashboard.html', name=session['name'], image_decode_result=decoded_text, tab='img_decode', is_admin=session.get('is_admin', False))
        except Exception as e:
            flash(f'An error occurred: {str(e)}', 'error')
            return redirect(url_for('dashboard', tab='img_decode'))

@app.route('/download/<filename>')
def download_file(filename):
    return send_file(os.path.join(app.config['RESULTS_FOLDER'], filename), as_attachment=True)

# ----- Audio Steganography Routes -----
@app.route('/audio')
def audio_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', name=session['name'], tab='audio_encode', is_admin=session.get('is_admin', False))

@app.route('/api/audio_encode', methods=['POST'])
def api_audio_encode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'audio' not in request.files:
        flash('No audio file uploaded.', 'error')
        return redirect(url_for('audio_page'))
        
    file = request.files['audio']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('audio_page'))
        
    secret_text = request.form.get('secret_text', '').strip()
    password = request.form.get('password', '').strip()

    if not secret_text or not password:
        flash('Secret text and password are required.', 'error')
        return redirect(url_for('audio_page'))

    filename = secure_filename(file.filename)
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(input_path)
    
    output_filename = f"encoded_{filename.rsplit('.', 1)[0]}.wav"
    output_path = os.path.join(app.config['RESULTS_FOLDER'], output_filename)
    
    try:
        audio_stego.encode_audio(input_path, secret_text, password, output_path)
        now = get_now()
        log_action(session['user_id'], 'Encoded Audio')
        
        # Save to messages table for admin history
        conn = db.get_db_connection()
        user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        email = user['email'] if user else session.get('name', '')
        
        conn.execute(
            'INSERT INTO messages (user_id, user_email, original_message, stego_output, mode, timestamp) VALUES (?, ?, ?, ?, ?, ?)',
            (session['user_id'], email, secret_text, output_filename, 'AUDIO', now)
        )
        conn.commit()
        conn.close()
        
        download_url = url_for('download_file', filename=output_filename)
        return render_template('dashboard.html', name=session['name'], audio_result=download_url, tab='audio_encode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('audio_page'))

@app.route('/api/audio_decode', methods=['POST'])
def api_audio_decode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'audio' not in request.files:
        flash('No audio file uploaded.', 'error')
        return redirect(url_for('audio_page', tab='audio_decode'))
        
    file = request.files['audio']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('audio_page', tab='audio_decode'))
        
    password = request.form.get('password', '').strip()
    if not password:
        flash('Password is required.', 'error')
        return redirect(url_for('audio_page', tab='audio_decode'))

    filename = secure_filename(file.filename)
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], f"decode_{filename}")
    file.save(input_path)
    
    try:
        decoded_text = audio_stego.decode_audio(input_path, password)
        log_action(session['user_id'], 'Decoded Audio')
        return render_template('dashboard.html', name=session['name'], audio_decode_result=decoded_text, tab='audio_decode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('audio_page', tab='audio_decode'))

# ----- Video Steganography Routes -----
@app.route('/video')
def video_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', name=session['name'], tab='video_encode', is_admin=session.get('is_admin', False))

@app.route('/api/video_encode', methods=['POST'])
def api_video_encode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'video' not in request.files:
        flash('No video file uploaded.', 'error')
        return redirect(url_for('video_page'))
        
    file = request.files['video']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('video_page'))
        
    secret_text = request.form.get('secret_text', '').strip()
    password = request.form.get('password', '').strip()

    if not secret_text or not password:
        flash('Secret text and password are required.', 'error')
        return redirect(url_for('video_page'))

    filename = secure_filename(file.filename)
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(input_path)
    
    output_filename = f"encoded_{filename.rsplit('.', 1)[0]}.avi"
    output_path = os.path.join(app.config['RESULTS_FOLDER'], output_filename)
    
    try:
        video_stego.encode_video(input_path, secret_text, password, output_path)
        now = get_now()
        log_action(session['user_id'], 'Encoded Video')
        
        # Save to messages table for admin history
        conn = db.get_db_connection()
        user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        email = user['email'] if user else session.get('name', '')
        
        conn.execute(
            'INSERT INTO messages (user_id, user_email, original_message, stego_output, mode, timestamp) VALUES (?, ?, ?, ?, ?, ?)',
            (session['user_id'], email, secret_text, output_filename, 'VIDEO', now)
        )
        conn.commit()
        conn.close()
        
        download_url = url_for('download_file', filename=output_filename)
        return render_template('dashboard.html', name=session['name'], video_result=download_url, tab='video_encode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('video_page'))

@app.route('/api/video_decode', methods=['POST'])
def api_video_decode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'video' not in request.files:
        flash('No video file uploaded.', 'error')
        return redirect(url_for('video_page', tab='video_decode'))
        
    file = request.files['video']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('video_page', tab='video_decode'))
        
    password = request.form.get('password', '').strip()
    if not password:
        flash('Password is required.', 'error')
        return redirect(url_for('video_page', tab='video_decode'))

    filename = secure_filename(file.filename)
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], f"decode_{filename}")
    file.save(input_path)
    
    try:
        decoded_text = video_stego.decode_video(input_path, password)
        log_action(session['user_id'], 'Decoded Video')
        return render_template('dashboard.html', name=session['name'], video_decode_result=decoded_text, tab='video_decode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('video_page', tab='video_decode'))

# ----- QR Code Steganography Routes -----
@app.route('/api/qr_encode', methods=['POST'])
def api_qr_encode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'cover_qr' not in request.files:
        flash('No cover QR image uploaded.', 'error')
        return redirect(url_for('dashboard', tab='qr_encode'))
        
    file = request.files['cover_qr']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('dashboard', tab='qr_encode'))

    secret_text = request.form.get('secret_text', '').strip()
    password = request.form.get('password', '').strip()

    if not secret_text or not password:
        flash('Secret text and password are required.', 'error')
        return redirect(url_for('dashboard', tab='qr_encode'))

    try:
        filename = secure_filename(file.filename)
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], f"cover_{filename}")
        file.save(input_path)

        output_filename = f"qr_stego_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        output_path = os.path.join(app.config['RESULTS_FOLDER'], output_filename)
        
        qr_stego.encode_qr(input_path, secret_text, password, output_path)
        
        now = get_now()
        log_action(session['user_id'], 'Encoded QR Code')
        
        # Save to messages table
        conn = db.get_db_connection()
        user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        email = user['email'] if user else session.get('name', '')
        
        conn.execute(
            'INSERT INTO messages (user_id, user_email, original_message, stego_output, mode, timestamp) VALUES (?, ?, ?, ?, ?, ?)',
            (session['user_id'], email, secret_text, output_filename, 'QR', now)
        )
        conn.commit()
        conn.close()
        
        download_url = url_for('download_file', filename=output_filename)
        return render_template('dashboard.html', name=session['name'], qr_result=download_url, tab='qr_encode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('dashboard', tab='qr_encode'))

@app.route('/api/qr_decode', methods=['POST'])
def api_qr_decode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'qr_image' not in request.files:
        flash('No QR image uploaded.', 'error')
        return redirect(url_for('dashboard', tab='qr_decode'))
        
    file = request.files['qr_image']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('dashboard', tab='qr_decode'))
        
    password = request.form.get('password', '').strip()
    if not password:
        flash('Password is required.', 'error')
        return redirect(url_for('dashboard', tab='qr_decode'))

    filename = secure_filename(file.filename)
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], f"qr_decode_{filename}")
    file.save(input_path)
    
    try:
        decoded_text = qr_stego.decode_qr(input_path, password)
        log_action(session['user_id'], 'Decoded QR Code')
        return render_template('dashboard.html', name=session['name'], qr_decode_result=decoded_text, tab='qr_decode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('dashboard', tab='qr_decode'))

# ----- GPS Location Steganography Routes -----
@app.route('/api/gps_encode', methods=['POST'])
def api_gps_encode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    lat = request.form.get('lat', '').strip()
    lng = request.form.get('lng', '').strip()
    secret_text = request.form.get('secret_text', '').strip()
    password = request.form.get('password', '').strip()

    if not lat or not lng or not secret_text or not password:
        flash('Location, secret text, and password are required.', 'error')
        return redirect(url_for('dashboard', tab='gps_encode'))

    try:
        stego_result = gps_stego.encode_gps(lat, lng, secret_text, password)
        
        now = get_now()
        log_action(session['user_id'], 'Encoded GPS Location')
        
        # Save to messages table
        conn = db.get_db_connection()
        user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        email = user['email'] if user else session.get('name', '')
        
        conn.execute(
            'INSERT INTO messages (user_id, user_email, original_message, stego_output, mode, timestamp) VALUES (?, ?, ?, ?, ?, ?)',
            (session['user_id'], email, secret_text, stego_result, 'GPS', now)
        )
        conn.commit()
        conn.close()
        
        return render_template('dashboard.html', name=session['name'], gps_result=stego_result, tab='gps_encode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('dashboard', tab='gps_encode'))

@app.route('/api/gps_decode', methods=['POST'])
def api_gps_decode():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    stego_data = request.form.get('stego_data', '').strip()
    password = request.form.get('password', '').strip()

    if not stego_data or not password:
        flash('Stego data and password are required.', 'error')
        return redirect(url_for('dashboard', tab='gps_decode'))

    try:
        result = gps_stego.decode_gps(stego_data, password)
        
        if result is None:
            flash('Invalid password or corrupted GPS stego data.', 'error')
            return redirect(url_for('dashboard', tab='gps_decode'))
            
        log_action(session['user_id'], 'Decoded GPS Location')
        return render_template('dashboard.html', name=session['name'], gps_decode_result=result, tab='gps_decode', is_admin=session.get('is_admin', False))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('dashboard', tab='gps_decode'))

if __name__ == '__main__':
    db.init_db()
    app.run(debug=True)
