-- Knowledge Manager Database Schema
-- PostgreSQL + pgvector for AI-powered knowledge management

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";

-- Documents table: stores all knowledge documents
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type VARCHAR(50) DEFAULT 'text' CHECK (content_type IN ('text', 'markdown', 'json')),
    summary TEXT,
    embedding VECTOR(1536),  -- OpenAI text-embedding-3-small or local model dimension
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Tags table: manages document tags
CREATE TABLE IF NOT EXISTS tags (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Document-Tag relationship: many-to-many
CREATE TABLE IF NOT EXISTS document_tags (
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    tag_id UUID REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (document_id, tag_id)
);

-- Full-Text Search index for Korean and English
CREATE INDEX IF NOT EXISTS idx_documents_fts
ON documents
USING GIN (to_tsvector('simple', title || ' ' || content));

-- Vector similarity search index using IVFFlat
-- Note: This index should be created AFTER inserting initial data for better performance
-- CREATE INDEX idx_documents_embedding ON documents USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Tag name index for fast tag lookups
CREATE INDEX IF NOT EXISTS idx_tags_name ON tags(name);

-- Document created_at index for chronological queries
CREATE INDEX IF NOT EXISTS idx_documents_created_at ON documents(created_at DESC);

-- Update timestamp trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply update trigger to documents table
DROP TRIGGER IF EXISTS update_documents_updated_at ON documents;
CREATE TRIGGER update_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Helper function: Search documents using hybrid search (keyword + vector)
CREATE OR REPLACE FUNCTION search_documents(
    search_query TEXT,
    query_embedding VECTOR(1536) DEFAULT NULL,
    limit_count INTEGER DEFAULT 10,
    offset_count INTEGER DEFAULT 0
)
RETURNS TABLE (
    id UUID,
    title TEXT,
    content TEXT,
    summary TEXT,
    content_type VARCHAR(50),
    similarity_score FLOAT,
    created_at TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    -- If embedding is provided, use vector similarity
    IF query_embedding IS NOT NULL THEN
        RETURN QUERY
        SELECT
            d.id,
            d.title,
            d.content,
            d.summary,
            d.content_type,
            (1 - (d.embedding <=> query_embedding)) AS similarity_score,
            d.created_at
        FROM documents d
        WHERE d.embedding IS NOT NULL
        ORDER BY d.embedding <=> query_embedding
        LIMIT limit_count
        OFFSET offset_count;
    -- Otherwise, use full-text search
    ELSE
        RETURN QUERY
        SELECT
            d.id,
            d.title,
            d.content,
            d.summary,
            d.content_type,
            ts_rank(to_tsvector('simple', d.title || ' ' || d.content), plainto_tsquery('simple', search_query))::DOUBLE PRECISION AS similarity_score,
            d.created_at
        FROM documents d
        WHERE to_tsvector('simple', d.title || ' ' || d.content) @@ plainto_tsquery('simple', search_query)
        ORDER BY similarity_score DESC
        LIMIT limit_count
        OFFSET offset_count;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Helper function: Get documents by tag
CREATE OR REPLACE FUNCTION get_documents_by_tag(tag_name TEXT)
RETURNS TABLE (
    id UUID,
    title TEXT,
    content TEXT,
    summary TEXT,
    created_at TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id,
        d.title,
        d.content,
        d.summary,
        d.created_at
    FROM documents d
    INNER JOIN document_tags dt ON d.id = dt.document_id
    INNER JOIN tags t ON dt.tag_id = t.id
    WHERE t.name = tag_name
    ORDER BY d.created_at DESC;
END;
$$ LANGUAGE plpgsql;

-- Helper function: Get or create tag
CREATE OR REPLACE FUNCTION get_or_create_tag(tag_name TEXT)
RETURNS UUID AS $$
DECLARE
    tag_uuid UUID;
BEGIN
    -- Try to get existing tag
    SELECT id INTO tag_uuid FROM tags WHERE name = tag_name;

    -- If not found, create new tag
    IF tag_uuid IS NULL THEN
        INSERT INTO tags (name) VALUES (tag_name) RETURNING id INTO tag_uuid;
    END IF;

    RETURN tag_uuid;
END;
$$ LANGUAGE plpgsql;

-- Comments for documentation
COMMENT ON TABLE documents IS 'Stores all knowledge documents with vector embeddings for AI search';
COMMENT ON TABLE tags IS 'Tag taxonomy for organizing documents';
COMMENT ON TABLE document_tags IS 'Many-to-many relationship between documents and tags';
COMMENT ON FUNCTION search_documents IS 'Hybrid search function combining full-text and vector similarity';
COMMENT ON FUNCTION get_documents_by_tag IS 'Retrieve all documents with a specific tag';
COMMENT ON FUNCTION get_or_create_tag IS 'Get existing tag ID or create new tag if not exists';
