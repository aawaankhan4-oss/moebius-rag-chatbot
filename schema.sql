-- One row per source document (a PDF or a video)
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    title TEXT,
    type TEXT,          -- 'pdf' or 'video'
    origin_path TEXT,   -- original local file path (kept even after cloud upload, so re-dropping the same file is still recognized)
    added_at TEXT,
    cloud_key TEXT       -- set once the original file has been uploaded to cloud storage and deleted locally; NULL means it's still (or only ever was) local
);

-- One row per chunk of text extracted from a source
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    source_id INTEGER REFERENCES sources(id),
    chunk_index INTEGER,   -- order within the source
    text TEXT,
    start_time REAL,       -- for video transcripts only (seconds); NULL for PDFs
    end_time REAL,
    page_number INTEGER    -- for PDFs only; NULL for video
);

-- Full-text search index over the chunk text
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text, content='chunks', content_rowid='id');

-- Embedding vector per chunk, for semantic (meaning-based) search
CREATE TABLE IF NOT EXISTS chunk_embeddings (
    chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id),
    embedding BLOB NOT NULL
);
