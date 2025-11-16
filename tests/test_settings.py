"""
다중 Supabase 데이터베이스 설정 테스트

테스트 커버리지:
- 설정 로드 및 검증
- 하위 호환성
- 데이터베이스 조회
- 조직 매핑
- 에러 처리
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, Any

import pytest
from pydantic import ValidationError

# 테스트를 위해 경로 추가
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import (
    MultiDatabaseSettings,
    DatabaseConfig,
    SupabaseCredentials,
    EmbeddingConfig,
    SearchConfig,
    OrganizationMapping,
    DatabaseTypeEnum,
    SettingsLoader,
)


class TestSupabaseCredentials:
    """SupabaseCredentials 테스트"""

    def test_valid_credentials(self):
        """유효한 자격증명 검증"""
        creds = SupabaseCredentials(
            url="https://example.supabase.co",
            key="test-key-123"
        )
        assert creds.url == "https://example.supabase.co"
        assert creds.key == "test-key-123"

    def test_invalid_url_format(self):
        """잘못된 URL 형식 거부"""
        with pytest.raises(ValidationError):
            SupabaseCredentials(
                url="https://example.com",  # supabase.co 아님
                key="test-key"
            )

    def test_empty_url(self):
        """빈 URL 거부"""
        with pytest.raises(ValidationError):
            SupabaseCredentials(url="", key="test-key")

    def test_empty_key(self):
        """빈 키 거부"""
        with pytest.raises(ValidationError):
            SupabaseCredentials(url="https://test.supabase.co", key="")

    def test_validate_key_format(self):
        """Service Role Key 형식 검증"""
        # Service Role Key (길이 150+)
        service_key = "a" * 150
        creds = SupabaseCredentials(
            url="https://test.supabase.co",
            key=service_key
        )
        assert creds.validate_key_format() is True

        # Anon Key (길이 100 미만)
        anon_key = "a" * 50
        creds = SupabaseCredentials(
            url="https://test.supabase.co",
            key=anon_key
        )
        assert creds.validate_key_format() is False

    def test_credentials_repr(self):
        """자격증명 문자열 표현 (민감한 정보 마스킹)"""
        creds = SupabaseCredentials(
            url="https://example.supabase.co",
            key="a" * 150
        )
        repr_str = repr(creds)
        assert "..." in repr_str
        assert repr_str.count("a") <= 8  # 처음 4글자, 마지막 4글자만


class TestDatabaseConfig:
    """DatabaseConfig 테스트"""

    def test_valid_database_config(self):
        """유효한 데이터베이스 설정"""
        config = DatabaseConfig(
            name="test-db",
            db_type=DatabaseTypeEnum.CUSTOM,
            credentials=SupabaseCredentials(
                url="https://test.supabase.co",
                key="test-key-123"
            )
        )
        assert config.name == "test-db"
        assert config.enabled is True
        assert config.is_default is False

    def test_invalid_db_name(self):
        """유효하지 않은 DB 이름 거부"""
        with pytest.raises(ValidationError):
            DatabaseConfig(
                name="Test-DB",  # 대문자 아님
                credentials=SupabaseCredentials(
                    url="https://test.supabase.co",
                    key="test-key"
                )
            )

    def test_reserved_db_names(self):
        """예약된 이름 거부"""
        with pytest.raises(ValidationError):
            DatabaseConfig(
                name="__default__",
                credentials=SupabaseCredentials(
                    url="https://test.supabase.co",
                    key="test-key"
                )
            )

    def test_db_type_detection(self):
        """DB 타입 자동 감지"""
        configs = [
            (DatabaseTypeEnum.PERSONAL, "개인용"),
            (DatabaseTypeEnum.COMPANY, "회사용"),
            (DatabaseTypeEnum.CUSTOM, "커스텀"),
        ]

        for db_type, desc in configs:
            config = DatabaseConfig(
                name="test",
                db_type=db_type,
                description=desc,
                credentials=SupabaseCredentials(
                    url="https://test.supabase.co",
                    key="test-key"
                )
            )
            assert config.db_type == db_type


class TestEmbeddingConfig:
    """EmbeddingConfig 테스트"""

    def test_openai_embedding_config(self):
        """OpenAI 임베딩 설정"""
        config = EmbeddingConfig(
            type="openai",
            openai_api_key="sk-test-key"
        )
        assert config.type == "openai"
        assert config.openai_api_key == "sk-test-key"
        assert config.openai_model == "text-embedding-3-small"

    def test_openai_missing_api_key(self):
        """OpenAI 임베딩 시 API 키 필수"""
        with pytest.raises(ValidationError):
            EmbeddingConfig(
                type="openai",
                openai_api_key=None
            )

    def test_local_embedding_config(self):
        """로컬 임베딩 설정"""
        config = EmbeddingConfig(
            type="local",
            local_model="intfloat/multilingual-e5-large",
            device="cpu"
        )
        assert config.type == "local"
        assert config.device == "cpu"

    def test_auto_detect_language(self):
        """자동 언어 감지 설정"""
        config = EmbeddingConfig(
            type="openai",
            openai_api_key="sk-test",
            auto_detect_language=True
        )
        assert config.auto_detect_language is True


class TestSearchConfig:
    """SearchConfig 테스트"""

    def test_valid_search_config(self):
        """유효한 검색 설정"""
        config = SearchConfig(
            limit=10,
            keyword_weight=0.3,
            vector_weight=0.7
        )
        assert config.limit == 10

    def test_invalid_weight_sum(self):
        """가중치 합이 1.0이 아님"""
        with pytest.raises(ValidationError):
            SearchConfig(
                keyword_weight=0.4,
                vector_weight=0.7  # 합이 1.1
            )

    def test_limit_bounds(self):
        """검색 결과 제한 범위"""
        with pytest.raises(ValidationError):
            SearchConfig(limit=0)  # 최소 1

        with pytest.raises(ValidationError):
            SearchConfig(limit=1001)  # 최대 1000


class TestOrganizationMapping:
    """OrganizationMapping 테스트"""

    def test_valid_organization_mapping(self):
        """유효한 조직 매핑"""
        mapping = OrganizationMapping(
            org_name="ABC회사",
            database_name="company"
        )
        assert mapping.org_name == "ABC회사"
        assert mapping.database_name == "company"
        assert mapping.priority == 0

    def test_org_with_priority(self):
        """우선순위가 있는 조직 매핑"""
        mapping = OrganizationMapping(
            org_name="개인",
            database_name="personal",
            priority=10
        )
        assert mapping.priority == 10


class TestMultiDatabaseSettings:
    """MultiDatabaseSettings 통합 테스트"""

    def create_test_settings(
        self, db_count: int = 1, add_personal: bool = False
    ) -> MultiDatabaseSettings:
        """테스트용 설정 생성"""
        databases = {
            "default": DatabaseConfig(
                name="default",
                db_type=DatabaseTypeEnum.DEFAULT,
                credentials=SupabaseCredentials(
                    url="https://default.supabase.co",
                    key="a" * 150
                ),
                is_default=True
            )
        }

        if add_personal:
            databases["personal"] = DatabaseConfig(
                name="personal",
                db_type=DatabaseTypeEnum.PERSONAL,
                credentials=SupabaseCredentials(
                    url="https://personal.supabase.co",
                    key="a" * 150
                )
            )

        return MultiDatabaseSettings(databases=databases)

    def test_single_database_settings(self):
        """단일 데이터베이스 설정 (호환성)"""
        settings = self.create_test_settings()

        assert settings.databases["default"].is_default is True
        assert settings.get_default_database() is not None
        assert settings.list_databases() == ["default"]

    def test_multiple_databases_settings(self):
        """다중 데이터베이스 설정"""
        settings = self.create_test_settings(add_personal=True)

        assert len(settings.databases) == 2
        assert "default" in settings.databases
        assert "personal" in settings.databases

    def test_get_database(self):
        """DB 이름으로 조회"""
        settings = self.create_test_settings(add_personal=True)

        default_db = settings.get_database("default")
        assert default_db is not None
        assert default_db.name == "default"

        personal_db = settings.get_database("personal")
        assert personal_db is not None
        assert personal_db.name == "personal"

    def test_get_nonexistent_database(self):
        """존재하지 않는 DB 조회"""
        settings = self.create_test_settings()
        assert settings.get_database("nonexistent") is None

    def test_list_databases(self):
        """DB 목록 조회"""
        settings = self.create_test_settings(add_personal=True)
        db_list = settings.list_databases()

        assert "default" in db_list
        assert "personal" in db_list

    def test_no_databases_error(self):
        """DB 없이 설정 불가능"""
        with pytest.raises(ValidationError):
            MultiDatabaseSettings(databases={})

    def test_multiple_default_databases_error(self):
        """다중 기본 DB 불가능"""
        with pytest.raises(ValidationError):
            MultiDatabaseSettings(
                databases={
                    "db1": DatabaseConfig(
                        name="db1",
                        is_default=True,
                        credentials=SupabaseCredentials(
                            url="https://db1.supabase.co",
                            key="a" * 150
                        )
                    ),
                    "db2": DatabaseConfig(
                        name="db2",
                        is_default=True,  # 또 다른 기본 DB
                        credentials=SupabaseCredentials(
                            url="https://db2.supabase.co",
                            key="a" * 150
                        )
                    )
                }
            )

    def test_all_disabled_databases_error(self):
        """모든 DB가 비활성화된 경우"""
        with pytest.raises(ValidationError):
            MultiDatabaseSettings(
                databases={
                    "db1": DatabaseConfig(
                        name="db1",
                        enabled=False,  # 비활성화
                        credentials=SupabaseCredentials(
                            url="https://db1.supabase.co",
                            key="a" * 150
                        )
                    )
                }
            )

    def test_organization_mapping(self):
        """조직 매핑"""
        settings = self.create_test_settings(add_personal=True)
        settings.organizations = [
            OrganizationMapping(
                org_name="ABC회사",
                database_name="default"
            ),
            OrganizationMapping(
                org_name="개인",
                database_name="personal"
            )
        ]

        # 유효한 매핑
        assert settings.get_database_for_org("ABC회사") is not None
        assert settings.get_database_for_org("개인") is not None

    def test_invalid_organization_mapping(self):
        """존재하지 않는 DB로의 조직 매핑"""
        with pytest.raises(ValidationError):
            MultiDatabaseSettings(
                databases={
                    "default": DatabaseConfig(
                        name="default",
                        is_default=True,
                        credentials=SupabaseCredentials(
                            url="https://default.supabase.co",
                            key="a" * 150
                        )
                    )
                },
                organizations=[
                    OrganizationMapping(
                        org_name="Test",
                        database_name="nonexistent"  # 존재하지 않음
                    )
                ]
            )

    def test_validate_credentials(self):
        """자격증명 검증"""
        settings = self.create_test_settings(add_personal=True)
        results = settings.validate_all_credentials()

        assert len(results) == 2
        assert results["default"] is True  # Service Key
        assert results["personal"] is True

    def test_settings_to_dict(self):
        """설정을 딕셔너리로 변환"""
        settings = self.create_test_settings(add_personal=True)
        data = settings.to_dict(exclude_secrets=False)

        assert "databases" in data
        assert "default" in data["databases"]
        assert "personal" in data["databases"]

    def test_settings_to_dict_exclude_secrets(self):
        """민감한 정보 마스킹"""
        settings = self.create_test_settings(add_personal=True)
        data = settings.to_dict(exclude_secrets=True)

        key = data["databases"]["default"]["credentials"]["key"]
        assert "..." in key
        assert len(key) < 150  # 마스킹됨


class TestSettingsLoader:
    """SettingsLoader 테스트"""

    def test_load_from_dict(self):
        """딕셔너리에서 설정 로드"""
        data = {
            "databases": {
                "default": {
                    "name": "default",
                    "db_type": "default",
                    "is_default": True,
                    "enabled": True,
                    "credentials": {
                        "url": "https://default.supabase.co",
                        "key": "a" * 150
                    }
                }
            }
        }

        settings = SettingsLoader.from_dict(data)
        assert settings.get_default_database() is not None

    def test_load_from_env_vars(self):
        """환경변수에서 설정 로드"""
        # 환경변수 설정
        os.environ["SUPABASE_URL"] = "https://test.supabase.co"
        os.environ["SUPABASE_KEY"] = "a" * 150

        try:
            settings = SettingsLoader._load_from_env_vars()
            assert settings.get_default_database() is not None
        finally:
            # 정리
            del os.environ["SUPABASE_URL"]
            del os.environ["SUPABASE_KEY"]

    def test_load_multiple_databases_from_env(self):
        """여러 DB를 환경변수에서 로드"""
        os.environ["SUPABASE_URL"] = "https://default.supabase.co"
        os.environ["SUPABASE_KEY"] = "a" * 150
        os.environ["SUPABASE_DATABASES"] = "personal,company"
        os.environ["SUPABASE_PERSONAL_URL"] = "https://personal.supabase.co"
        os.environ["SUPABASE_PERSONAL_KEY"] = "b" * 150
        os.environ["SUPABASE_COMPANY_URL"] = "https://company.supabase.co"
        os.environ["SUPABASE_COMPANY_KEY"] = "c" * 150

        try:
            settings = SettingsLoader._load_from_env_vars()
            assert len(settings.databases) == 3
            assert "personal" in settings.databases
            assert "company" in settings.databases
        finally:
            # 정리
            for key in [
                "SUPABASE_URL", "SUPABASE_KEY", "SUPABASE_DATABASES",
                "SUPABASE_PERSONAL_URL", "SUPABASE_PERSONAL_KEY",
                "SUPABASE_COMPANY_URL", "SUPABASE_COMPANY_KEY"
            ]:
                if key in os.environ:
                    del os.environ[key]

    def test_missing_required_env_vars(self):
        """필수 환경변수 누락"""
        # 모든 환경변수 제거
        for key in ["SUPABASE_URL", "SUPABASE_KEY"]:
            if key in os.environ:
                del os.environ[key]

        with pytest.raises(ValueError):
            SettingsLoader._load_from_env_vars()

    def test_incomplete_multi_db_env_vars(self):
        """다중 DB 설정이 불완전"""
        os.environ["SUPABASE_URL"] = "https://default.supabase.co"
        os.environ["SUPABASE_KEY"] = "a" * 150
        os.environ["SUPABASE_DATABASES"] = "personal"
        # SUPABASE_PERSONAL_URL, SUPABASE_PERSONAL_KEY 누락

        try:
            with pytest.raises(ValueError):
                SettingsLoader._load_from_env_vars()
        finally:
            for key in ["SUPABASE_URL", "SUPABASE_KEY", "SUPABASE_DATABASES"]:
                if key in os.environ:
                    del os.environ[key]


class TestBackwardCompatibility:
    """하위 호환성 테스트"""

    def test_single_db_works_like_before(self):
        """단일 DB는 기존과 동일하게 작동"""
        # 기존 방식: 환경변수에서 직접 읽음
        os.environ["SUPABASE_URL"] = "https://old.supabase.co"
        os.environ["SUPABASE_KEY"] = "a" * 150

        try:
            # 새로운 방식: 설정 로더 사용
            settings = SettingsLoader._load_from_env_vars()
            default_db = settings.get_default_database()

            # 결과는 같아야 함
            assert default_db.credentials.url == "https://old.supabase.co"
            assert default_db.credentials.key == "a" * 150

        finally:
            del os.environ["SUPABASE_URL"]
            del os.environ["SUPABASE_KEY"]

    def test_no_extra_env_vars_needed(self):
        """추가 DB를 설정하지 않으면 기존 환경변수만 필요"""
        os.environ["SUPABASE_URL"] = "https://test.supabase.co"
        os.environ["SUPABASE_KEY"] = "a" * 150
        # SUPABASE_DATABASES를 설정하지 않음

        try:
            settings = SettingsLoader._load_from_env_vars()
            # 기본 DB만 로드되어야 함
            assert len(settings.databases) == 1
            assert "default" in settings.databases

        finally:
            del os.environ["SUPABASE_URL"]
            del os.environ["SUPABASE_KEY"]


class TestEdgeCases:
    """엣지 케이스 테스트"""

    def test_db_name_with_underscore_and_hyphen(self):
        """언더스코어와 하이픰이 있는 DB 이름"""
        config = DatabaseConfig(
            name="my-db_name",
            credentials=SupabaseCredentials(
                url="https://test.supabase.co",
                key="a" * 150
            )
        )
        assert config.name == "my-db_name"

    def test_very_long_db_name(self):
        """매우 긴 DB 이름"""
        long_name = "a" * 256
        config = DatabaseConfig(
            name=long_name,
            credentials=SupabaseCredentials(
                url="https://test.supabase.co",
                key="a" * 150
            )
        )
        assert config.name == long_name

    def test_whitespace_trimming(self):
        """공백 자동 제거"""
        creds = SupabaseCredentials(
            url="  https://test.supabase.co  ",
            key="  test-key  "
        )
        assert creds.url == "https://test.supabase.co"
        assert creds.key == "test-key"

    def test_empty_organization_list(self):
        """비어있는 조직 목록"""
        settings = MultiDatabaseSettings(
            databases={
                "default": DatabaseConfig(
                    name="default",
                    is_default=True,
                    credentials=SupabaseCredentials(
                        url="https://test.supabase.co",
                        key="a" * 150
                    )
                )
            },
            organizations=[]  # 비어있음
        )
        assert len(settings.organizations) == 0
        assert settings.list_organizations() == []


if __name__ == "__main__":
    # pytest 실행
    pytest.main([__file__, "-v", "--tb=short"])
