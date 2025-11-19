---
name: project-organizer
description: Organize project workspace by identifying and removing unused files, restructuring folders logically, documenting work history in HISTORY.md, and committing changes to Git. Use this skill when the user requests project cleanup, workspace organization, or history documentation (e.g., "프로젝트 정리해줘", "작업 히스토리 업데이트해줘", "정리하고 커밋해줘").
---

# Project Organizer

## Overview

Maintain clean, well-organized project workspaces by automating cleanup, folder organization, and documentation. This skill identifies unused files, restructures directories logically, maintains a comprehensive work history, and commits changes to version control.

## When to Use This Skill

Activate this skill when users request:
- "프로젝트 정리해줘" (Clean up the project)
- "안쓰는 파일 삭제해줘" (Delete unused files)
- "작업 히스토리 업데이트해줘" (Update work history)
- "정리하고 커밋해줘" (Organize and commit)
- End of sprint or milestone
- Before major refactoring
- When workspace becomes cluttered

## Workflow

### Step 1: Analyze Current Workspace

First, understand the project structure and identify cleanup needs:

```bash
# List all files with size and modification time
find . -type f -exec ls -lh {} \; | head -50

# Identify large files
find . -type f -size +1M -exec ls -lh {} \;

# Find recently modified files (last 7 days)
find . -type f -mtime -7 -exec ls -lh {} \;

# Find old files (not modified in 30+ days)
find . -type f -mtime +30 -exec ls -lh {} \;
```

Ask the user for confirmation before proceeding:
- "현재 작업폴더에서 [N]개의 파일을 찾았습니다. 정리를 진행할까요?"

### Step 2: Identify Unused Files

Use `scripts/find_unused_files.py` to detect common unused file patterns:

```bash
python scripts/find_unused_files.py <project-path>
```

The script identifies:
- Temporary files (`*.tmp`, `*.bak`, `*.swp`)
- Build artifacts (`*.pyc`, `__pycache__`, `node_modules`, `.next`, `dist`)
- IDE files (`.DS_Store`, `Thumbs.db`, `desktop.ini`)
- Log files (`*.log`)
- Duplicate files (same name with `.copy`, `.old` suffix)

**Output**: JSON list of files categorized by type

**User Confirmation**: Present the list grouped by category and ask:
- "다음 파일들을 삭제하시겠습니까? [카테고리별 개수]"
- Show top 10 files per category for review

### Step 3: Organize Folders

Use `scripts/organize_folders.py` to restructure the workspace:

```bash
python scripts/organize_folders.py <project-path>
```

**Standard Folder Structure** (reference: `references/folder_structure.md`):

```
project/
├── src/              # Source code
├── lib/              # Libraries and utilities
├── app/              # Application code
├── public/           # Public assets
├── docs/             # Documentation
├── scripts/          # Utility scripts
├── tests/            # Test files
├── archive/          # Old/unused but preserved files
│   ├── 2024-01-15/   # Date-stamped snapshots
│   └── backup/       # General backups
└── temp/             # Temporary work (gitignored)
```

The script:
1. Creates missing standard folders
2. Moves misplaced files to appropriate directories
3. Creates `archive/YYYY-MM-DD/` for files to preserve but not actively use
4. Suggests `.gitignore` updates

**User Confirmation**: Show move plan before execution

### Step 4: Update HISTORY.md

Use `scripts/update_history.py` to document work session:

```bash
python scripts/update_history.py <project-path>
```

The script:
1. Reads git log since last HISTORY.md update
2. Analyzes modified files and commit messages
3. Generates session summary using `assets/HISTORY_TEMPLATE.md`

**Template Structure**:
```markdown
## YYYY-MM-DD - [Session Title]

### Summary
[1-2 sentence overview]

### Changes Made
- **[Category]**: [Description]
  - File: `path/to/file.js` (lines XX-YY)
  - Change: [What changed and why]

### Technical Details
- **Technology**: [Frameworks/libraries used]
- **Performance**: [Metrics if applicable]
- **Issues Resolved**: [Problems fixed]

### Next Steps
- [ ] [Pending task 1]
- [ ] [Pending task 2]

### Files Changed
- `path/to/file1.js` - [Brief description]
- `path/to/file2.py` - [Brief description]

---
```

