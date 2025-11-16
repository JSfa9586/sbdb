"""
Save Document Script for Knowledge Manager
Saves documents to Supabase with automatic tagging and embedding
"""

import os
import sys
import json
import argparse
import re
from typing import List, Optional
from datetime import datetime

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from embeddings import get_embedding, cosine_similarity
from supabase_client import get_supabase_client  # Legacy import (backward compatibility)
from supabase_client_pool import get_client, list_databases  # New multi-DB support
from dotenv import load_dotenv

# PDF processing
try:
    import fitz  # PyMuPDF
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))

# Duplicate detection configuration
DUPLICATE_CHECK_ENABLED = os.getenv("DUPLICATE_CHECK_ENABLED", "true").lower() == "true"
DUPLICATE_SIMILARITY_THRESHOLD = float(os.getenv("DUPLICATE_SIMILARITY_THRESHOLD", "0.95"))
DUPLICATE_CHECK_RECENT_DOCS = int(os.getenv("DUPLICATE_CHECK_RECENT_DOCS", "100"))
DUPLICATE_ACTION = os.getenv("DUPLICATE_ACTION", "ask").lower()

# Title generation configuration
AUTO_GENERATE_TITLE = os.getenv("AUTO_GENERATE_TITLE", "true").lower() == "true"
AUTO_ADD_PREFIX = os.getenv("AUTO_ADD_PREFIX", "true").lower() == "true"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Import classification modules
try:
    from test_classification_offline import classify_document_weighted, DOC_TYPE_PATTERNS
    from llm_classifier import LLMClassifier
    HYBRID_CLASSIFICATION_AVAILABLE = True
except ImportError:
    HYBRID_CLASSIFICATION_AVAILABLE = False
    print("⚠️  Hybrid classification not available (using legacy mode)", file=sys.stderr)
    # Legacy fallback patterns
    DOC_TYPE_PATTERNS = {
        '회의록': ['회의', '미팅', 'meeting', '회의록'],
        '보고서': ['보고서', 'report', '보고', '결과'],
        '규정': ['규정', '규칙', '사규', '제도', '지침'],
        '매뉴얼': ['매뉴얼', '가이드', 'guide', 'manual', '설명서'],
        '계획': ['계획', 'plan', '기획', '전략'],
        '명세': ['명세', 'spec', 'specification', '사양'],
        '제안': ['제안서', 'proposal', '제안'],
    }


def is_meaningful_title(title: str) -> bool:
    """
    Check if a title is meaningful

    Args:
        title: Title to check

    Returns:
        True if title is meaningful, False otherwise
    """
    if not title or len(title.strip()) == 0:
        return False

    title = title.strip()

    # 1. Minimum length check (at least 5 characters)
    if len(title) < 5:
        return False

    # 2. Check meaningful character ratio (Korean, English, numbers)
    meaningful_chars = sum(1 for c in title if c.isalnum() or '\uac00' <= c <= '\ud7a3')
    if len(title) > 0 and meaningful_chars / len(title) < 0.5:
        return False

    # 3. Check for repetitive patterns (e.g., "=====", "-----", "***")
    if len(set(title)) < 3:
        return False

    # 4. Check if it's just numbers or special characters
    if title.replace(' ', '').replace('-', '').replace('_', '').isdigit():
        return False

    # 5. Check for common meaningless patterns
    meaningless_patterns = [
        r'^[\s\-=_#*]+$',  # Only whitespace/special chars
        r'^page\s*\d+',    # "Page 1", "page 2"
        r'^\d{4}-\d{2}-\d{2}$',  # Just a date
        r'^untitled',      # "Untitled"
        r'^제목\s*없음',   # "제목 없음"
    ]

    for pattern in meaningless_patterns:
        if re.match(pattern, title, re.IGNORECASE):
            return False

    return True


