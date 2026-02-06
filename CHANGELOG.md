# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-02-06

### Added
- **Task Management Enhancement**: Added the ability to edit existing tasks in the Task Center.
- **RAG Visibility**: Enhanced UI to show RAG (Retrieval-Augmented Generation) source indicators in the email list and detail view.
- **System Documentation**: Added `SYSTEM_INTRO_CN.md` for team onboarding and system explanation.

### Fixed
- **App.jsx Stability**: Resolved "Unexpected token" and rendering errors caused by corrupted code blocks.
- **IMAP Logic**: Restored Monday-specific email fetching logic (fetching from Friday 5 PM).
- **File System**: Sanitized attachment handling for Windows compatibility (handling special characters in filenames).
- **Data Persistence**: Fixed email disappearing bug after reset and ensured AI analysis results persist correctly during Dry Run.
- **UI Refresh**: Fixed issues with UI not properly reflecting updated states after background sync.

### Internal
- Cleaned up temporary development comments and debug code in `App.jsx`.
- Verified database integrity constraints for tasks and emails.

## [1.0.0] - 2026-01-28

### Added
- Initial release with core features:
  - Multi-account IMAP email fetching.
  - Gemini 2.0 AI analysis and classification.
  - RAG knowledge base integration (PDF/Knowledge management).
  - Dry Run and Full Auto operation modes.
  - Task Center integration.
  - SMTP email reply functionality.
