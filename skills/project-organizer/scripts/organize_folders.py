#!/usr/bin/env python3
"""
Organize project folders into standard structure.

Reorganizes files into conventional project layout and creates archive folders.
"""

import os
import shutil
import json
import argparse
from pathlib import Path
from datetime import datetime

# Standard folder structure
STANDARD_FOLDERS = {
    'src': 'Source code files',
    'lib': 'Libraries and utilities',
    'app': 'Application code',
    'public': 'Public assets',
    'docs': 'Documentation',
    'scripts': 'Utility scripts',
    'tests': 'Test files',
    'archive': 'Old/unused but preserved files',
    'temp': 'Temporary work (gitignored)'
}

# File extension to folder mapping
EXTENSION_MAP = {
    # Source code
    '.js': 'src',
    '.jsx': 'src',
    '.ts': 'src',
    '.tsx': 'src',
    '.py': 'src',
    '.java': 'src',
    '.cpp': 'src',
    '.c': 'src',
    '.go': 'src',
    '.rs': 'src',

    # Documentation
    '.md': 'docs',
    '.txt': 'docs',
    '.pdf': 'docs',
    '.doc': 'docs',
    '.docx': 'docs',

    # Scripts
    '.sh': 'scripts',
    '.bat': 'scripts',
    '.ps1': 'scripts',

    # Tests
    '.test.js': 'tests',
    '.test.ts': 'tests',
    '.spec.js': 'tests',
    '.spec.ts': 'tests',
    '_test.py': 'tests',

    # Assets
    '.png': 'public',
    '.jpg': 'public',
    '.jpeg': 'public',
    '.gif': 'public',
    '.svg': 'public',
    '.ico': 'public'
}

# Patterns to identify archive candidates
ARCHIVE_PATTERNS = [
    'old', 'backup', 'copy', 'temp', 'tmp',
    '(2)', '(3)', '- Copy', '_old', '_backup'
]

def should_ignore(path, project_path):
    """Check if path should be ignored."""
    ignore_dirs = {'.git', '.venv', 'venv', 'env', 'node_modules',
                   '.next', 'dist', 'build', '__pycache__'}

    rel_path = os.path.relpath(path, project_path)
    parts = Path(rel_path).parts

    return any(ignore in parts for ignore in ignore_dirs)

def is_archive_candidate(filename):
    """Check if file should be moved to archive."""
    filename_lower = filename.lower()
    return any(pattern in filename_lower for pattern in ARCHIVE_PATTERNS)

def get_destination_folder(filepath, project_path):
    """Determine destination folder for a file."""
    filename = os.path.basename(filepath)
    file_ext = os.path.splitext(filename)[1]

    # Check if it's an archive candidate
    if is_archive_candidate(filename):
        return 'archive'

    # Check for test files (special pattern)
    if any(pattern in filename for pattern in ['.test.', '.spec.', '_test.']):
        return 'tests'

    # Check extension mapping
    if file_ext in EXTENSION_MAP:
        return EXTENSION_MAP[file_ext]

    # Default to docs for unknown types
    return 'docs'

def analyze_project_structure(project_path, dry_run=False):
    """Analyze current project structure and suggest reorganization."""
    project_path = Path(project_path).resolve()

    results = {
        'missing_folders': [],
        'files_to_move': [],
        'archive_candidates': [],
        'stats': {
            'total_files': 0,
            'files_in_root': 0,
            'misplaced_files': 0
        }
    }

    # Check for missing standard folders
    for folder_name in STANDARD_FOLDERS.keys():
        folder_path = project_path / folder_name
        if not folder_path.exists():
            results['missing_folders'].append({
                'name': folder_name,
                'description': STANDARD_FOLDERS[folder_name]
            })

    # Scan files
    for root, dirs, files in os.walk(project_path):
        # Remove ignored directories
        dirs[:] = [d for d in dirs if not should_ignore(os.path.join(root, d), project_path)]

        for filename in files:
            full_path = os.path.join(root, filename)
            rel_path = os.path.relpath(full_path, project_path)

            if should_ignore(full_path, project_path):
                continue

            results['stats']['total_files'] += 1

            # Check if file is in root directory
            if os.path.dirname(rel_path) == '':
                results['stats']['files_in_root'] += 1

            # Get suggested destination
            suggested_dest = get_destination_folder(full_path, project_path)
            current_dir = os.path.dirname(rel_path)

            # Check if file should be moved
            if current_dir != suggested_dest and current_dir != '':
                # Skip if already in a standard folder
                first_part = current_dir.split(os.sep)[0] if os.sep in current_dir else current_dir
                if first_part not in STANDARD_FOLDERS:
                    results['stats']['misplaced_files'] += 1

                    move_info = {
                        'current': rel_path,
                        'suggested': os.path.join(suggested_dest, filename),
                        'reason': f'Extension {os.path.splitext(filename)[1]} → {suggested_dest}'
                    }

                    if is_archive_candidate(filename):
                        results['archive_candidates'].append(move_info)
                    else:
                        results['files_to_move'].append(move_info)

    return results

def create_missing_folders(project_path, missing_folders, dry_run=False):
    """Create missing standard folders."""
    created = []

    for folder_info in missing_folders:
        folder_path = os.path.join(project_path, folder_info['name'])

        if dry_run:
            print(f"[DRY RUN] 폴더 생성: {folder_path}")
        else:
            os.makedirs(folder_path, exist_ok=True)
            print(f"✅ 폴더 생성: {folder_info['name']} - {folder_info['description']}")

        created.append(folder_info['name'])

    return created