def generate_title_with_llm(content: str) -> str:
    """
    Generate a meaningful title using OpenAI LLM

    Args:
        content: Document content (first 500 chars)

    Returns:
        Generated title
    """
    if not OPENAI_API_KEY or not AUTO_GENERATE_TITLE:
        print("⚠️  LLM title generation disabled (no API key or disabled in config)", file=sys.stderr)
        return f"문서 - {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    try:
        import openai
        openai.api_key = OPENAI_API_KEY

        # Use first 500 characters for context
        content_preview = content[:500]

        # Call OpenAI API
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",  # Cost-effective model
            messages=[
                {
                    "role": "system",
                    "content": "당신은 문서의 내용을 분석하여 간결하고 의미있는 제목을 생성하는 전문가입니다. 제목은 20자 이내로 작성하며, 문서의 핵심 내용을 반영해야 합니다."
                },
                {
                    "role": "user",
                    "content": f"다음 문서의 적절한 제목을 생성해주세요:\n\n{content_preview}"
                }
            ],
            max_tokens=50,
            temperature=0.3
        )

        generated_title = response.choices[0].message.content.strip()
        print(f"✓ LLM이 제목을 생성했습니다: \"{generated_title}\"", file=sys.stderr)
        return generated_title

    except Exception as e:
        print(f"⚠️  LLM 제목 생성 실패: {e}", file=sys.stderr)
        # Fallback to timestamp-based title
        return f"문서 - {datetime.now().strftime('%Y-%m-%d %H:%M')}"


def detect_doc_type_and_add_prefix(title: str, content: str) -> tuple:
    """
    Detect document type using hybrid classification and add appropriate prefix

    Args:
        title: Document title
        content: Document content

    Returns:
        Tuple of (title_with_prefix, classification_metadata)
        classification_metadata includes:
        - needs_review: bool
        - review_reason: str
        - classification_confidence: float
        - classification_method: str
    """
    if not AUTO_ADD_PREFIX:
        metadata = {
            'needs_review': False,
            'review_reason': None,
            'classification_confidence': None,
            'classification_method': 'disabled'
        }
        return title, metadata

    # Check if title already has a prefix
    if title.startswith('[') and ']' in title:
        metadata = {
            'needs_review': False,
            'review_reason': None,
            'classification_confidence': None,
            'classification_method': 'manual'
        }
        return title, metadata  # Already has prefix

    # Use hybrid classification if available
    if HYBRID_CLASSIFICATION_AVAILABLE:
        try:
            # Initialize LLM classifier (lazy initialization)
            try:
                llm_classifier = LLMClassifier()
                llm_available = True
            except Exception as e:
                print(f"⚠️  LLM classifier initialization failed: {e}", file=sys.stderr)
                llm_available = False
                llm_classifier = None

            # Perform hybrid classification
            keyword_result = classify_document_weighted(
                title, content,
                title_weight=3.0,
                content_weight=1.0,
                threshold=5.0
            )

            # Initialize metadata
            metadata = {
                'needs_review': False,
                'review_reason': None,
                'classification_confidence': None,
                'classification_method': 'keyword'
            }

            # Determine if LLM fallback is needed
            use_llm = False
            keyword_category = keyword_result.get('category')
            keyword_score = keyword_result.get('score', 0)

            # Condition 1: Keyword score too low
            if keyword_score < 10:
                use_llm = True
                metadata['review_reason'] = f"키워드 매칭 약함 (score={keyword_score:.1f})"

            # LLM Fallback
            if use_llm and llm_available:
                print(f"🤖 LLM 분류 실행 중... (키워드: {keyword_category}, score={keyword_score:.1f})", file=sys.stderr)
                llm_result = llm_classifier.classify(title, content[:2000])

                llm_category = llm_result.get('category')
                llm_confidence = llm_result.get('confidence', 0.0)

                # Condition 2: LLM confidence low
                if llm_confidence < 0.9:
                    metadata['needs_review'] = True
                    if metadata['review_reason']:
                        metadata['review_reason'] += f" + LLM 신뢰도 낮음 ({llm_confidence:.2f})"
                    else:
                        metadata['review_reason'] = f"LLM 신뢰도 낮음 ({llm_confidence:.2f})"

                # Condition 3: Keyword ≠ LLM
                if keyword_category and llm_category and keyword_category != llm_category:
                    metadata['needs_review'] = True
                    if metadata['review_reason']:
                        metadata['review_reason'] += f" + 키워드({keyword_category})와 LLM({llm_category}) 불일치"
                    else:
                        metadata['review_reason'] = f"키워드({keyword_category})와 LLM({llm_category}) 불일치"

                # Condition 4: Ambiguous category combinations
                ambiguous_pairs = [
                    ('계약서', '보고서'),
                    ('계약서', '계획'),
                    ('계획', '보고서'),
                    ('보고서', '계약서'),
                    ('계획', '계약서'),
                    ('보고서', '계획')
                ]
                if (keyword_category, llm_category) in ambiguous_pairs:
                    metadata['needs_review'] = True
                    if f"키워드({keyword_category})와 LLM({llm_category}) 불일치" not in (metadata['review_reason'] or ''):
                        if metadata['review_reason']:
                            metadata['review_reason'] += f" + {keyword_category} vs {llm_category} 구분 필요"
                        else:
                            metadata['review_reason'] = f"{keyword_category} vs {llm_category} 구분 필요"

                # Use LLM result if available
                if llm_category:
                    final_category = llm_category
                    metadata['classification_confidence'] = llm_confidence
                    metadata['classification_method'] = 'llm'
                    print(f"✓ LLM 분류: [{final_category}] (신뢰도: {llm_confidence:.2f})", file=sys.stderr)
                else:
                    final_category = keyword_category
                    print(f"✓ 키워드 분류: [{final_category}] (LLM 실패)", file=sys.stderr)
            else:
                # Use keyword result only
                final_category = keyword_category
                metadata['classification_method'] = 'keyword'

            if metadata['needs_review']:
                print(f"⚠️  검토 필요: {metadata['review_reason']}", file=sys.stderr)

            if final_category:
                return f"[{final_category}] {title}", metadata
            else:
                return title, metadata

        except Exception as e:
            print(f"⚠️  Hybrid classification failed: {e}", file=sys.stderr)
            print("   Falling back to legacy classification...", file=sys.stderr)

    # Legacy fallback: simple keyword matching
    content_lower = content.lower()
    title_lower = title.lower()

    for doc_type, keywords in DOC_TYPE_PATTERNS.items():
        if isinstance(keywords, dict):
            # New format with core/support keywords
            all_keywords = keywords.get('core_keywords', []) + keywords.get('support_keywords', [])
        else:
            # Old format (list of keywords)
            all_keywords = keywords

        for keyword in all_keywords:
            if keyword in content_lower or keyword in title_lower:
                metadata = {
                    'needs_review': False,
                    'review_reason': None,
                    'classification_confidence': None,
                    'classification_method': 'keyword_legacy'
                }
                return f"[{doc_type}] {title}", metadata

    # No specific type detected
    metadata = {
        'needs_review': False,
        'review_reason': None,
        'classification_confidence': None,
        'classification_method': 'unclassified'
    }
    return title, metadata


