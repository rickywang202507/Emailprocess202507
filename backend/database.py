import sqlite3
import json
from datetime import datetime
from contextlib import contextmanager

DB_NAME = "mailguard.db"

@contextmanager
def get_db_connection():
    """
    Context manager for safe database connections.
    Automatically handles connection opening, committing, and closing.
    """
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        yield conn
        conn.commit()
    except sqlite3.Error as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def safe_db_operation(func):
    """
    Decorator for database operations that ensures proper connection handling.
    """
    def wrapper(*args, **kwargs):
        max_retries = 3
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    import time
                    time.sleep(0.1 * (attempt + 1))  # Exponential backoff
                    continue
                raise e
            except Exception as e:
                raise e
        return None
    return wrapper

def init_db():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    
    # Check if we need to migrate the emails table to composite primary key
    c.execute("PRAGMA table_info(emails)")
    e_cols = {col[1]: col for col in c.fetchall()}
    
    needs_recreate = False
    if "emails" in [t[0] for t in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]:
        # If ID is primary key but not account_owner, we need to recreate
        id_col = e_cols.get("id")
        if id_col and id_col[5] == 1: # pk flag is 1
            # Check if it's a composite PK with account_owner
            # In SQLite PRAGMA table_info, pk > 0 indicates part of PK. 
            # If multiple columns have pk > 0, it's composite.
            pk_cols = [name for name, info in e_cols.items() if info[5] > 0]
            if len(pk_cols) < 2:
                needs_recreate = True

    if needs_recreate:
        print("Migrating emails table to composite primary key...")
        c.execute("ALTER TABLE emails RENAME TO emails_old")
        c.execute('''
            CREATE TABLE emails (
                id TEXT,
                from_addr TEXT,
                subject TEXT,
                body TEXT,
                received_at TEXT,
                status TEXT,
                ai_analysis TEXT,
                message_id TEXT,
                thread_id TEXT,
                sent_reply TEXT,
                sent_at TEXT,
                is_read INTEGER DEFAULT 0,
                account_owner TEXT,
                attachments_json TEXT, -- Metadata for attachments
                PRIMARY KEY (id, account_owner)
            )
        ''')
        # Copy old data - note that some older records might have NULL account_owner
        # We'll fill them with 'unknown' or the primary account if we could, 
        # but for now let's just use what's there.
        c.execute('''
            INSERT OR IGNORE INTO emails (id, from_addr, subject, body, received_at, status, ai_analysis, message_id, thread_id, sent_reply, sent_at, is_read, account_owner)
            SELECT id, from_addr, subject, body, received_at, status, ai_analysis, message_id, thread_id, sent_reply, sent_at, is_read, account_owner FROM emails_old
        ''')
        c.execute("DROP TABLE emails_old")
        print("Migration complete.")
    else:
        # Create Emails Table if not exists
        c.execute('''
            CREATE TABLE IF NOT EXISTS emails (
                id TEXT,
                from_addr TEXT,
                subject TEXT,
                body TEXT,
                received_at TEXT,
                status TEXT,
                ai_analysis TEXT,
                message_id TEXT,
                thread_id TEXT,
                sent_reply TEXT,
                sent_at TEXT,
                is_read INTEGER DEFAULT 0,
                account_owner TEXT,
                PRIMARY KEY (id, account_owner)
            )
        ''')
    
    # Re-check columns for other tables
    c.execute("PRAGMA table_info(emails)")
    e_cols_list = [col[1] for col in c.fetchall()]
    if "is_read" not in e_cols_list:
        c.execute("ALTER TABLE emails ADD COLUMN is_read INTEGER DEFAULT 0")
    if "account_owner" not in e_cols_list:
        c.execute("ALTER TABLE emails ADD COLUMN account_owner TEXT")
    if "attachments_json" not in e_cols_list:
        c.execute("ALTER TABLE emails ADD COLUMN attachments_json TEXT")
    if "dry_run_mode" not in e_cols_list:
        c.execute("ALTER TABLE emails ADD COLUMN dry_run_mode INTEGER DEFAULT 0")
    if "approval_status" not in e_cols_list:
        c.execute("ALTER TABLE emails ADD COLUMN approval_status TEXT DEFAULT 'pending'")  # pending/approved/rejected
    
    # Create Templates Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS templates (
            id TEXT PRIMARY KEY,
            name TEXT,
            content TEXT,
            keywords TEXT,
            attachments_json TEXT
        )
    ''')
    
    # Create Settings Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    
    # Create Logs Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            action TEXT,
            email_id TEXT,
            detail TEXT
        )
    ''')

    # Create Tasks Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            description TEXT,
            priority TEXT,
            status TEXT,
            due_date TEXT,
            email_id TEXT,
            created_at TEXT,
            task_type TEXT,
            flight_date TEXT
        )
    ''')

    # Create KB Files Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS kb_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_path TEXT NOT NULL,
            file_size INTEGER,
            file_hash TEXT NOT NULL,
            version INTEGER DEFAULT 1,
            upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_modified TIMESTAMP,
            is_active INTEGER DEFAULT 1,
            sync_status TEXT DEFAULT 'pending',
            sync_time TIMESTAMP,
            metadata TEXT
        )
    ''')

    # Create KB File Versions Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS kb_file_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            version INTEGER,
            file_hash TEXT,
            file_size INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            backup_path TEXT,
            FOREIGN KEY (file_id) REFERENCES kb_files(id)
        )
    ''')

    # Create indexes for KB files
    c.execute("CREATE INDEX IF NOT EXISTS idx_kb_filename ON kb_files(filename)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_kb_file_hash ON kb_files(file_hash)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_kb_sync_status ON kb_files(sync_status)")

    # Migration: Update emails table
    c.execute("PRAGMA table_info(emails)")
    e_cols = [col[1] for col in c.fetchall()]
    new_e_cols = {
        "message_id": "TEXT",
        "thread_id": "TEXT",
        "sent_reply": "TEXT",
        "sent_at": "TEXT"
    }
    for col, dtype in new_e_cols.items():
        if col not in e_cols:
            c.execute(f"ALTER TABLE emails ADD COLUMN {col} {dtype}")
            print(f"Migration: Added {col} column to emails table.")

    # Index for stable deduplication
    c.execute("CREATE INDEX IF NOT EXISTS idx_email_msgid ON emails(message_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_email_uid ON emails(id)")

    # Migration: Update templates table
    c.execute("PRAGMA table_info(templates)")
    t_cols = [col[1] for col in c.fetchall()]
    if "keywords" not in t_cols:
        c.execute("ALTER TABLE templates ADD COLUMN keywords TEXT")
    if "attachments_json" not in t_cols:
        c.execute("ALTER TABLE templates ADD COLUMN attachments_json TEXT")
        print("Migration: Added attachments_json column to templates table.")

    # Migration: Update kb_files table
    c.execute("PRAGMA table_info(kb_files)")
    kb_cols = [col[1] for col in c.fetchall()]
    if "category" not in kb_cols:
        c.execute("ALTER TABLE kb_files ADD COLUMN category TEXT")
        print("Migration: Added category column to kb_files table.")
    if "expiry_date" not in kb_cols:
        c.execute("ALTER TABLE kb_files ADD COLUMN expiry_date TEXT")
        print("Migration: Added expiry_date column to kb_files table.")

    # Migration: Update tasks table
    c.execute("PRAGMA table_info(tasks)")
    task_cols = [col[1] for col in c.fetchall()]
    if "task_type" not in task_cols:
        c.execute("ALTER TABLE tasks ADD COLUMN task_type TEXT")
    if "flight_date" not in task_cols:
        c.execute("ALTER TABLE tasks ADD COLUMN flight_date TEXT")

    conn.commit()
    conn.close()

def update_kb_file_metadata(file_id, category=None, expiry_date=None):
    """Update user-defined metadata for a KB file."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    
    updates = []
    params = []
    
    if category is not None:
        updates.append("category = ?")
        params.append(category)
        
    if expiry_date is not None:
        updates.append("expiry_date = ?")
        params.append(expiry_date)
        
    if not updates:
        conn.close()
        return False
        
    params.append(file_id)
    query = f"UPDATE kb_files SET {', '.join(updates)} WHERE id = ?"
    
    try:
        c.execute(query, params)
        conn.commit()
        return True
    except Exception as e:
        print(f"Error updating KB file metadata: {e}")
        return False
    finally:
        conn.close()


def save_email(email_dict):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    
    msg_id = email_dict.get('message_id')
    uid = email_dict['id']
    owner = email_dict.get('account_owner') # New field
    
    # STABLE DEDUPLICATION: Check by Message-ID and Account-Owner first
    existing = None
    if msg_id and owner:
        c.execute("SELECT id, ai_analysis FROM emails WHERE message_id = ? AND account_owner = ?", (msg_id, owner))
        existing = c.fetchone()
    
    # If not found by Message-ID, try UID and Owner
    if not existing and owner:
        c.execute("SELECT id, ai_analysis FROM emails WHERE id = ? AND account_owner = ?", (uid, owner))
        existing = c.fetchone()
    
    analysis_json = json.dumps(email_dict.get('aiAnalysis')) if email_dict.get('aiAnalysis') else None

    if existing is None:
        c.execute('''
            INSERT INTO emails (id, from_addr, subject, body, received_at, status, ai_analysis, message_id, thread_id, sent_reply, sent_at, is_read, account_owner, attachments_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            uid,
            email_dict['from'],
            email_dict['subject'],
            email_dict['body'],
            email_dict['receivedAt'],
            email_dict['status'],
            analysis_json,
            msg_id,
            email_dict.get('thread_id'),
            email_dict.get('sent_reply'),
            email_dict.get('sent_at'),
            email_dict.get('is_read', 0),
            owner,
            json.dumps(email_dict.get('attachments', []))
        ))
        conn.commit()
        conn.close()
        return True # Added new
    else:
        # SYNC: If the UID changed but it's the same email (Message-ID matched)
        existing_uid = existing[0]
        if existing_uid != uid:
            c.execute("UPDATE emails SET id = ? WHERE message_id = ? AND account_owner = ?", (uid, msg_id, owner))
            print(f"Deduplication: Updated UID from {existing_uid} to {uid} for {msg_id}")
        
        # If we have a sent_reply/at now but didn't before, update it
        if email_dict.get('sent_reply') and not existing[1]:
             c.execute("UPDATE emails SET sent_reply = ?, sent_at = ?, status = ? WHERE id = ? AND account_owner = ?", 
                       (email_dict['sent_reply'], email_dict['sent_at'], 'processed', uid, owner))
        
        conn.commit()
        conn.close()
        return False # Existing