**Interactive Mode**: Ask user for:
- Session title (auto-suggest from commits)
- Additional context not in commits
- Priority next steps

### Step 5: Git Commit

Commit the organization changes:

```bash
# Stage cleanup changes
git add .

# Commit with descriptive message
git commit -m "chore: 프로젝트 정리 및 문서화

- 안쓰는 파일 [N]개 삭제
- 폴더 구조 재정리 ([구체적 변경사항])
- HISTORY.md 업데이트 ([날짜] 세션 추가)

🤖 Generated with Claude Code
Co-Authored-By: Claude <noreply@anthropic.com>"

# Push to remote
git push
```

**Safety Checks**:
1. Run `git status` first to review changes
2. Show diff summary to user
3. Confirm before pushing to remote
4. Check for sensitive files (warn if `.env`, `*.key` found)

## Resources

### scripts/

#### find_unused_files.py
Scans project directory for unused files based on patterns and heuristics.

**Usage**:
```bash
python scripts/find_unused_files.py <project-path> [--dry-run]
```

**Output**: JSON with categories:
```json
{
  "temporary": ["file1.tmp", "file2.bak"],
  "build_artifacts": ["dist/", "node_modules/"],
  "ide_files": [".DS_Store"],
  "logs": ["debug.log"],
  "duplicates": ["script.old.py"]
}
```

#### organize_folders.py
Reorganizes project files into standard folder structure.

**Usage**:
```bash
python scripts/organize_folders.py <project-path> [--dry-run]
```

**Flags**:
- `--dry-run`: Preview changes without executing
- `--create-archive`: Create archive folder for old files

#### update_history.py
Generates HISTORY.md entry from git commits and user input.

**Usage**:
```bash
python scripts/update_history.py <project-path> [--interactive]
```

**Flags**:
- `--interactive`: Prompt for additional context
- `--since <date>`: Start from specific date (default: last update)

### references/

#### cleanup_patterns.md
Comprehensive list of file patterns to identify as unused, with reasoning and exceptions.

**Load this when**: Determining which files to delete or encountering unfamiliar file types.

#### folder_structure.md
Standard folder organization guidelines for different project types (web, data science, ML, etc.).

**Load this when**: User has non-standard project structure or needs customization.

### assets/

#### HISTORY_TEMPLATE.md
Template for HISTORY.md entries with placeholders for session documentation.

**Used by**: `update_history.py` script to generate consistent documentation format.

## Best Practices

1. **Always Confirm Deletions**: Never delete files without user approval
2. **Preserve in Archive**: Move questionable files to `archive/` instead of deleting
3. **Git-Aware**: Check `.gitignore` before organizing to respect existing exclusions
4. **Incremental**: Process large projects in stages (e.g., one subfolder at a time)
5. **Backup First**: Suggest `git commit` before major reorganization for easy rollback

## Common Scenarios

### Scenario 1: Quick Cleanup
User: "임시 파일만 빠르게 삭제해줘"

1. Run `find_unused_files.py` with `--category temporary`
2. Show list, get approval
3. Delete files
4. No folder reorganization
5. No HISTORY.md update
6. Simple commit: "chore: 임시 파일 정리"

### Scenario 2: Full Organization
User: "프로젝트 전체 정리해줘"

1. Complete Steps 1-5 in order
2. Archive old files instead of deleting
3. Full HISTORY.md documentation
4. Comprehensive commit message

### Scenario 3: History Documentation Only
User: "작업 히스토리만 업데이트해줘"

1. Skip to Step 4
2. Run `update_history.py --interactive`
3. Commit only HISTORY.md changes

## Error Handling

- **Permission Denied**: Suggest running with appropriate permissions or skip files
- **Git Conflicts**: Warn user and suggest resolving manually
- **Large Files**: Warn before moving/deleting files >100MB
- **No Changes**: Inform user if workspace is already organized