def extract_title(content: str, provided_title: Optional[str] = None) -> tuple:
    """
    Extract or generate document title with meaningfulness validation and prefix

    Args:
        content: Document content
        provided_title: User-provided title (optional)

    Returns:
        Tuple of (title, classification_metadata)
    """
    base_title = None

    if provided_title and is_meaningful_title(provided_title):
        base_title = provided_title.strip()
    else:
        candidate_title = None

        # Try to extract from markdown heading
        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('# '):
                candidate_title = line[2:].strip()
                if is_meaningful_title(candidate_title):
                    base_title = candidate_title
                    break
            if line and not line.startswith('#'):
                # Use first non-empty, non-heading line
                candidate_title = line[:100].strip()
                if is_meaningful_title(candidate_title):
                    base_title = candidate_title
                    break

        # Fallback: use first 50 characters
        if not base_title:
            candidate_title = content[:50].strip()
            if is_meaningful_title(candidate_title):
                base_title = candidate_title

        # Last resort: Generate with LLM
        if not base_title:
            print("⚠️  추출된 제목이 의미가 없습니다. LLM으로 제목을 생성합니다...", file=sys.stderr)
            base_title = generate_title_with_llm(content)

    # Add prefix based on document type and get classification metadata
    final_title, classification_metadata = detect_doc_type_and_add_prefix(base_title, content)

    return final_title, classification_metadata