def get_all_emails():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row # Allow access by column name
    c = conn.cursor()
    c.execute("SELECT * FROM emails ORDER BY received_at DESC")
    rows = c.fetchall()
    
    results = []
    for row in rows:
        results.append({
            "id": row['id'],
            "from": row['from_addr'],
            "subject": row['subject'],
            "body": row['body'],
            "receivedAt": row['received_at'],
            "status": row['status'],
            "aiAnalysis": json.loads(row['ai_analysis']) if row['ai_analysis'] else None,
            "message_id": row['message_id'],
            "thread_id": row['thread_id'],
            "sentReply": row['sent_reply'],
            "sentAt": row['sent_at'],
            "isRead": bool(row['is_read']) if 'is_read' in row.keys() else False,
            "accountOwner": row['account_owner'],
            "attachments": json.loads(row['attachments_json']) if row['attachments_json'] else [],
            "dryRunMode": bool(row['dry_run_mode']) if 'dry_run_mode' in row.keys() else False,
            "approvalStatus": row['approval_status'] if 'approval_status' in row.keys() else 'pending'
        })
    conn.close()
    return results

def mark_as_read(email_id):
    """Mark an email as read."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("UPDATE emails SET is_read = 1 WHERE id = ?", (email_id,))
    conn.commit()
    conn.close()

# --- Templates ---
def get_templates():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM templates")
    rows = c.fetchall()
    conn.close()
    return [{
        "id": r["id"], 
        "name": r["name"], 
        "content": r["content"], 
        "keywords": r["keywords"] if r["keywords"] else "",
        "attachments": json.loads(r["attachments_json"]) if r["attachments_json"] else []
    } for r in rows]

def save_template(id, name, content, keywords="", attachments=[]):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO templates (id, name, content, keywords, attachments_json) VALUES (?, ?, ?, ?, ?)", 
              (id, name, content, keywords, json.dumps(attachments)))
    conn.commit()
    conn.close()

def delete_template(id):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("DELETE FROM templates WHERE id = ?", (id,))
    conn.commit()
    conn.close()

# --- Settings ---
def get_settings():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("SELECT * FROM settings")
    rows = c.fetchall()
    conn.close()
    return {r[0]: r[1] for r in rows}

def save_setting(key, value):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()
    conn.close()

def get_bool_setting(key, default=False):
    settings = get_settings()
    val = settings.get(key)
    if val is None: return default
    return str(val).lower() in ('true', '1', 'yes', 'on')

def get_ai_settings():
    """Get AI persona settings with defaults for China Eastern Airlines context."""
    settings = get_settings()
    
    defaults = {
        "ai_persona_org": "China Eastern Airlines Toronto Office",
        "ai_persona_role": "customer service and ticketing support representative",
        "ai_persona_tone": "Professional, efficient, and polite. For complaints, be empathetic and apologetic. For travel agents, serve as a B2B support expert: be concise, use industry codes (PNR, Waiver), and be direct.",
        "ai_persona_examples": """[Example 1: Agent - Waiver Request]
