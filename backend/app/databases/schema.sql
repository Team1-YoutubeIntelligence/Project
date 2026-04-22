CREATE TABLE IF NOT EXISTS channels (
                                        channel_id TEXT PRIMARY KEY,
                                        name TEXT NOT NULL,
                                        description TEXT,
                                        profile_picture_url TEXT,
                                        subscriber_count INTEGER DEFAULT 0,
                                        created_at TEXT
);

CREATE TABLE IF NOT EXISTS videos (
                                      video_id TEXT PRIMARY KEY,
                                      channel_id TEXT NOT NULL,
                                      title TEXT NOT NULL,
                                      description TEXT,
                                      published_at TEXT,
                                      view_count INTEGER DEFAULT 0,
                                      like_count INTEGER DEFAULT 0,
                                      comment_count INTEGER DEFAULT 0,
                                      are_comments_scraped BOOLEAN DEFAULT 0,
                                      FOREIGN KEY (channel_id) REFERENCES channels(channel_id)
    );

CREATE TABLE IF NOT EXISTS transcripts (
                                           id INTEGER PRIMARY KEY AUTOINCREMENT,
                                           video_id TEXT NOT NULL,
                                           transcript_text TEXT NOT NULL,
                                           text_chunk TEXT,
                                           chunk_index INTEGER DEFAULT 0,
                                           are_claims_extracted BOOLEAN DEFAULT 0,
                                           are_narratives_extracted BOOLEAN DEFAULT 0,
                                           FOREIGN KEY (video_id) REFERENCES videos(video_id)
    );

CREATE TABLE IF NOT EXISTS claims (
                                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                                      video_id TEXT NOT NULL,
                                      claim_text TEXT NOT NULL,
                                      sentiment REAL DEFAULT 0.0,
                                      toxicity REAL DEFAULT 0.0,
                                      timestamp TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (video_id) REFERENCES videos(video_id)
    );

CREATE TABLE IF NOT EXISTS narratives (
                                          id INTEGER PRIMARY KEY AUTOINCREMENT,
                                          narrative_label TEXT NOT NULL,
                                          description TEXT,
                                          claims_involved INTEGER DEFAULT 0,
                                          created_at TEXT DEFAULT (datetime('now'))
    );

CREATE TABLE IF NOT EXISTS claim_narrative_map (
                                                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                   claim_id INTEGER NOT NULL,
                                                   narrative_id INTEGER NOT NULL,
                                                   FOREIGN KEY (claim_id) REFERENCES claims(id),
    FOREIGN KEY (narrative_id) REFERENCES narratives(id)
    );

CREATE TABLE IF NOT EXISTS comments (
                                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                                        comment_id TEXT UNIQUE NOT NULL,
                                        video_id TEXT NOT NULL,
                                        author_name TEXT,
                                        comment_text TEXT NOT NULL,
                                        like_count INTEGER DEFAULT 0,
                                        published_at TEXT,
                                        scraped_at TEXT,
                                        sort_rank INTEGER DEFAULT 0,
                                        platform TEXT DEFAULT 'youtube',
                                        sentiment_status TEXT DEFAULT 'pending',
                                        sentiment_score REAL,
                                        sentiment_label TEXT,
                                        toxicity_score REAL,
                                        brand_safety_flag BOOLEAN DEFAULT 0,
                                        emotional_intensity REAL,
                                        FOREIGN KEY (video_id) REFERENCES videos(video_id)
    );

CREATE TABLE IF NOT EXISTS video_comment_sentiment (
                                                       video_id TEXT PRIMARY KEY,
                                                       total_comments INTEGER DEFAULT 0,
                                                       analyzed_comments INTEGER DEFAULT 0,
                                                       avg_sentiment REAL DEFAULT 0.0,
                                                       avg_toxicity REAL DEFAULT 0.0,
                                                       avg_emotional_intensity REAL DEFAULT 0.0,
                                                       positive_pct REAL DEFAULT 0.0,
                                                       negative_pct REAL DEFAULT 0.0,
                                                       neutral_pct REAL DEFAULT 0.0,
                                                       mixed_pct REAL DEFAULT 0.0,
                                                       brand_safety_flags INTEGER DEFAULT 0,
                                                       computed_at TEXT,
                                                       FOREIGN KEY (video_id) REFERENCES videos(video_id)
    );

CREATE TABLE IF NOT EXISTS topics (
										id INTEGER PRIMARY KEY AUTOINCREMENT,
										name TEXT UNIQUE NOT NULL COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS narrative_topics (
												narrative_id INTEGER NOT NULL,
												topic_id INTEGER NOT NULL,
												PRIMARY KEY (narrative_id, topic_id),
												FOREIGN KEY (narrative_id) REFERENCES narratives(id) ON DELETE CASCADE,
												FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS creator_summaries (
    channel_id          TEXT PRIMARY KEY,
    summary_text        TEXT NOT NULL,
    themes              TEXT,
    narrative_ids       TEXT,
    narrative_count_at  INTEGER NOT NULL DEFAULT 0,
    last_updated        TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (channel_id) REFERENCES channels(channel_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS users (
                                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                                      username TEXT UNIQUE NOT NULL,
                                      email TEXT UNIQUE,
                                      password_hash TEXT NOT NULL,
                                      created_at TEXT DEFAULT (datetime('now')),
                                      is_admin BOOLEAN DEFAULT 0
    );
