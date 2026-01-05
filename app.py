from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import sqlite3
from datetime import datetime
import hashlib
import uuid

app = Flask(__name__)
CORS(app)

# Database setup
DATABASE = 'event_management.db'

def get_db():
    """Create a database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the database with required tables"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            role TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Events table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY,
            event_name TEXT NOT NULL,
            description TEXT,
            venue TEXT NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            created_by TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(user_id)
        )
    ''')
    
    # Event registrations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS event_registrations (
            registration_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            event_id TEXT NOT NULL,
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (event_id) REFERENCES events(event_id),
            UNIQUE(user_id, event_id)
        )
    ''')
    
    conn.commit()
    conn.close()

def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

# Routes

@app.route('/')
def index():
    """Serve the main HTML page"""
    return render_template('index.html')

@app.route('/register_user', methods=['POST'])
def register_user():
    """Register or login a user"""
    try:
        data = request.json
        name = data.get('name')
        email = data.get('email')
        phone = data.get('phone')
        role = data.get('role')
        password = data.get('password')
        
        if not all([name, email, phone, role, password]):
            return jsonify({
                'status': 'error',
                'message': 'All fields are required'
            }), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Check if user exists
        cursor.execute('SELECT user_id, password_hash FROM users WHERE email = ?', (email,))
        existing_user = cursor.fetchone()
        
        password_hash = hash_password(password)
        
        if existing_user:
            # Login - verify password
            if existing_user['password_hash'] == password_hash:
                return jsonify({
                    'status': 'success',
                    'message': f'Welcome back, {name}!',
                    'user_id': existing_user['user_id']
                })
            else:
                return jsonify({
                    'status': 'error',
                    'message': 'Invalid password'
                }), 401
        else:
            # Register new user
            user_id = str(uuid.uuid4())[:8]
            
            cursor.execute('''
                INSERT INTO users (user_id, name, email, phone, role, password_hash)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, name, email, phone, role, password_hash))
            
            conn.commit()
            conn.close()
            
            return jsonify({
                'status': 'success',
                'message': f'Registration successful! Your User ID is: {user_id}',
                'user_id': user_id
            })
    
    except sqlite3.IntegrityError:
        return jsonify({
            'status': 'error',
            'message': 'Email already registered'
        }), 409
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/create_event', methods=['POST'])
def create_event():
    """Create a new event"""
    try:
        data = request.json
        event_name = data.get('event_name')
        description = data.get('description', '')
        venue = data.get('venue')
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        created_by = data.get('created_by')
        
        if not all([event_name, venue, start_date, end_date, created_by]):
            return jsonify({
                'status': 'error',
                'message': 'All required fields must be filled'
            }), 400
        
        # Validate dates
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        
        if end < start:
            return jsonify({
                'status': 'error',
                'message': 'End date must be after start date'
            }), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Verify user exists
        cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (created_by,))
        if not cursor.fetchone():
            return jsonify({
                'status': 'error',
                'message': 'Invalid user ID'
            }), 404
        
        event_id = str(uuid.uuid4())[:8]
        
        cursor.execute('''
            INSERT INTO events (event_id, event_name, description, venue, start_date, end_date, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (event_id, event_name, description, venue, start_date, end_date, created_by))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'status': 'success',
            'message': f'Event created successfully! Event ID: {event_id}',
            'event_id': event_id
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/get_events', methods=['GET'])
def get_events():
    """Get all events"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT e.*, u.name as organizer_name
            FROM events e
            JOIN users u ON e.created_by = u.user_id
            ORDER BY e.start_date DESC
        ''')
        
        events = []
        for row in cursor.fetchall():
            events.append({
                'event_id': row['event_id'],
                'event_name': row['event_name'],
                'description': row['description'],
                'venue': row['venue'],
                'start_date': row['start_date'],
                'end_date': row['end_date'],
                'created_by': row['created_by'],
                'organizer_name': row['organizer_name'],
                'created_at': row['created_at']
            })
        
        conn.close()
        return jsonify(events)
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/register_event', methods=['POST'])
def register_event():
    """Register a user for an event"""
    try:
        data = request.json
        user_id = data.get('user_id')
        event_id = data.get('event_id')
        
        if not all([user_id, event_id]):
            return jsonify({
                'status': 'error',
                'message': 'User ID and Event ID are required'
            }), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Verify user exists
        cursor.execute('SELECT name FROM users WHERE user_id = ?', (user_id,))
        user = cursor.fetchone()
        if not user:
            return jsonify({
                'status': 'error',
                'message': 'User not found'
            }), 404
        
        # Verify event exists
        cursor.execute('SELECT event_name FROM events WHERE event_id = ?', (event_id,))
        event = cursor.fetchone()
        if not event:
            return jsonify({
                'status': 'error',
                'message': 'Event not found'
            }), 404
        
        # Check if already registered
        cursor.execute('''
            SELECT registration_id FROM event_registrations 
            WHERE user_id = ? AND event_id = ?
        ''', (user_id, event_id))
        
        if cursor.fetchone():
            return jsonify({
                'status': 'error',
                'message': 'You are already registered for this event'
            }), 409
        
        registration_id = str(uuid.uuid4())[:8]
        
        cursor.execute('''
            INSERT INTO event_registrations (registration_id, user_id, event_id)
            VALUES (?, ?, ?)
        ''', (registration_id, user_id, event_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'status': 'success',
            'message': f'Successfully registered for {event["event_name"]}!',
            'registration_id': registration_id
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/get_user_registrations/<user_id>', methods=['GET'])
def get_user_registrations(user_id):
    """Get all events a user is registered for"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT e.*, er.registered_at
            FROM event_registrations er
            JOIN events e ON er.event_id = e.event_id
            WHERE er.user_id = ?
            ORDER BY e.start_date
        ''', (user_id,))
        
        registrations = []
        for row in cursor.fetchall():
            registrations.append({
                'event_id': row['event_id'],
                'event_name': row['event_name'],
                'description': row['description'],
                'venue': row['venue'],
                'start_date': row['start_date'],
                'end_date': row['end_date'],
                'registered_at': row['registered_at']
            })
        
        conn.close()
        return jsonify(registrations)
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

if __name__ == '__main__':
    # Initialize database
    init_db()
    
    # Run the app
    app.run(debug=True, host='0.0.0.0', port=5000)