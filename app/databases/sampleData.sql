INSERT INTO channels (channel_id, name, description, subscriber_count, created_at)
VALUES ('UC123', 'TechWorld', 'Tech reviews and analysis', 150000, '2020-01-01');

INSERT INTO videos (video_id, channel_id, title, description, published_at, view_count, like_count, comment_count)
VALUES ('VID001', 'UC123', 'Example Video', 'Sample description', '2024-01-01', 50000, 1200, 300);

INSERT INTO transcripts (video_id, text_chunk, chunk_index)
VALUES ('VID001', 'This is a sample transcript chunk for testing.', 0);

INSERT INTO claims (video_id, claim_text, sentiment, toxicity)
VALUES ('VID001', 'AI will replace 30% of jobs by 2030.', 0.2, 0.1);

INSERT INTO narratives (narrative_label, description)
VALUES ('AI Job Displacement', 'Claims related to AI replacing human labor.');

INSERT INTO claim_narrative_map (claim_id, narrative_id)
VALUES (1, 1);
