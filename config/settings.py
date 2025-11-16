"""
다중 Supabase 데이터베이스 설정 관리

특징:
- Pydantic v2 기반 타입 검증 및 직렬화
- 환경변수, .env 파일, 설정 파일 지원
- 개인용/회사용/조직별 DB 자동 감지
- 하위 호환성 유지 (단일 DB도 지원)
- 상세한 에러 메시지와 검증
"""

from __future__ import annotations

import os
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any, Literal
from enum import Enum
from functools import lru_cache

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    ValidationError,
    ConfigDict,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv


class DatabaseTypeEnum(str, Enum):
    """데이터베이스 타입 정의"""
    DEFAULT = "default"
    PERSONAL = "personal"
    COMPANY = "company"
    ORGANIZATION = "organization"
    CUSTOM = "custom"


class SupabaseCredentials(BaseModel):
    """Supabase 자격증명"""
    model_config = ConfigDict(str_strip_whitespace=True)

    url: str = Field(
        ...,
        min_length=1,
        pattern=r"^https://[a-z0-9-]+\.supabase\.co$",
        description="Supabase 프로젝트 URL"
    )
    key: str = Field(
        ...,
        min_length=1,
        description="Supabase Service Role Key (anon key 아님)"
    )

    def __repr__(self) -> str:
        """민감한 정보 마스킹"""
        masked_key = f"{self.key[:4]}...{self.key[-4:]}"
        return f"SupabaseCredentials(url={self.url}, key={masked_key})"

    def validate_key_format(self) -> bool:
        """
        API 키 형식 검증 (고급)

        Returns:
            True if key looks like a valid Supabase Service Role Key
        """
        # Service Role Key는 보통 길이가 150+ 문자
        # Anon Key는 보통 길이가 100 미만
        if len(self.key) < 100:
            return False
        return True


class DatabaseConfig(BaseModel):
    """개별 데이터베이스 설정"""
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(
        ...,
        min_length=1,
        pattern=r"^[a-z0-9_-]+$",
        description="데이터베이스 식별자 (소문자, 숫자, 하이픈, 언더스코어만)"
    )
    db_type: DatabaseTypeEnum = Field(
        default=DatabaseTypeEnum.CUSTOM,
        description="데이터베이스 타입"
    )
    credentials: SupabaseCredentials = Field(
        ...,
        description="Supabase 자격증명"
    )
    enabled: bool = Field(
        default=True,
        description="이 데이터베이스 사용 여부"
    )
    is_default: bool = Field(
        default=False,
        description="기본 데이터베이스 (명시하지 않을 때 사용)"
    )
    description: Optional[str] = Field(
        default=None,
        description="데이터베이스 설명 (메모용)"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """예약된 이름 검증"""
        reserved = {"__default__", "__system__"}
        if v in reserved:
            raise ValueError(f"예약된 이름입니다: {v}")
        return v

    def __repr__(self) -> str:
        """데이터베이스 설정 요약"""
        return (
            f"DatabaseConfig("
            f"name={self.name}, "
            f"type={self.db_type.value}, "
            f"enabled={self.enabled}, "
            f"is_default={self.is_default}"
            f")"
        )


class EmbeddingConfig(BaseModel):
    """임베딩 설정"""
    model_config = ConfigDict(str_strip_whitespace=True)

    type: Literal["openai", "local"] = Field(
        default="openai",
        description="임베딩 타입"
    )
    openai_api_key: Optional[str] = Field(
        default=None,
        description="OpenAI API 키 (type=openai일 때 필수)"
    )
    openai_model: str = Field(
        default="text-embedding-3-small",
        description="OpenAI 임베딩 모델"
    )
    local_model: str = Field(
        default="intfloat/multilingual-e5-large",
        description="로컬 임베딩 모델"
    )
    device: Literal["cpu", "cuda"] = Field(
        default="cpu",
        description="로컬 모델 실행 장치"
    )
    auto_detect_language: bool = Field(
        default=True,
        description="자동 언어 감지"
    )

    @field_validator("openai_api_key")
    @classmethod
    def validate_openai_key(cls, v: Optional[str], info) -> Optional[str]:
        """OpenAI 키 검증"""
        if info.data.get("type") == "openai" and not v:
            raise ValueError("type=openai일 때 openai_api_key는 필수입니다")
        return v


class SearchConfig(BaseModel):
    """검색 설정"""
    limit: int = Field(
        default=10,
        ge=1,
        le=1000,
        description="기본 검색 결과 수"
    )
    keyword_weight: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="키워드 검색 가중치"
    )
    vector_weight: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="벡터 검색 가중치"
    )

    @field_validator("keyword_weight", "vector_weight")
    @classmethod
    def validate_weights_sum(cls, v: float, info) -> float:
        """가중치 합 검증 (전체가 1.0이어야 함)"""
        values = info.data
        keyword = values.get("keyword_weight", 0)
        vector = values.get("vector_weight", 0)

        # v는 현재 검증 중인 필드값
        total = (keyword if info.field_name == "vector_weight" else v) + \
                (vector if info.field_name == "keyword_weight" else v)

        tolerance = 0.01  # 부동소수점 오차 허용
        if abs(total - 1.0) > tolerance:
            raise ValueError(
                f"keyword_weight + vector_weight = {total:.2f} "
                f"(1.0 이어야 합니다)"
            )
        return v