def extract_tags_simple(content: str, title: str) -> List[str]:
    """
    Simple tag extraction from content

    Args:
        content: Document content
        title: Document title

    Returns:
        List of extracted tags
    """
    tags = set()

    # Extract from markdown tags (e.g., #tag)
    hashtags = re.findall(r'#(\w+)', content)
    tags.update([tag.lower() for tag in hashtags if len(tag) > 2])

    # Extract from YAML frontmatter tags
    frontmatter_match = re.search(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
    if frontmatter_match:
        frontmatter = frontmatter_match.group(1)
        tags_match = re.search(r'tags:\s*\[(.*?)\]', frontmatter)
        if tags_match:
            yaml_tags = [t.strip().strip('"\'') for t in tags_match.group(1).split(',')]
            tags.update([tag.lower() for tag in yaml_tags if tag])

    # Detect content type
    if '```' in content:
        tags.add('코드')
    if re.search(r'\d{4}-\d{2}-\d{2}', title):
        tags.add('날짜기록')
    if any(keyword in content.lower() for keyword in ['meeting', '미팅', '회의']):
        tags.add('회의록')
    if any(keyword in content.lower() for keyword in ['todo', 'task', '할일']):
        tags.add('할일')
    if any(keyword in content.lower() for keyword in ['note', '메모', '노트']):
        tags.add('메모')

    return list(tags)[:10]  # Limit to 10 tags


def suggest_tags_from_similar_docs(
    content: str,
    title: str,
    client,
    limit: int = 5,
    min_similarity: float = 0.5
) -> List[str]:
    """
    Suggest tags based on similar documents

    Args:
        content: Document content
        title: Document title
        client: Supabase client
        limit: Number of similar documents to check
        min_similarity: Minimum similarity threshold

    Returns:
        List of suggested tags
    """
    try:
        # Generate embedding for the new document
        from embeddings import get_embedding
        embedding = get_embedding(f"{title}\n\n{content[:500]}", embedding_type="openai", auto_detect=False)

        # Search for similar documents
        result = client.rpc('search_documents', {
            'search_query': title,
            'query_embedding': embedding,
            'limit_count': limit,
            'offset_count': 0
        }).execute()

        similar_docs = result.data

        # Filter by similarity threshold
        similar_docs = [doc for doc in similar_docs if doc.get('similarity_score', 0) >= min_similarity]

        if not similar_docs:
            return []

        # Collect tags from similar documents
        from collections import Counter
        tag_counts = Counter()

        for doc in similar_docs:
            # Get tags for this document
            tags_result = client.table('document_tags').select('tags(name)').eq('document_id', doc['id']).execute()
            doc_tags = [t['tags']['name'] for t in tags_result.data if t.get('tags')]

            # Weight tags by similarity score
            similarity = doc.get('similarity_score', 0.5)
            for tag in doc_tags:
                tag_counts[tag] += similarity

        # Get top suggested tags
        suggested = [tag for tag, count in tag_counts.most_common(5)]

        if suggested:
            print(f"💡 스마트 태그 제안: {', '.join(suggested)}", file=sys.stderr)

        return suggested

    except Exception as e:
        print(f"Warning: Tag suggestion failed: {e}", file=sys.stderr)
        return []


def generate_summary(content: str, max_length: int = 200) -> str:
    """
    Generate simple summary from content

    Args:
        content: Document content
        max_length: Maximum summary length

    Returns:
        Summary text
    """
    # Remove markdown formatting
    text = re.sub(r'#+ ', '', content)  # Remove headers
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)  # Remove links
    text = re.sub(r'[*_`]', '', text)  # Remove formatting
    text = re.sub(r'\n+', ' ', text)  # Replace newlines

    # Get first N characters
    summary = text.strip()[:max_length]

    # Try to end at sentence boundary
    last_period = summary.rfind('.')
    if last_period > max_length // 2:
        summary = summary[:last_period + 1]
    else:
        summary += '...'

    return summary.strip()


def detect_content_type(content: str) -> str:
    """
    Detect content type from content

    Args:
        content: Document content

    Returns:
        Content type: 'markdown', 'json', or 'text'
    """
    content_stripped = content.strip()

    # Check if JSON
    if content_stripped.startswith('{') or content_stripped.startswith('['):
        try:
            json.loads(content)
            return 'json'
        except json.JSONDecodeError:
            pass

    # Check if markdown
    if any(marker in content for marker in ['# ', '## ', '- ', '* ', '```', '![', '](']):
        return 'markdown'

    return 'text'