def move_files(project_path, files_to_move, create_archive=False, dry_run=False):
    """Move files to their suggested locations."""
    moved = []

    # Create archive folder with date if needed
    if create_archive:
        archive_date = datetime.now().strftime('%Y-%m-%d')
        archive_path = os.path.join(project_path, 'archive', archive_date)

        if not dry_run:
            os.makedirs(archive_path, exist_ok=True)

    for move_info in files_to_move:
        current_path = os.path.join(project_path, move_info['current'])
        suggested_path = os.path.join(project_path, move_info['suggested'])

        # Create destination directory if needed
        dest_dir = os.path.dirname(suggested_path)

        if dry_run:
            print(f"[DRY RUN] 이동: {move_info['current']} → {move_info['suggested']}")
            print(f"          이유: {move_info['reason']}")
        else:
            os.makedirs(dest_dir, exist_ok=True)

            # Check if destination exists
            if os.path.exists(suggested_path):
                print(f"⚠️  건너뜀 (이미 존재): {move_info['suggested']}")
                continue

            shutil.move(current_path, suggested_path)
            print(f"✅ 이동: {move_info['current']} → {move_info['suggested']}")

        moved.append(move_info)

    return moved

def suggest_gitignore_updates(project_path):
    """Suggest .gitignore updates for new folders."""
    gitignore_path = os.path.join(project_path, '.gitignore')
    suggestions = []

    # Read existing .gitignore
    existing_patterns = set()
    if os.path.exists(gitignore_path):
        with open(gitignore_path, 'r', encoding='utf-8') as f:
            existing_patterns = {line.strip() for line in f if line.strip() and not line.startswith('#')}

    # Suggest patterns
    recommended_patterns = {
        'temp/',
        'temp/*',
        'archive/',
        '*.tmp',
        '*.bak',
        '*.log'
    }

    for pattern in recommended_patterns:
        if pattern not in existing_patterns:
            suggestions.append(pattern)

    return suggestions

def print_analysis_report(results):
    """Print analysis report."""
    print("\n" + "="*60)
    print("📊 프로젝트 구조 분석 결과")
    print("="*60)

    # Stats
    print(f"\n📈 통계:")
    print(f"  총 파일: {results['stats']['total_files']}개")
    print(f"  루트 디렉토리 파일: {results['stats']['files_in_root']}개")
    print(f"  재배치 필요: {results['stats']['misplaced_files']}개")

    # Missing folders
    if results['missing_folders']:
        print(f"\n📁 생성 필요 폴더 ({len(results['missing_folders'])}개):")
        for folder in results['missing_folders']:
            print(f"  • {folder['name']}: {folder['description']}")
    else:
        print("\n✅ 표준 폴더 구조가 모두 존재합니다")

    # Files to move
    if results['files_to_move']:
        print(f"\n🔄 재배치 권장 파일 ({len(results['files_to_move'])}개):")
        for move_info in results['files_to_move'][:10]:
            print(f"  • {move_info['current']} → {move_info['suggested']}")
        if len(results['files_to_move']) > 10:
            print(f"  ... 외 {len(results['files_to_move']) - 10}개")

    # Archive candidates
    if results['archive_candidates']:
        print(f"\n📦 아카이브 권장 파일 ({len(results['archive_candidates'])}개):")
        for move_info in results['archive_candidates'][:10]:
            print(f"  • {move_info['current']}")
        if len(results['archive_candidates']) > 10:
            print(f"  ... 외 {len(results['archive_candidates']) - 10}개")

def main():
    parser = argparse.ArgumentParser(description='Organize project folders')
    parser.add_argument('project_path', help='Path to project directory')
    parser.add_argument('--dry-run', action='store_true', help='Preview without executing')
    parser.add_argument('--create-archive', action='store_true', help='Create date-stamped archive folder')
    parser.add_argument('--output', help='Save analysis to JSON file')

    args = parser.parse_args()

    print(f"🔍 프로젝트 분석 중: {args.project_path}")

    # Analyze
    results = analyze_project_structure(args.project_path, args.dry_run)
    print_analysis_report(results)

    # Save analysis if requested
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"\n💾 분석 결과 저장: {args.output}")

    # Ask for confirmation if not dry-run
    if not args.dry_run:
        print("\n" + "="*60)
        response = input("재구성을 진행하시겠습니까? (y/n): ")
        if response.lower() != 'y':
            print("❌ 취소됨")
            return 1

    # Create missing folders
    if results['missing_folders']:
        print("\n📁 폴더 생성 중...")
        create_missing_folders(args.project_path, results['missing_folders'], args.dry_run)

    # Move files
    if results['files_to_move']:
        print("\n🔄 파일 재배치 중...")
        move_files(args.project_path, results['files_to_move'], args.create_archive, args.dry_run)

    # Move archive candidates
    if results['archive_candidates'] and args.create_archive:
        print("\n📦 아카이브 이동 중...")
        move_files(args.project_path, results['archive_candidates'], True, args.dry_run)

    # Suggest .gitignore updates
    gitignore_suggestions = suggest_gitignore_updates(args.project_path)
    if gitignore_suggestions:
        print("\n📝 .gitignore 권장 추가 항목:")
        for suggestion in gitignore_suggestions:
            print(f"  • {suggestion}")

    print("\n✅ 완료!")
    return 0

if __name__ == '__main__':
    exit(main())