class OrganizationMapping(BaseModel):
    """조직별 DB 매핑"""
    model_config = ConfigDict(str_strip_whitespace=True)

    org_name: str = Field(
        ...,
        min_length=1,
        description="조직 이름"
    )
    database_name: str = Field(
        ...,
        min_length=1,
        description="매핑될 데이터베이스 이름"
    )
    priority: int = Field(
        default=0,
        ge=0,
        description="매칭 우선순위 (높을수록 먼저 매칭)"
    )


class MultiDatabaseSettings(BaseSettings):
    """
    다중 Supabase 데이터베이스 설정

    설정 로드 순서:
    1. 환경변수 (SUPABASE_* 등)
    2. .env 파일
    3. settings.json / settings.yaml
    4. 기본값
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # 알려지지 않은 환경변수 무시
    )

    # 데이터베이스 설정
    databases: Dict[str, DatabaseConfig] = Field(
        default_factory=dict,
        description="데이터베이스 설정 맵"
    )

    # 임베딩 설정
    embedding: EmbeddingConfig = Field(
        default_factory=EmbeddingConfig,
        description="임베딩 설정"
    )

    # 검색 설정
    search: SearchConfig = Field(
        default_factory=SearchConfig,
        description="검색 설정"
    )

    # 조직 매핑 (선택사항)
    organizations: List[OrganizationMapping] = Field(
        default_factory=list,
        description="조직별 DB 매핑"
    )

    # 로깅 설정
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="로그 레벨"
    )

    # 보안 설정
    validate_credentials: bool = Field(
        default=True,
        description="초기화 시 자격증명 검증"
    )

    warn_on_anon_key: bool = Field(
        default=True,
        description="Anon Key 사용 시 경고"
    )

    @field_validator("databases")
    @classmethod
    def validate_databases(cls, v: Dict[str, DatabaseConfig]) -> Dict[str, DatabaseConfig]:
        """데이터베이스 검증"""
        if not v:
            raise ValueError("최소 1개 이상의 데이터베이스가 필요합니다")

        # 기본 DB 검증
        default_count = sum(1 for db in v.values() if db.is_default)
        if default_count > 1:
            raise ValueError("기본 DB는 최대 1개만 설정 가능합니다")

        # 활성화된 DB가 최소 1개는 있어야 함
        enabled_count = sum(1 for db in v.values() if db.enabled)
        if enabled_count == 0:
            raise ValueError("활성화된 데이터베이스가 최소 1개는 있어야 합니다")

        return v

    @field_validator("organizations")
    @classmethod
    def validate_organizations(
        cls, v: List[OrganizationMapping], info
    ) -> List[OrganizationMapping]:
        """조직 매핑 검증"""
        databases = info.data.get("databases", {})

        for org in v:
            if org.database_name not in databases:
                raise ValueError(
                    f"조직 '{org.org_name}'가 매핑하는 데이터베이스 "
                    f"'{org.database_name}'이 존재하지 않습니다"
                )

        # 우선순위로 정렬
        return sorted(v, key=lambda x: x.priority, reverse=True)

    def get_default_database(self) -> Optional[DatabaseConfig]:
        """기본 데이터베이스 반환"""
        for db in self.databases.values():
            if db.is_default and db.enabled:
                return db

        # 명시적으로 설정되지 않은 경우, 첫 번째 활성 DB를 기본값으로
        for db in self.databases.values():
            if db.enabled:
                return db

        return None

    def get_database(self, name: str) -> Optional[DatabaseConfig]:
        """이름으로 데이터베이스 조회"""
        db = self.databases.get(name)
        if db and db.enabled:
            return db
        return None

    def get_database_for_org(self, org_name: str) -> Optional[DatabaseConfig]:
        """조직 이름으로 매핑된 데이터베이스 조회"""
        for org in self.organizations:
            if org.org_name.lower() == org_name.lower():
                return self.get_database(org.database_name)
        return None

    def list_databases(self, enabled_only: bool = True) -> List[str]:
        """데이터베이스 목록"""
        return [
            name for name, db in self.databases.items()
            if not enabled_only or db.enabled
        ]

    def list_organizations(self) -> List[str]:
        """조직 목록"""
        return [org.org_name for org in self.organizations]

    def to_dict(self, exclude_secrets: bool = True) -> Dict[str, Any]:
        """설정을 딕셔너리로 변환"""
        data = self.model_dump()

        if exclude_secrets:
            # API 키 마스킹
            for db in data.get("databases", {}).values():
                if "credentials" in db and "key" in db["credentials"]:
                    key = db["credentials"]["key"]
                    db["credentials"]["key"] = f"{key[:4]}...{key[-4:]}"

            if data.get("embedding", {}).get("openai_api_key"):
                key = data["embedding"]["openai_api_key"]
                data["embedding"]["openai_api_key"] = f"{key[:4]}...{key[-4:]}"

        return data

    def validate_all_credentials(self) -> Dict[str, bool]:
        """모든 데이터베이스 자격증명 검증"""
        results = {}
        for name, db in self.databases.items():
            if db.enabled:
                # Service Role Key인지 확인
                is_valid = db.credentials.validate_key_format()
                results[name] = is_valid

                if self.warn_on_anon_key and not is_valid:
                    print(
                        f"경고: '{name}' 데이터베이스가 "
                        f"Anon Key를 사용 중입니다. "
                        f"Service Role Key로 변경하세요.",
                        file=sys.stderr
                    )

        return results

    def __repr__(self) -> str:
        """설정 요약"""
        db_list = ", ".join(
            f"{name}({'default' if db.is_default else 'extra'})"
            for name, db in self.databases.items()
        )
        return f"MultiDatabaseSettings(databases=[{db_list}])"


class SettingsLoader:
    """설정 파일 로더"""

    @staticmethod
    def from_env(env_path: Optional[str] = None) -> MultiDatabaseSettings:
        """
        환경변수에서 설정 로드

        Args:
            env_path: .env 파일 경로 (지정하지 않으면 자동 탐색)

        Returns:
            MultiDatabaseSettings 인스턴스
        """
        # .env 파일 로드
        if env_path:
            load_dotenv(env_path, override=True)
        else:
            # 기본 위치에서 자동 탐색
            for path in [
                Path(".env"),
                Path("config/.env"),
                Path("./.env.local"),
            ]:
                if path.exists():
                    load_dotenv(str(path), override=True)
                    break

        return SettingsLoader._load_from_env_vars()

    @staticmethod
    def from_json(path: str) -> MultiDatabaseSettings:
        """
        JSON 파일에서 설정 로드

        Args:
            path: JSON 파일 경로

        Returns:
            MultiDatabaseSettings 인스턴스
        """
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return MultiDatabaseSettings(**data)

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> MultiDatabaseSettings:
        """딕셔너리에서 설정 생성"""
        return MultiDatabaseSettings(**data)

    @staticmethod
    def _load_from_env_vars() -> MultiDatabaseSettings:
        """
        환경변수에서 설정 생성

        지원되는 포맷:

        Option A (권장): 환경변수
        - SUPABASE_URL / SUPABASE_KEY (기본 DB, 호환성)
        - SUPABASE_DATABASES=personal,company
        - SUPABASE_PERSONAL_URL / SUPABASE_PERSONAL_KEY
        - SUPABASE_COMPANY_URL / SUPABASE_COMPANY_KEY

        Option B: 조직 매핑
        - ORG_MAPPING=ABC회사:company,개인:personal
        """
        databases: Dict[str, DatabaseConfig] = {}

        # 1. 기본 DB 설정 (호환성)
        default_url = os.getenv("SUPABASE_URL")
        default_key = os.getenv("SUPABASE_KEY")

        if default_url and default_key:
            try:
                databases["default"] = DatabaseConfig(
                    name="default",
                    db_type=DatabaseTypeEnum.DEFAULT,
                    credentials=SupabaseCredentials(url=default_url, key=default_key),
                    is_default=True,
                    description="기본 데이터베이스"
                )
            except ValidationError as e:
                raise ValueError(
                    f"기본 데이터베이스 설정 오류: {e}"
                )

        # 2. 추가 데이터베이스 설정
        databases_str = os.getenv("SUPABASE_DATABASES", "")
        if databases_str:
            db_names = [name.strip() for name in databases_str.split(",") if name.strip()]

            for db_name in db_names:
                url_key = f"SUPABASE_{db_name.upper()}_URL"
                key_key = f"SUPABASE_{db_name.upper()}_KEY"

                url = os.getenv(url_key)
                key = os.getenv(key_key)

                if not url or not key:
                    raise ValueError(
                        f"데이터베이스 '{db_name}'의 설정이 불완전합니다. "
                        f"필요: {url_key}, {key_key}"
                    )

                try:
                    # 타입 자동 판별
                    db_type = DatabaseTypeEnum.CUSTOM
                    if db_name.lower() == "personal":
                        db_type = DatabaseTypeEnum.PERSONAL
                    elif db_name.lower() == "company":
                        db_type = DatabaseTypeEnum.COMPANY

                    databases[db_name] = DatabaseConfig(
                        name=db_name,
                        db_type=db_type,
                        credentials=SupabaseCredentials(url=url, key=key),
                        is_default=False,
                    )
                except ValidationError as e:
                    raise ValueError(
                        f"데이터베이스 '{db_name}' 설정 오류: {e}"
                    )

        # 기본 DB가 없으면 에러
        if not databases:
            raise ValueError(
                "최소 1개의 데이터베이스 설정이 필요합니다. "
                "SUPABASE_URL과 SUPABASE_KEY를 설정하세요."
            )

        # 3. 임베딩 설정
        embedding = EmbeddingConfig(
            type=os.getenv("EMBEDDING_TYPE", "openai"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
            auto_detect_language=os.getenv("AUTO_DETECT_LANGUAGE", "true").lower() == "true",
        )

        # 4. 검색 설정
        search = SearchConfig(
            limit=int(os.getenv("SEARCH_LIMIT", "10")),
            keyword_weight=float(os.getenv("KEYWORD_WEIGHT", "0.3")),
            vector_weight=float(os.getenv("VECTOR_WEIGHT", "0.7")),
        )

        # 5. 조직 매핑 (선택사항)
        organizations: List[OrganizationMapping] = []
        org_mapping_str = os.getenv("ORG_MAPPING", "")
        if org_mapping_str:
            for mapping in org_mapping_str.split(","):
                try:
                    org_name, db_name = mapping.split(":")
                    organizations.append(
                        OrganizationMapping(
                            org_name=org_name.strip(),
                            database_name=db_name.strip(),
                        )
                    )
                except ValueError:
                    raise ValueError(
                        f"ORG_MAPPING 형식이 잘못되었습니다: {mapping}. "
                        f"올바른 형식: 'ORG_NAME:database_name'"
                    )

        return MultiDatabaseSettings(
            databases=databases,
            embedding=embedding,
            search=search,
            organizations=organizations,
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


@lru_cache(maxsize=1)
def get_settings(env_path: Optional[str] = None) -> MultiDatabaseSettings:
    """
    설정 싱글톤 반환

    Args:
        env_path: .env 파일 경로

    Returns:
        MultiDatabaseSettings 인스턴스
    """
    return SettingsLoader.from_env(env_path)


# 사용 예
if __name__ == "__main__":
    try:
        # 환경변수에서 설정 로드
        settings = get_settings()

        print("설정 로드 성공!")
        print(f"활성 DB: {settings.list_databases()}")
        print(f"기본 DB: {settings.get_default_database()}")
        print()
        print("설정 요약:")
        print(json.dumps(settings.to_dict(), indent=2, ensure_ascii=False))

    except ValidationError as e:
        print(f"설정 검증 오류: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"설정 로드 오류: {e}", file=sys.stderr)
        sys.exit(1)
