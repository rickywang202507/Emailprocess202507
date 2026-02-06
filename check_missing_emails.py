import sqlite3
import json

conn = sqlite3.connect('backend/mailguard.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()

print("="*50)
print("E-MAIL STATUS SUMMARY")
print("="*50)

# 1. Count by status
c.execute("SELECT status, count(*) as count FROM emails GROUP BY status")
for row in c.fetchall():
    print(f"Status: {row['status']:<15} Count: {row['count']}")

print("\n"+"="*50)
print("SPECIFIC DETAILS FOR 'muyyzsales@chinaeastern.ca'")
print("="*50)

# 2. Check the 6 emails for this account
c.execute("""
    SELECT id, status, dry_run_mode, approval_status, subject 
    FROM emails 
    WHERE account_owner LIKE 'muyyzsales%' 
    LIMIT 10
""")
rows = c.fetchall()
if not rows:
    print("No emails found for this account!")
else:
    for row in rows:
        print(f"ID: {row['id']}")
        print(f"  Subject: {row['subject'][:50]}...")
        print(f"  Status: {row['status']}")
        print(f"  DryRun: {row['dry_run_mode']}")
        print(f"  Approval: {row['approval_status']}")
        print("-" * 30)

conn.close()
