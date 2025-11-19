#!/usr/bin/env python3
"""
Find unused files in a project directory.

Identifies temporary files, build artifacts, IDE files, logs, and duplicates.
"""

import os
import json
import argparse
from pathlib import Path
from collections import defaultdict

# File patterns to identify as unused
PATTERNS = {
    'temporary': [
        '*.tmp', '*.bak', '*.swp', '*.swo', '*~',
        '*.orig', '*.rej', '*.diff', '*.patch'
    ],
    'build_artifacts': [
        '*.pyc', '__pycache__', '*.pyo', '*.pyd',
        'node_modules', 'dist', 'build', '.next',
        '*.egg-info', '.pytest_cache', '.tox',
        'target', 'out', 'bin', 'obj'
    ],
    'ide_files': [
        '.DS_Store', 'Thumbs.db', 'desktop.ini',
        '*.swp', '.vscode', '.idea', '*.sublime-*'
    ],
    'logs': [
        '*.log', '*.log.*', 'logs'
    ],
    'duplicates': [
        '*.copy', '*.old', '*.backup', '*_old.*',
        '*_backup.*', '* - Copy.*', '* (2).*'
    ]
}

def should_ignore(path, ignore_patterns=['.git', '.venv', 'venv', 'env']):
    """Check if path should be ignored."""
    parts = Path(path).parts
    return any(ignore in parts for ignore in ignore_patterns)

def matches_pattern(filename, patterns):
    """Check if filename matches any pattern."""
    from fnmatch import fnmatch
    return any(fnmatch(filename, pattern) for pattern in patterns)

def find_unused_files(project_path, dry_run=False):
    """Find unused files in project directory."""
    project_path = Path(project_path).resolve()

    results = defaultdict(list)
    stats = {
        'total_scanned': 0,
        'total_found': 0,
        'total_size_bytes': 0
    }

    print(f"🔍 Scanning project: {project_path}")

    for root, dirs, files in os.walk(project_path):
        # Remove ignored directories from dirs to prevent walking into them
        dirs[:] = [d for d in dirs if not should_ignore(os.path.join(root, d))]

        for filename in files:
            full_path = os.path.join(root, filename)
            relative_path = os.path.relpath(full_path, project_path)

            if should_ignore(full_path):
                continue

            stats['total_scanned'] += 1

            # Check each category
            for category, patterns in PATTERNS.items():
                if matches_pattern(filename, patterns):
                    file_size = os.path.getsize(full_path)

                    results[category].append({
                        'path': relative_path,
                        'size_bytes': file_size,
                        'size_human': format_size(file_size)
                    })

                    stats['total_found'] += 1
                    stats['total_size_bytes'] += file_size
                    break  # Only count file once

    stats['total_size_human'] = format_size(stats['total_size_bytes'])

    return dict(results), stats

def format_size(bytes_size):
    """Format bytes to human readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.1f} TB"

def print_results(results, stats):
    """Print results in a user-friendly format."""
    print("\n" + "="*60)
    print(f"📊 스캔 결과")
    print("="*60)
    print(f"총 스캔: {stats['total_scanned']} 파일")
    print(f"발견: {stats['total_found']} 파일 ({stats['total_size_human']})")
    print()

    if stats['total_found'] == 0:
        print("✅ 삭제할 파일이 없습니다!")
        return

    for category, files in results.items():
        if files:
            total_size = sum(f['size_bytes'] for f in files)
            print(f"\n📁 {category.upper()} ({len(files)} 파일, {format_size(total_size)})")
            print("-" * 60)

            # Show top 10 files
            for file_info in files[:10]:
                print(f"  • {file_info['path']} ({file_info['size_human']})")

            if len(files) > 10:
                print(f"  ... and {len(files) - 10} more")

def main():
    parser = argparse.ArgumentParser(description='Find unused files in project')
    parser.add_argument('project_path', help='Path to project directory')
    parser.add_argument('--dry-run', action='store_true', help='Preview without executing')
    parser.add_argument('--output', help='Save results to JSON file')
    parser.add_argument('--category', help='Only scan specific category')

    args = parser.parse_args()

    # Filter patterns if category specified
    global PATTERNS
    if args.category:
        if args.category not in PATTERNS:
            print(f"❌ Unknown category: {args.category}")
            print(f"Available: {', '.join(PATTERNS.keys())}")
            return 1
        PATTERNS = {args.category: PATTERNS[args.category]}

    results, stats = find_unused_files(args.project_path, args.dry_run)
    print_results(results, stats)

    # Save to JSON if requested
    if args.output:
        output_data = {
            'results': results,
            'stats': stats
        }
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
        print(f"\n💾 Results saved to: {args.output}")

    return 0

if __name__ == '__main__':
    exit(main())