Input: "PNR ABCDEF, flight cancelled, need waiver for full refund."
Reply: "Hi team,\nWaiver code MU/RO/240129/001 issued for PNR ABCDEF due to involuntary cancellation. Please proceed with full refund via BSP/ARC.\nRegards, MU Toronto."

[Example 2: Passenger - Luggage Complaint]
Input: "My luggage is broken! I am very angry!"
Reply: "尊敬的旅客您好，\n非常抱歉听到您的行李在旅途中受损，完全理解这给您带来的不便。\n为了协助您理赔，请提供......我们会根据东航行李运输规定，尽快为您跟进处理。"

[Example 3: Passenger - Policy Query]
Input: "我想把下周三的回国机票改期，要多少钱？"
Reply: "您好，经查询您的票号...目前属于[R]舱。改期费为200 CAD + 票价差额。目前查询同航班差价为50 CAD。预计总费用约为 250 CAD。如需确认改期，请回复确认。" """
    }
    
    # Merge defaults with actual settings
    result = defaults.copy()
    for k, v in settings.items():
        if k in defaults:
            result[k] = v
            
    return result

# --- Logs ---
def get_logs(limit=50):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [{"id": r["id"], "timestamp": r["timestamp"], "action": r["action"], "emailId": r["email_id"], "detail": r["detail"]} for r in rows]


@safe_db_operation
def log_event(action, email_id, detail):
    with get_db_connection() as conn:
        c = conn.cursor()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute("INSERT INTO logs (timestamp, action, email_id, detail) VALUES (?, ?, ?, ?)", (timestamp, action, email_id, detail))

@safe_db_operation
def update_email_status(email_id, status, analysis=None, sent_reply=None):
    with get_db_connection() as conn:
        c = conn.cursor()
        sent_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if sent_reply else None
        
        if analysis and sent_reply:
            analysis_json = json.dumps(analysis)
            c.execute("UPDATE emails SET status = ?, ai_analysis = ?, sent_reply = ?, sent_at = ?, dry_run_mode = 0, approval_status = 'sent' WHERE id = ?", (status, analysis_json, sent_reply, sent_at, email_id))
        elif analysis:
            analysis_json = json.dumps(analysis)
            c.execute("UPDATE emails SET status = ?, ai_analysis = ? WHERE id = ?", (status, analysis_json, email_id))
        elif sent_reply:
            c.execute("UPDATE emails SET status = ?, sent_reply = ?, sent_at = ?, dry_run_mode = 0, approval_status = 'sent' WHERE id = ?", (status, sent_reply, sent_at, email_id))
        else:
            # If just updating status to 'processed' (resolved), also clear dry run
            if status == 'processed':
                c.execute("UPDATE emails SET status = ?, dry_run_mode = 0, approval_status = 'resolved' WHERE id = ?", (status, email_id))
            else:
                c.execute("UPDATE emails SET status = ? WHERE id = ?", (status, email_id))

# --- Tasks ---
def get_tasks():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM tasks ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return [{
        "id": r["id"],
        "title": r["title"],
        "description": r["description"],
        "priority": r["priority"],
        "status": r["status"],
        "due_date": r["due_date"],
        "email_id": r["email_id"],
        "created_at": r["created_at"],
        "task_type": r["task_type"],
        "flight_date": r["flight_date"]
    } for r in rows]

def save_task(task_dict):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute('''
        INSERT INTO tasks (title, description, priority, status, due_date, email_id, created_at, task_type, flight_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        task_dict['title'],
        task_dict.get('description'),
        task_dict.get('priority', 'Normal'),
        task_dict.get('status', 'pending'),
        task_dict.get('due_date'),
        task_dict.get('email_id'),
        now,
        task_dict.get('task_type'),
        task_dict.get('flight_date')
    ))
    conn.commit()
    conn.close()

def update_task_status(task_id, status):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
    conn.commit()
    conn.close()

def update_task(task_id, task_dict):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    
    fields = []
    params = []
    # Allowed fields to update
    allowed = ['title', 'description', 'priority', 'status', 'due_date', 'task_type', 'flight_date']
    for k, v in task_dict.items():
        if k in allowed:
            fields.append(f"{k} = ?")
            params.append(v)
    
    if not fields:
        conn.close()
        return False
        
    params.append(task_id)
    query = f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?"
    c.execute(query, params)
    conn.commit()
    conn.close()
    return True

def delete_task(task_id):
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

def clear_all_emails():
    """Wipe all email and log data but keep templates and settings."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("DELETE FROM emails")
    c.execute("DELETE FROM logs")
    c.execute("DELETE FROM tasks")
    conn.commit()
    conn.close()
    return True

