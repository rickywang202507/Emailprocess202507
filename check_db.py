import sqlite3
import sys

conn = sqlite3.connect('backend/mailguard.db')
c = conn.cursor()

print("=" * 80)
print("RECENT EMAILS (Last 10):")
print("=" * 80)
c.execute('''
    SELECT id, status, dry_run_mode, approval_status, account_owner, subject 
    FROM emails 
    ORDER BY received_at DESC 
    LIMIT 10
''')
for row in c.fetchall():
    print(f"ID: {row[0]}")
    print(f"  Status: {row[1]}")
    print(f"  DryRun: {row[2]}")
    print(f"  Approval: {row[3]}")
    print(f"  Owner: {row[4]}")
    print(f"  Subject: {row[5][:50]}...")
    print()

print("=" * 80)
print("PENDING DRAFTS QUERY (What the app uses):")
print("=" * 80)
c.execute('''
    SELECT id, status, dry_run_mode, approval_status 
    FROM emails 
    WHERE dry_run_mode = 1 AND approval_status = 'pending' AND (status = 'processed' OR status = 'pending_review')
    ORDER BY received_at DESC
''')
results = c.fetchall()
print(f"Found {len(results)} pending drafts")
for row in results:
    print(f"  ID: {row[0]}, Status: {row[1]}, DryRun: {row[2]}, Approval: {row[3]}")

print()
print("=" * 80)
print("EMAILS WITH DRY_RUN_MODE = 1:")
print("=" * 80)
c.execute('''
    SELECT id, status, dry_run_mode, approval_status 
    FROM emails 
    WHERE dry_run_mode = 1
    ORDER BY received_at DESC
''')
results = c.fetchall()
print(f"Found {len(results)} emails with dry_run_mode = 1")
for row in results:
    print(f"  ID: {row[0]}, Status: {row[1]}, DryRun: {row[2]}, Approval: {row[3]}")

conn.close()
