"""
DB 마이그레이션: Human-in-the-loop 검토 컬럼 추가

검토 시스템을 위한 컬럼을 documents 테이블에 추가합니다.
"""

import os
import sys

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client


def run_migration(db_name: str = None):
    """검토 컬럼 추가 마이그레이션 실행"""

    print("=" * 80, file=sys.stderr)
    print("🔧 DB 마이그레이션: Human-in-the-loop 검토 컬럼 추가", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # SQL 파일 읽기
    migrations_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'migrations')
    sql_file = os.path.join(migrations_dir, 'add_review_columns.sql')

    if not os.path.exists(sql_file):
        print(f"\n❌ SQL 파일을 찾을 수 없습니다: {sql_file}", file=sys.stderr)
        return False

    with open(sql_file, 'r', encoding='utf-8') as f:
        sql = f.read()

    print(f"\n📄 SQL 파일: {sql_file}", file=sys.stderr)
    print(f"📏 SQL 길이: {len(sql)} 바이트\n", file=sys.stderr)

    # DB 클라이언트 가져오기
    try:
        client = get_client(db_name)
        print(f"✓ DB 연결 성공: {client.supabase_url}\n", file=sys.stderr)
    except Exception as e:
        print(f"❌ DB 연결 실패: {e}", file=sys.stderr)
        return False

    # SQL 실행 (각 명령어를 개별 실행)
    print("🚀 마이그레이션 실행 중...\n", file=sys.stderr)

    # SQL을 세미콜론으로 분리하여 개별 실행
    statements = [s.strip() for s in sql.split(';') if s.strip() and not s.strip().startswith('--')]

    success_count = 0
    error_count = 0

    for i, statement in enumerate(statements, 1):
        # 주석 제거
        lines = [line for line in statement.split('\n') if not line.strip().startswith('--')]
        clean_statement = '\n'.join(lines).strip()

        if not clean_statement:
            continue

        try:
            # Supabase는 직접 SQL 실행을 지원하지 않으므로
            # PostgreSQL REST API를 통해 실행
            result = client.rpc('exec_sql', {'query': clean_statement}).execute()

            # 명령어 유형 추출
            cmd_type = clean_statement.split()[0].upper()
            print(f"  ✓ [{i}/{len(statements)}] {cmd_type} 실행 성공", file=sys.stderr)
            success_count += 1

        except Exception as e:
            # ALTER TABLE ADD COLUMN IF NOT EXISTS는 이미 존재하면 에러가 아님
            if "already exists" in str(e).lower() or "duplicate" in str(e).lower():
                print(f"  ⚠ [{i}/{len(statements)}] 이미 존재함 (건너뜀)", file=sys.stderr)
                success_count += 1
            else:
                print(f"  ❌ [{i}/{len(statements)}] 실행 실패: {e}", file=sys.stderr)
                error_count += 1

    print("\n" + "=" * 80, file=sys.stderr)

    if error_count == 0:
        print("✅ 마이그레이션 완료!", file=sys.stderr)
        print(f"  - 성공: {success_count}개 명령", file=sys.stderr)
        print(f"  - 실패: {error_count}개 명령", file=sys.stderr)
        print("\n📋 추가된 컬럼:", file=sys.stderr)
        print("  - needs_review: 검토 필요 여부", file=sys.stderr)
        print("  - review_reason: 검토 이유", file=sys.stderr)
        print("  - classification_confidence: 분류 신뢰도", file=sys.stderr)
        print("  - classification_method: 분류 방법", file=sys.stderr)
        print("  - reviewed_at: 검토 완료 시각", file=sys.stderr)
        print("  - reviewed_by: 검토자", file=sys.stderr)
        print("=" * 80, file=sys.stderr)
        return True
    else:
        print("⚠️  일부 명령 실패", file=sys.stderr)
        print(f"  - 성공: {success_count}개 명령", file=sys.stderr)
        print(f"  - 실패: {error_count}개 명령", file=sys.stderr)
        print("\n💡 Supabase Dashboard에서 수동으로 SQL을 실행하세요:", file=sys.stderr)
        print(f"   {sql_file}", file=sys.stderr)
        print("=" * 80, file=sys.stderr)
        return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Human-in-the-loop 검토 컬럼 추가")
    parser.add_argument("--db-name", help="Database name")

    args = parser.parse_args()

    success = run_migration(args.db_name)
    sys.exit(0 if success else 1)