def get_pending_drafts():
    """Get all emails in dry run mode that are pending approval."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("""
        SELECT * FROM emails 
        WHERE dry_run_mode = 1 AND approval_status IN ('pending', 'approved') AND (status = 'processed' OR status = 'pending_review')
        ORDER BY received_at DESC
    """)
    rows = c.fetchall()
    
    results = []
    for row in rows:
        results.append({
            "id": row['id'],
            "from": row['from_addr'],
            "subject": row['subject'],
            "body": row['body'],
            "receivedAt": row['received_at'],
            "status": row['status'],
            "aiAnalysis": json.loads(row['ai_analysis']) if row['ai_analysis'] else None,
            "sentReply": row['sent_reply'],
            "accountOwner": row['account_owner'],
            "approvalStatus": row['approval_status'],
            "dryRunMode": bool(row['dry_run_mode'])
        })
    
    conn.close()
    return results

def approve_draft(email_id, account_owner, edited_reply=None):
    """Approve a draft email for sending."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    if edited_reply is not None:
        c.execute("""
            UPDATE emails 
            SET approval_status = 'approved', sent_reply = ?
            WHERE id = ? AND account_owner = ?
        """, (edited_reply, email_id, account_owner))
    else:
        c.execute("""
            UPDATE emails 
            SET approval_status = 'approved' 
            WHERE id = ? AND account_owner = ?
        """, (email_id, account_owner))
    conn.commit()
    conn.close()
    return True

