# Debugging: Emails Disappearing After Reset

## Issue Description

When resetting an email to move it back to the "need to process" list:
1. User clicks reset on Email A
2. Email A successfully moves to "待处理" (unread) status ✅
3. **BUT** other emails (B, C, D) in "Batch Review" also disappear ❌

## Investigation Steps Taken

### 1. Code Review
- ✅ Verified `reset_email()` function only affects ONE email (uses `WHERE id = ? AND account_owner = ?`)
- ✅ Confirmed no automatic reset logic exists
- ✅ Confirmed no code is deleting multiple emails
- ✅ Reset requires user confirmation dialog

### 2. Possible Causes

#### Theory 1: Frontend State Issue
- The `pendingDrafts` state might be getting cleared incorrectly during the refresh cycle
- React state updates might be happening out of order

#### Theory 2: Race Condition
- Multiple fetch calls (`fetchPendingDrafts`, `fetchEmails`, `fetchLogs`) happening simultaneously
- One might be overwriting the other's results

#### Theory 3: Database Lock
- SQLite might be locked during reset operation
- Subsequent queries might return empty results temporarily

#### Theory 4: Backend Query Issue
- The `get_pending_drafts()` SQL query might have a bug
- Query: `WHERE dry_run_mode = 1 AND approval_status = 'pending' AND (status = 'processed' OR status = 'pending_review')`

## Debugging Tools Added

### 1. Enhanced `handleResetEmail()` Logging
**Location**: `src/App.jsx` lines 296-344

**What it logs**:
- Email ID being reset
- Number of pending drafts BEFORE reset
- IDs of all pending drafts BEFORE reset
- Each step of the refresh process
- Final state after refresh complete

**How to use**:
1. Open browser console (F12 → Console)
2. Click reset on an email
3. Watch for `=== RESET EMAIL DEBUG ===` output
4. Check if pending drafts count changes unexpectedly

### 2. Enhanced `fetchPendingDrafts()` Logging
**Location**: `src/App.jsx` line 251

**What it logs**:
- Response status from backend
- Count of drafts returned
- Number of draft objects in array

**How to use**:
1. Watch console for `fetchPendingDrafts response:` messages
2. Check if backend is returning correct count
3. Compare count before and after reset

## How to Diagnose

### Step-by-Step Process:
1. **Open browser console** (F12 → Console)
2. **Clear console** (click trash icon)
3. **Navigate to Batch Review tab**
4. **Note how many emails are shown**
5. **Click reset on ONE email**
6. **Confirm the dialog**
7. **Watch the console output**

### What to Look For:

```
=== RESET EMAIL DEBUG ===
Resetting email: 158446 muyyzsales@chinaeastern.ca
Pending drafts BEFORE reset: 5 [158446, 158447, 158448, 158449, 158450]
Reset successful, refreshing data...
Fetching pending drafts...
fetchPendingDrafts response: success count: 4 drafts: 4  ← Should be 4 (one was reset)
Fetching emails...
Fetching logs...
Data refresh complete
=== END RESET DEBUG ===
```

### Red Flags to Watch For:

❌ **If you see**:
```
fetchPendingDrafts response: success count: 0 drafts: 0
```
→ Backend is returning empty list (database issue or query bug)

❌ **If you see**:
```
Pending drafts BEFORE reset: 5
fetchPendingDrafts response: success count: 5 drafts: 5
```
→ Reset didn't work, email wasn't actually reset

❌ **If console shows errors**:
→ Network issue or backend crash

## Next Steps Based on Findings

### If Backend Returns Empty List:
- Check backend terminal for errors
- Check SQLite database directly
- Verify `get_pending_drafts()` SQL query

### If Frontend State Issue:
- Check React DevTools for state changes
- Verify `setPendingDrafts()` is being called correctly
- Check for race conditions in state updates

### If Database Lock:
- Add retry logic with exponential backoff
- Increase SQLite timeout
- Use connection pooling

## Temporary Workaround

If emails keep disappearing, you can:
1. **Don't use reset** - Instead, manually process the email again
2. **Refresh the page** after reset to reload all data
3. **Use the "All Emails" tab** to find the emails that disappeared

## Files Modified

- `src/App.jsx`:
  - Enhanced `handleResetEmail()` with comprehensive logging (lines 296-344)
  - Enhanced `fetchPendingDrafts()` with response logging (line 251)

## Testing Instructions

1. Restart frontend (if not already running with hot reload)
2. Open browser console
3. Try resetting an email
4. Share the console output with me
5. I can then pinpoint the exact issue

## Expected Console Output

```
=== RESET EMAIL DEBUG ===
Resetting email: 123 user@example.com
Pending drafts BEFORE reset: 3 [123, 124, 125]
Reset successful, refreshing data...
Fetching pending drafts...
fetchPendingDrafts response: success count: 2 drafts: 2
Fetching emails...
Fetching logs...
Data refresh complete
=== END RESET DEBUG ===
```

This shows:
- Started with 3 drafts
- Reset email 123
- Now have 2 drafts (124, 125)
- Everything working correctly ✅
