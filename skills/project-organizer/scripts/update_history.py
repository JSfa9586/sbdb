#!/usr/bin/env python3
"""
Update HISTORY.md with work session documentation.

Generates session summaries from git commits and user input.
"""

import os
import subprocess
import argparse
from pathlib import Path
from datetime import datetime
import re

def run_git_command(args, cwd):
    """Run a git command and return output."""
    try:
        result = subprocess.run(
            ['git'] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Git 명령어 실패: {e}")
        return None

def get_last_history_date(project_path):
    """Get the date of the last HISTORY.md entry."""
    history_path = os.path.join(project_path, 'HISTORY.md')

    if not os.path.exists(history_path):
        return None

    with open(history_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Find the most recent date header (## YYYY-MM-DD)
    matches = re.findall(r'^## (\d{4}-\d{2}-\d{2})', content, re.MULTILINE)

    if matches:
        return matches[0]  # First match is most recent

    return None

def get_commits_since(project_path, since_date=None):
    """Get git commits since a specific date."""
    args = ['log', '--pretty=format:%H|%ai|%s|%an', '--no-merges']

    if since_date:
        args.append(f'--since={since_date}')
    else:
        # Get last 10 commits if no date specified
        args.append('-10')

    output = run_git_command(args, project_path)

    if not output:
        return []

    commits = []
    for line in output.split('\n'):
        if not line.strip():
            continue

        parts = line.split('|')
        if len(parts) >= 4:
            commits.append({
                'hash': parts[0],
                'date': parts[1],
                'message': parts[2],
                'author': parts[3]
            })

    return commits

def get_changed_files(project_path, commit_hash):
    """Get list of files changed in a commit."""
    args = ['show', '--name-only', '--pretty=format:', commit_hash]
    output = run_git_command(args, project_path)

    if not output:
        return []

    return [f.strip() for f in output.split('\n') if f.strip()]

def categorize_commits(commits, project_path):
    """Categorize commits by type."""
    categories = {
        'features': [],
        'fixes': [],
        'refactors': [],
        'docs': [],
        'tests': [],
        'chores': []
    }

    for commit in commits:
        msg = commit['message'].lower()

        # Get changed files for context
        commit['files'] = get_changed_files(project_path, commit['hash'])

        # Categorize by commit message prefix
        if msg.startswith('feat') or 'feature' in msg or '기능' in msg:
            categories['features'].append(commit)
        elif msg.startswith('fix') or 'bug' in msg or '수정' in msg or '버그' in msg:
            categories['fixes'].append(commit)
        elif msg.startswith('refactor') or 'refactor' in msg or '리팩토링' in msg:
            categories['refactors'].append(commit)
        elif msg.startswith('docs') or 'documentation' in msg or '문서' in msg:
            categories['docs'].append(commit)
        elif msg.startswith('test') or 'testing' in msg or '테스트' in msg:
            categories['tests'].append(commit)
        elif msg.startswith('chore') or '정리' in msg or 'cleanup' in msg:
            categories['chores'].append(commit)
        else:
            categories['chores'].append(commit)

    return categories

def suggest_session_title(categorized_commits):
    """Suggest a session title based on commits."""
    # Count commits by category
    counts = {cat: len(commits) for cat, commits in categorized_commits.items() if commits}

    if not counts:
        return "General Updates"

    # Find dominant category
    dominant = max(counts.items(), key=lambda x: x[1])

    title_map = {
        'features': '신규 기능 개발',
        'fixes': '버그 수정 및 개선',
        'refactors': '코드 리팩토링',
        'docs': '문서화 작업',
        'tests': '테스트 작성',
        'chores': '프로젝트 정리'
    }

    return title_map.get(dominant[0], '프로젝트 업데이트')

def generate_summary(categorized_commits):
    """Generate a summary of changes."""
    summary_parts = []

    for category, commits in categorized_commits.items():
        if not commits:
            continue

        category_names = {
            'features': '신규 기능',
            'fixes': '버그 수정',
            'refactors': '리팩토링',
            'docs': '문서화',
            'tests': '테스트',
            'chores': '기타 작업'
        }

        summary_parts.append(f"{category_names[category]} {len(commits)}건")

    if summary_parts:
        return f"{', '.join(summary_parts)} 완료"
    else:
        return "프로젝트 작업 진행"

def generate_changes_section(categorized_commits):
    """Generate the Changes Made section."""
    sections = []

    category_names = {
        'features': '신규 기능',
        'fixes': '버그 수정',
        'refactors': '리팩토링',
        'docs': '문서화',
        'tests': '테스트',
        'chores': '기타'
    }

    for category, commits in categorized_commits.items():
        if not commits:
            continue

        sections.append(f"- **{category_names[category]}**:")

        for commit in commits[:5]:  # Limit to 5 most recent per category
            sections.append(f"  - {commit['message']}")

            # Add file info
            if commit['files']:
                for file in commit['files'][:3]:  # Limit to 3 files
                    sections.append(f"    - File: `{file}`")

        if len(commits) > 5:
            sections.append(f"  - ... 외 {len(commits) - 5}개 커밋")

    return '\n'.join(sections)

def generate_files_changed_section(categorized_commits):
    """Generate the Files Changed section."""
    all_files = set()

    for commits in categorized_commits.values():
        for commit in commits:
            all_files.update(commit.get('files', []))

    if not all_files:
        return ""

    lines = []
    for file in sorted(all_files)[:20]:  # Limit to 20 files
        lines.append(f"- `{file}`")

    if len(all_files) > 20:
        lines.append(f"- ... 외 {len(all_files) - 20}개 파일")

    return '\n'.join(lines)

def load_template(skill_path):
    """Load the HISTORY.md template."""
    template_path = os.path.join(skill_path, 'assets', 'HISTORY_TEMPLATE.md')

    if os.path.exists(template_path):
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()

    # Default template if file doesn't exist
    return """## {date} - {title}

### Summary
{summary}

### Changes Made
{changes}

### Technical Details
{technical_details}

### Next Steps
{next_steps}

### Files Changed
{files_changed}

---
"""

def generate_history_entry(project_path, skill_path, interactive=False, since_date=None):
    """Generate a HISTORY.md entry."""
    print(f"🔍 Git 커밋 분석 중...")

    # Get commits
    commits = get_commits_since(project_path, since_date)

    if not commits:
        print("⚠️  새로운 커밋이 없습니다.")
        return None

    print(f"📊 {len(commits)}개 커밋 발견")

    # Categorize
    categorized = categorize_commits(commits, project_path)

    # Generate content
    date = datetime.now().strftime('%Y-%m-%d')
    title = suggest_session_title(categorized)
    summary = generate_summary(categorized)
    changes = generate_changes_section(categorized)
    files_changed = generate_files_changed_section(categorized)

    # Interactive mode
    if interactive:
        print("\n" + "="*60)
        print("📝 세션 정보 입력")
        print("="*60)

        user_title = input(f"세션 제목 (기본: {title}): ").strip()
        if user_title:
            title = user_title

        additional_context = input("추가 컨텍스트 (선택): ").strip()
        if additional_context:
            summary += f" {additional_context}"

        next_steps_input = input("다음 단계 (쉼표로 구분, 선택): ").strip()
        if next_steps_input:
            next_steps = '\n'.join([f"- [ ] {step.strip()}" for step in next_steps_input.split(',')])
        else:
            next_steps = "- [ ] 추가 작업 예정"
    else:
        next_steps = "- [ ] 추가 작업 예정"

    # Technical details (auto-detect)
    technical_details = detect_technologies(categorized)

    # Load template
    template = load_template(skill_path)

    # Fill template
    entry = template.format(
        date=date,
        title=title,
        summary=summary,
        changes=changes,
        technical_details=technical_details,
        next_steps=next_steps,
        files_changed=files_changed
    )

    return entry

def detect_technologies(categorized_commits):
    """Auto-detect technologies used based on file extensions."""
    techs = set()

    for commits in categorized_commits.values():
        for commit in commits:
            for file in commit.get('files', []):
                ext = os.path.splitext(file)[1]

                if ext in ['.js', '.jsx', '.ts', '.tsx']:
                    techs.add('JavaScript/TypeScript')
                elif ext in ['.py']:
                    techs.add('Python')
                elif ext in ['.java']:
                    techs.add('Java')
                elif ext in ['.go']:
                    techs.add('Go')
                elif ext in ['.rs']:
                    techs.add('Rust')
                elif ext in ['.md']:
                    techs.add('Documentation')

                # Check for specific files
                if 'package.json' in file:
                    techs.add('Node.js')
                elif 'requirements.txt' in file or 'setup.py' in file:
                    techs.add('Python')
                elif 'Dockerfile' in file:
                    techs.add('Docker')

    if techs:
        return '- **Technology**: ' + ', '.join(sorted(techs))
    else:
        return '- **Technology**: N/A'

def update_history_file(project_path, entry):
    """Prepend entry to HISTORY.md."""
    history_path = os.path.join(project_path, 'HISTORY.md')

    # Read existing content
    existing_content = ""
    if os.path.exists(history_path):
        with open(history_path, 'r', encoding='utf-8') as f:
            existing_content = f.read()

    # Prepend new entry
    new_content = entry + "\n\n" + existing_content

    # Write back
    with open(history_path, 'w', encoding='utf-8') as f:
        f.write(new_content)

    print(f"✅ HISTORY.md 업데이트 완료: {history_path}")

def main():
    parser = argparse.ArgumentParser(description='Update HISTORY.md with session documentation')
    parser.add_argument('project_path', help='Path to project directory')
    parser.add_argument('--interactive', action='store_true', help='Interactive mode for additional context')
    parser.add_argument('--since', help='Start from specific date (YYYY-MM-DD)')
    parser.add_argument('--skill-path', default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        help='Path to skill directory (for template)')

    args = parser.parse_args()

    # Determine since date
    since_date = args.since
    if not since_date:
        last_date = get_last_history_date(args.project_path)
        if last_date:
            since_date = last_date
            print(f"📅 마지막 업데이트: {last_date}")
        else:
            print("📅 HISTORY.md가 없거나 비어있음, 최근 10개 커밋 사용")

    # Generate entry
    entry = generate_history_entry(
        args.project_path,
        args.skill_path,
        args.interactive,
        since_date
    )

    if entry:
        # Preview
        print("\n" + "="*60)
        print("📄 생성된 히스토리 엔트리:")
        print("="*60)
        print(entry)
        print("="*60)

        # Confirm
        response = input("\nHISTORY.md에 추가하시겠습니까? (y/n): ")
        if response.lower() == 'y':
            update_history_file(args.project_path, entry)
        else:
            print("❌ 취소됨")
            return 1

    return 0

if __name__ == '__main__':
    exit(main())