def check_duplicate(embedding: List[float], title: str, client) -> Optional[tuple]:
    """
    Check if a similar document already exists using multi-level detection

    Args:
        embedding: Document embedding vector
        title: Document title
        client: Supabase client

    Returns:
        Tuple of (duplicate_level, document) if found, None otherwise
        duplicate_level: 'EXACT_TITLE', 'DUPLICATE', 'SIMILAR', or None
    """
    if not DUPLICATE_CHECK_ENABLED:
        return None

    try:
        # Check all documents if RECENT_DOCS is 0, otherwise check recent N
        if DUPLICATE_CHECK_RECENT_DOCS == 0:
            print(f"🔍 Checking for duplicates (ALL documents)...", file=sys.stderr)
            # Get all documents with embeddings
            result = client.table('documents').select('*').order('created_at', desc=True).execute()
        else:
            print(f"🔍 Checking for duplicates (recent {DUPLICATE_CHECK_RECENT_DOCS} docs)...", file=sys.stderr)
            # Get recent documents with embeddings
            result = client.table('documents').select('*').order('created_at', desc=True).limit(DUPLICATE_CHECK_RECENT_DOCS).execute()

        if not result.data:
            return None

        # Multi-level detection
        max_similarity = 0.0
        most_similar = None
        duplicate_level = None

        for doc in result.data:
            # Level 1: Exact title match
            if doc.get('title', '').strip() == title.strip():
                print(f"⚠️  Exact title match found!", file=sys.stderr)
                print(f"   Existing document: \"{doc['title']}\"", file=sys.stderr)
                print(f"   ID: {doc['id']}", file=sys.stderr)
                print(f"   Created: {doc['created_at']}", file=sys.stderr)
                return ('EXACT_TITLE', doc)

            # Level 2-3: Embedding similarity
            if not doc.get('embedding'):
                continue

            try:
                # Ensure both embeddings are lists
                doc_embedding = doc['embedding']
                if isinstance(doc_embedding, str):
                    import json
                    doc_embedding = json.loads(doc_embedding)

                similarity = cosine_similarity(embedding, doc_embedding)
            except Exception as e:
                # Skip this document if embedding format is invalid
                continue

            if similarity > max_similarity:
                max_similarity = similarity
                most_similar = doc

                # Determine duplicate level based on similarity
                if similarity >= DUPLICATE_SIMILARITY_THRESHOLD:  # Default 0.95
                    duplicate_level = 'DUPLICATE'  # Almost identical
                elif similarity >= 0.85:
                    duplicate_level = 'SIMILAR'  # Possibly a version

        # Report findings
        if duplicate_level == 'DUPLICATE':
            print(f"⚠️  Duplicate detected (>= {DUPLICATE_SIMILARITY_THRESHOLD*100:.0f}%)! Similarity: {max_similarity*100:.1f}%", file=sys.stderr)
            print(f"   Existing document: \"{most_similar['title']}\"", file=sys.stderr)
            print(f"   ID: {most_similar['id']}", file=sys.stderr)
            print(f"   Created: {most_similar['created_at']}", file=sys.stderr)
            print(f"   💡 This document appears to be nearly identical to an existing one.", file=sys.stderr)
            return (duplicate_level, most_similar)
        elif duplicate_level == 'SIMILAR':
            print(f"ℹ️  Similar document found (85-{DUPLICATE_SIMILARITY_THRESHOLD*100:.0f}%)! Similarity: {max_similarity*100:.1f}%", file=sys.stderr)
            print(f"   Existing document: \"{most_similar['title']}\"", file=sys.stderr)
            print(f"   ID: {most_similar['id']}", file=sys.stderr)
            print(f"   Created: {most_similar['created_at']}", file=sys.stderr)
            print(f"   💡 This might be a new version of an existing document.", file=sys.stderr)
            return (duplicate_level, most_similar)
        else:
            print(f"✓ No duplicates found (max similarity: {max_similarity*100:.1f}%)", file=sys.stderr)
            return None

    except Exception as e:
        print(f"Warning: Duplicate check failed: {e}", file=sys.stderr)
        return None