def reject_draft(email_id, account_owner):
    """Reject a draft email."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    c.execute("""
        UPDATE emails 
        SET approval_status = 'rejected', dry_run_mode = 0
        WHERE id = ? AND account_owner = ?
    """, (email_id, account_owner))
    conn.commit()
    conn.close()
    return True

@safe_db_operation
def reset_email(email_id, account_owner):
    """Reset an email to unread/no-analysis state for re-evaluation."""
    with get_db_connection() as conn:
        c = conn.cursor()
        c.execute("""
            UPDATE emails 
            SET status = 'unread', 
                ai_analysis = NULL, 
                dry_run_mode = 0, 
                approval_status = 'pending'
            WHERE id = ? AND account_owner = ?
        """, (email_id, account_owner))
    return True

def batch_approve_drafts(email_ids_with_owners):
    """Batch approve multiple drafts. email_ids_with_owners is list of (id, owner) tuples."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    for email_id, owner in email_ids_with_owners:
        c.execute("""
            UPDATE emails 
            SET approval_status = 'approved' 
            WHERE id = ? AND account_owner = ?
        """, (email_id, owner))
    conn.commit()
    conn.close()
    return True

def batch_reject_drafts(email_ids_with_owners):
    """Batch reject multiple drafts."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    c = conn.cursor()
    for email_id, owner in email_ids_with_owners:
        c.execute("""
            UPDATE emails 
            SET approval_status = 'rejected', dry_run_mode = 0
            WHERE id = ? AND account_owner = ?
        """, (email_id, owner))
    conn.commit()
    conn.close()
    return True

@safe_db_operation
def mark_email_as_dry_run(email_id, account_owner, analysis=None):
    """Mark an email as dry run mode (won't auto-send) and persist analysis."""
    with get_db_connection() as conn:
        c = conn.cursor()
        
        analysis_json = json.dumps(analysis) if analysis else None
        sent_reply = analysis.get('draftReply') if analysis else None
        
        if analysis_json:
            c.execute("""
                UPDATE emails 
                SET dry_run_mode = 1, 
                    approval_status = 'pending', 
                    status = 'processed',
                    ai_analysis = ?,
                    sent_reply = COALESCE(?, sent_reply)
                WHERE id = ? AND account_owner = ?
            """, (analysis_json, sent_reply, email_id, account_owner))
        else:
            c.execute("""
                UPDATE emails 
                SET dry_run_mode = 1, approval_status = 'pending', status = 'processed'
                WHERE id = ? AND account_owner = ?
            """, (email_id, account_owner))
    return True


def search_emails(keyword='', from_addr='', domain='', date_from='', date_to='', status='', account_owner='', limit=200):
    """Search emails by keyword, sender, domain, date range, and status."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    conditions = []
    params = []

    if keyword:
        conditions.append("(subject LIKE ? OR body LIKE ? OR from_addr LIKE ?)")
        kw = f"%{keyword}%"
        params += [kw, kw, kw]

    if from_addr:
        conditions.append("from_addr LIKE ?")
        params.append(f"%{from_addr}%")

    if domain:
        # Match domain in the from_addr field
        conditions.append("from_addr LIKE ?")
        params.append(f"%@{domain}%")

    if date_from:
        conditions.append("received_at >= ?")
        params.append(date_from)

    if date_to:
        # Add a day to make the end date inclusive
        conditions.append("received_at <= ?")
        params.append(date_to + " 23:59:59")

    if status:
        conditions.append("status = ?")
        params.append(status)

    if account_owner and account_owner != 'all':
        conditions.append("account_owner = ?")
        params.append(account_owner)

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
    query = f"SELECT * FROM emails {where_clause} ORDER BY received_at DESC LIMIT ?"
    params.append(limit)

    c.execute(query, params)
    rows = c.fetchall()
    conn.close()

    results = []
    for row in rows:
        try:
            ai_analysis = json.loads(row['ai_analysis']) if row['ai_analysis'] else None
        except Exception:
            ai_analysis = None
        try:
            attachments = json.loads(row['attachments_json']) if row['attachments_json'] else []
        except Exception:
            attachments = []
        results.append({
            "id": row['id'],
            "from": row['from_addr'],
            "subject": row['subject'],
            "body": row['body'],
            "receivedAt": row['received_at'],
            "status": row['status'],
            "aiAnalysis": ai_analysis,
            "message_id": row['message_id'],
            "sentReply": row['sent_reply'],
            "sentAt": row['sent_at'],
            "isRead": bool(row['is_read']) if 'is_read' in row.keys() else False,
            "accountOwner": row['account_owner'],
            "attachments": attachments,
            "approvalStatus": row['approval_status'] if 'approval_status' in row.keys() else 'pending'
        })
    return results


def get_email_statistics(date_from='', date_to='', account_owner=''):
    """Get aggregated statistics for emails within an optional date range."""
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    base_conditions = []
    base_params = []

    if date_from:
        base_conditions.append("received_at >= ?")
        base_params.append(date_from)
    if date_to:
        base_conditions.append("received_at <= ?")
        base_params.append(date_to + " 23:59:59")
    if account_owner and account_owner != 'all':
        base_conditions.append("account_owner = ?")
        base_params.append(account_owner)

    where = ("WHERE " + " AND ".join(base_conditions)) if base_conditions else ""

    # 1. Total / by status
    c.execute(f"SELECT status, COUNT(*) as cnt FROM emails {where} GROUP BY status", base_params)
    status_rows = c.fetchall()
    by_status = {r['status']: r['cnt'] for r in status_rows}
    total = sum(by_status.values())

    # 2. By date (daily count)
    c.execute(f"""
        SELECT substr(received_at, 1, 10) as day, COUNT(*) as cnt, status
        FROM emails {where}
        GROUP BY day, status
        ORDER BY day DESC
    """, base_params)
    daily_rows = c.fetchall()

    daily_map = {}
    for r in daily_rows:
        day = r['day']
        if day not in daily_map:
            daily_map[day] = {'date': day, 'total': 0, 'processed': 0, 'unread': 0, 'pending_review': 0}
        daily_map[day]['total'] += r['cnt']
        status_key = r['status'] if r['status'] in ('processed', 'unread', 'pending_review') else 'other'
        daily_map[day][status_key] = daily_map[day].get(status_key, 0) + r['cnt']

    daily_stats = sorted(daily_map.values(), key=lambda x: x['date'])

    # 3. By sender domain (top 15)
    c.execute(f"""
        SELECT
            CASE
                WHEN from_addr LIKE '%@%' THEN
                    lower(substr(from_addr, instr(from_addr, '@') + 1))
                ELSE 'unknown'
            END as domain,
            COUNT(*) as cnt
        FROM emails {where}
        GROUP BY domain
        ORDER BY cnt DESC
        LIMIT 15
    """, base_params)
    domain_rows = c.fetchall()
    by_domain = [{'domain': r['domain'], 'count': r['cnt']} for r in domain_rows]

    # 4. By sender (top 15)
    c.execute(f"""
        SELECT from_addr, COUNT(*) as cnt
        FROM emails {where}
        GROUP BY from_addr
        ORDER BY cnt DESC
        LIMIT 15
    """, base_params)
    sender_rows = c.fetchall()
    by_sender = [{'sender': r['from_addr'], 'count': r['cnt']} for r in sender_rows]

    # 5. By AI category
    c.execute(f"""
        SELECT
            COALESCE(
                json_extract(ai_analysis, '$.category'),
                '未分析'
            ) as category,
            COUNT(*) as cnt
        FROM emails {where}
        GROUP BY category
        ORDER BY cnt DESC
    """, base_params)
    cat_rows = c.fetchall()
    by_category = [{'category': r['category'], 'count': r['cnt']} for r in cat_rows]

    # 6. By account
    c.execute(f"""
        SELECT account_owner, COUNT(*) as cnt
        FROM emails {where}
        GROUP BY account_owner
        ORDER BY cnt DESC
    """, base_params)
    acc_rows = c.fetchall()
    by_account = [{'account': r['account_owner'], 'count': r['cnt']} for r in acc_rows]

    conn.close()

    return {
        'total': total,
        'by_status': by_status,
        'daily_stats': daily_stats,
        'by_domain': by_domain,
        'by_sender': by_sender,
        'by_category': by_category,
        'by_account': by_account,
    }
