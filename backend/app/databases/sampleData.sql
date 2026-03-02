-- Sample channel
INSERT INTO channels (channel_id, name, description, subscriber_count, created_at)
VALUES ('UC123', 'TechWorld', 'Tech reviews and analysis', 150000, '2020-01-01T00:00:00Z');

-- Sample videos
INSERT INTO videos (video_id, channel_id, title, description, published_at, view_count, like_count, comment_count)
VALUES ('VID001', 'UC123', 'The Truth About AI Jobs', 'Discussion about AI impact on employment', '2026-02-01T14:30:00Z', 50000, 1200, 300);

INSERT INTO videos (video_id, channel_id, title, description, published_at, view_count, like_count, comment_count)
VALUES ('VID002', 'UC123', 'Future of Tech', 'Exploring quantum computing and encryption', '2026-02-10T10:00:00Z', 32000, 890, 210);

-- Transcripts
INSERT INTO transcripts (video_id, text_chunk, chunk_index)
VALUES ('VID001', 'This is a sample transcript chunk about AI replacing jobs.', 0);

INSERT INTO transcripts (video_id, text_chunk, chunk_index)
VALUES ('VID002', 'Quantum computing discussion and encryption implications.', 0);

-- Claims
INSERT INTO claims (video_id, claim_text, sentiment, toxicity, created_at)
VALUES ('VID001', 'AI will replace 80% of jobs by 2030.', 0.2, 0.1, '2026-02-20 18:15:00');

INSERT INTO claims (video_id, claim_text, sentiment, toxicity, created_at)
VALUES ('VID002', 'Quantum computing will break encryption soon.', 0.15, 0.25, '2026-02-22 09:30:00');

-- Narratives
INSERT INTO narratives (narrative_label, description, created_at)
VALUES ('AI Job Displacement', 'Claims related to AI replacing human labor.', '2026-02-10 10:00:00');

INSERT INTO narratives (narrative_label, description, created_at)
VALUES ('Climate Science', 'Claims related to scientific discussion of climate.', '2026-02-10 10:00:00');

-- Claim-Narrative mapping
INSERT INTO claim_narrative_map (claim_id, narrative_id)
VALUES (1, 1);

INSERT INTO claim_narrative_map (claim_id, narrative_id)
VALUES (2, 1);