def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[str] = None,
    content_type: Optional[str] = None,
    skip_embedding: bool = False,
    force: bool = False,
    db_name: Optional[str] = None
) -> dict:
    """
    Save document to Supabase

    Args:
        content: Document content
        title: Document title (auto-extracted if not provided)
        tags: List of tags (auto-extracted if not provided)
        content_type: Content type (auto-detected if not provided)
        skip_embedding: Skip embedding generation (for testing)
        force: Force save even if duplicate detected
        db_name: Database name (e.g., "personal", "company", None=default)

    Returns:
        Saved document data
    """
    # Get Supabase client for specified database
    try:
        client = get_client(db_name)  # New multi-DB support
        if db_name:
            print(f"[DB: {db_name}] Saving document...", file=sys.stderr)
    except:
        # Fallback to legacy single-DB client
        client = get_supabase_client()
        print(f"[DB: default] Saving document (legacy mode)...", file=sys.stderr)

    # Extract/generate metadata (includes classification metadata)
    final_title, classification_metadata = extract_title(content, title)
    final_content_type = content_type or detect_content_type(content)

    # Extract tags
    if tags is not None:
        # User provided tags
        final_tags = tags if isinstance(tags, list) else [t.strip() for t in tags.split(',')]
    else:
        # Auto-extract tags
        auto_tags = extract_tags_simple(content, final_title)

        # Get smart tag suggestions from similar documents
        suggested_tags = suggest_tags_from_similar_docs(content, final_title, client)

        # Combine auto-extracted and suggested tags (remove duplicates)
        all_tags = list(set(auto_tags + suggested_tags))
        final_tags = all_tags[:10]  # Limit to 10 tags

    summary = generate_summary(content)

    # Generate embedding
    embedding = None
    if not skip_embedding:
        try:
            print("Generating embedding...", file=sys.stderr)
            # Embed title + content for better search
            embed_text = f"{final_title}\n\n{content}"
            embedding = get_embedding(embed_text)
            print(f"✓ Embedding generated ({len(embedding)} dimensions)", file=sys.stderr)
        except Exception as e:
            print(f"Warning: Failed to generate embedding: {e}", file=sys.stderr)
            print("Saving document without embedding...", file=sys.stderr)

    # Check for duplicates using multi-level detection
    if embedding and DUPLICATE_CHECK_ENABLED and not force:
        duplicate_result = check_duplicate(embedding, final_title, client)

        if duplicate_result:
            duplicate_level, duplicate_doc = duplicate_result

            if duplicate_level == 'EXACT_TITLE':
                print("⚠️  Exact title match - this is likely a duplicate.", file=sys.stderr)
                if DUPLICATE_ACTION == "skip":
                    print("⏭️  Skipping save (exact title match)", file=sys.stderr)
                    return duplicate_doc
            elif duplicate_level == 'DUPLICATE':
                print("⚠️  Nearly identical content - this is likely a duplicate.", file=sys.stderr)
                if DUPLICATE_ACTION == "skip":
                    print("⏭️  Skipping save (duplicate detected)", file=sys.stderr)
                    return duplicate_doc
            elif duplicate_level == 'SIMILAR':
                print("ℹ️  Similar content - this might be a new version.", file=sys.stderr)
                print("   💡 Consider using version management feature (future enhancement).", file=sys.stderr)
                # For SIMILAR level, always save as it might be a new version

            if DUPLICATE_ACTION == "ask" and duplicate_level in ['EXACT_TITLE', 'DUPLICATE']:
                print("\n❓ What would you like to do?", file=sys.stderr)
                print("   1. Skip (don't save this document)", file=sys.stderr)
                print("   2. Save anyway (create new document)", file=sys.stderr)
                print("   3. Update existing document", file=sys.stderr)

                # For CLI, default to save anyway (option 2)
                # This allows the system to continue without blocking
                # In the future, we can add interactive input
                print("   → Defaulting to: Save anyway (create new document)", file=sys.stderr)
                # choice = input("Choose (1/2/3): ").strip()
                # For now, always save
            # else: DUPLICATE_ACTION == "save" - continue to save

    # Prepare document data (including classification metadata)
    doc_data = {
        "title": final_title,
        "content": content,
        "content_type": final_content_type,
        "summary": summary,
        "embedding": embedding,
        "needs_review": classification_metadata.get('needs_review', False),
        "review_reason": classification_metadata.get('review_reason'),
        "classification_confidence": classification_metadata.get('classification_confidence'),
        "classification_method": classification_metadata.get('classification_method')
    }

    # Log classification metadata
    if classification_metadata.get('needs_review'):
        print(f"⚠️  이 문서는 사용자 검토가 필요합니다: {classification_metadata.get('review_reason')}", file=sys.stderr)

    # Insert document
    print("Saving document to Supabase...", file=sys.stderr)
    result = client.table('documents').insert(doc_data).execute()

    if not result.data:
        raise Exception("Failed to save document")

    document = result.data[0]
    doc_id = document['id']

    print(f"✓ Document saved with ID: {doc_id}", file=sys.stderr)

    # Save tags
    if final_tags:
        print(f"Saving {len(final_tags)} tags...", file=sys.stderr)
        for tag_name in final_tags:
            try:
                # Get or create tag
                result = client.rpc('get_or_create_tag', {'tag_name': tag_name}).execute()
                tag_id = result.data

                # Link document to tag
                client.table('document_tags').insert({
                    'document_id': doc_id,
                    'tag_id': tag_id
                }).execute()
            except Exception as e:
                print(f"Warning: Failed to save tag '{tag_name}': {e}", file=sys.stderr)

        print(f"✓ Tags saved: {', '.join(final_tags)}", file=sys.stderr)

    return document


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Save a document to Knowledge Manager")
    parser.add_argument("--content", help="Document content")
    parser.add_argument("--file", help="Read content from file")
    parser.add_argument("--title", help="Document title (auto-extracted if not provided)")
    parser.add_argument("--tags", help="Comma-separated tags (auto-extracted if not provided)")
    parser.add_argument("--type", choices=['text', 'markdown', 'json'], help="Content type")
    parser.add_argument("--skip-embedding", action="store_true", help="Skip embedding generation")
    parser.add_argument("--force", action="store_true", help="Force save even if duplicate detected")
    parser.add_argument("--db-name", dest="db_name", help="Database name (e.g., personal, company)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    # Get content
    if args.file:
        # Check if UNC path (network path)
        # UNC paths start with \\ but may appear as single \ in Python
        # They don't have drive letters (no ':' in first 3 chars)
        is_unc_path = (args.file.startswith('\\') and ':' not in args.file[:3]) or args.file.startswith('//')

        if is_unc_path:
            print("=" * 70, file=sys.stderr)
            print("⚠️  WARNING: Network path (UNC) detected!", file=sys.stderr)
            print("=" * 70, file=sys.stderr)
            print(f"Path: {args.file}", file=sys.stderr)
            print("", file=sys.stderr)
            print("Python scripts CANNOT directly access network paths with Windows credentials.", file=sys.stderr)
            print("", file=sys.stderr)
            print("✅ SOLUTION:", file=sys.stderr)
            print("1. Use Claude Code's Read tool to extract the file content first", file=sys.stderr)
            print("2. Then pass the content using --content parameter:", file=sys.stderr)
            print(f"   python save_document.py --content \"[extracted content]\"", file=sys.stderr)
            print("", file=sys.stderr)
            print("The Read tool uses Windows native file system API and can access", file=sys.stderr)
            print("network files with stored credentials.", file=sys.stderr)
            print("=" * 70, file=sys.stderr)
            sys.exit(1)

        # Check if PDF file
        if args.file.lower().endswith('.pdf'):
            if not PDF_SUPPORT:
                print("Error: PyMuPDF is required for PDF files. Install it with: pip install pymupdf", file=sys.stderr)
                sys.exit(1)

            # Extract text from PDF
            try:
                doc = fitz.open(args.file)
                content = ""
                for page in doc:
                    content += page.get_text() + "\n"
                doc.close()

                if not content.strip():
                    print("Error: Could not extract text from PDF", file=sys.stderr)
                    sys.exit(1)
            except Exception as e:
                print(f"Error reading PDF: {e}", file=sys.stderr)
                sys.exit(1)
        else:
            # Read as text file
            try:
                with open(args.file, 'r', encoding='utf-8') as f:
                    content = f.read()
            except Exception as e:
                print(f"Error reading file: {e}", file=sys.stderr)
                print("", file=sys.stderr)
                print("If this is a network path, use the Read tool instead.", file=sys.stderr)
                sys.exit(1)
    elif args.content:
        content = args.content
    else:
        print("Error: Either --content or --file must be provided", file=sys.stderr)
        sys.exit(1)

    # Parse tags
    tags = None
    if args.tags:
        tags = [t.strip() for t in args.tags.split(',') if t.strip()]

    # Save document
    try:
        document = save_document(
            content=content,
            title=args.title,
            tags=tags,
            content_type=args.type,
            skip_embedding=args.skip_embedding,
            db_name=args.db_name,
            force=args.force
        )

        if args.json:
            print(json.dumps(document, indent=2, ensure_ascii=False))
        else:
            print(f"\n✓ Document saved successfully!")
            print(f"  ID: {document['id']}")
            print(f"  Title: {document['title']}")
            print(f"  Type: {document['content_type']}")
            print(f"  Created: {document['created_at']}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
