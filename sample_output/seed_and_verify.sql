-- Real verification script run against a live PostgreSQL 16 server with
-- migrations/schema.sql applied. Exercises the constraints that matter
-- most for this application: org isolation via FKs, unique storage keys
-- (duplicate detection support), unique dedup_key on processing_jobs
-- (prevents duplicate background processing), cascade deletes, and the
-- role CHECK constraint. Output captured in sample_output/schema_verification.log.

\echo '--- Insert two organizations ---'
INSERT INTO organizations (id, name, slug) VALUES
  ('11111111-1111-1111-1111-111111111111', 'Acme Media Co', 'acme-media'),
  ('22222222-2222-2222-2222-222222222222', 'Globex Creative', 'globex-creative');

\echo '--- Insert users (one admin per org) ---'
INSERT INTO users (id, organization_id, email, password_hash, full_name, role) VALUES
  ('aaaaaaaa-0000-0000-0000-000000000001', '11111111-1111-1111-1111-111111111111',
   'admin@acme.test', 'hash1', 'Ada Admin', 'administrator'),
  ('aaaaaaaa-0000-0000-0000-000000000002', '11111111-1111-1111-1111-111111111111',
   'editor@acme.test', 'hash2', 'Eli Editor', 'editor'),
  ('bbbbbbbb-0000-0000-0000-000000000001', '22222222-2222-2222-2222-222222222222',
   'admin@globex.test', 'hash3', 'Gus Globex', 'administrator');

\echo '--- Reject an invalid role (CHECK constraint) ---'
INSERT INTO users (organization_id, email, password_hash, full_name, role)
VALUES ('11111111-1111-1111-1111-111111111111', 'bad@acme.test', 'h', 'Bad Role', 'superuser');

\echo '--- Insert a folder and an asset ---'
INSERT INTO folders (id, organization_id, name) VALUES
  ('cccccccc-0000-0000-0000-000000000001', '11111111-1111-1111-1111-111111111111', 'Marketing');

INSERT INTO assets (id, organization_id, folder_id, uploaded_by_id, filename, original_filename,
                     extension, mime_type, storage_key, size_bytes, checksum_sha256)
VALUES ('dddddddd-0000-0000-0000-000000000001', '11111111-1111-1111-1111-111111111111',
        'cccccccc-0000-0000-0000-000000000001', 'aaaaaaaa-0000-0000-0000-000000000002',
        'banner.jpg', 'banner.jpg', 'jpg', 'image/jpeg',
        'orgs/11111111-1111-1111-1111-111111111111/assets/dddddddd-0000-0000-0000-000000000001.jpg',
        482300, 'abc123checksum');

\echo '--- Reject a duplicate storage_key (unique constraint) ---'
INSERT INTO assets (organization_id, uploaded_by_id, filename, original_filename, extension,
                     mime_type, storage_key, size_bytes, checksum_sha256)
VALUES ('11111111-1111-1111-1111-111111111111', 'aaaaaaaa-0000-0000-0000-000000000002',
        'other.jpg', 'other.jpg', 'jpg', 'image/jpeg',
        'orgs/11111111-1111-1111-1111-111111111111/assets/dddddddd-0000-0000-0000-000000000001.jpg',
        1000, 'different-checksum');

\echo '--- Duplicate-detection query: find existing active asset with same checksum ---'
SELECT id, filename FROM assets
WHERE organization_id = '11111111-1111-1111-1111-111111111111'
  AND checksum_sha256 = 'abc123checksum' AND deleted_at IS NULL;

\echo '--- Org isolation: querying with the wrong org_id returns nothing ---'
SELECT count(*) AS should_be_zero FROM assets
WHERE id = 'dddddddd-0000-0000-0000-000000000001'
  AND organization_id = '22222222-2222-2222-2222-222222222222';

\echo '--- Processing job dedup: first enqueue succeeds ---'
INSERT INTO processing_jobs (organization_id, asset_id, job_type, dedup_key, status)
VALUES ('11111111-1111-1111-1111-111111111111', 'dddddddd-0000-0000-0000-000000000001',
        'thumbnail', 'thumbnail:dddddddd-0000-0000-0000-000000000001', 'queued');

\echo '--- Processing job dedup: second enqueue for same asset+type is rejected ---'
INSERT INTO processing_jobs (organization_id, asset_id, job_type, dedup_key, status)
VALUES ('11111111-1111-1111-1111-111111111111', 'dddddddd-0000-0000-0000-000000000001',
        'thumbnail', 'thumbnail:dddddddd-0000-0000-0000-000000000001', 'queued');

\echo '--- Share link with expiry ---'
INSERT INTO share_links (asset_id, created_by_id, token, expires_at)
VALUES ('dddddddd-0000-0000-0000-000000000001', 'aaaaaaaa-0000-0000-0000-000000000002',
        'shr_sampletoken123456789', now() + interval '7 days');

\echo '--- Tag uniqueness per-org (uq_tag_org_name) ---'
INSERT INTO tags (organization_id, name) VALUES ('11111111-1111-1111-1111-111111111111', 'hero-image');
INSERT INTO tags (organization_id, name) VALUES ('11111111-1111-1111-1111-111111111111', 'hero-image');

\echo '--- Same tag name allowed in a DIFFERENT org ---'
INSERT INTO tags (organization_id, name) VALUES ('22222222-2222-2222-2222-222222222222', 'hero-image');

\echo '--- Cascade delete: deleting the organization removes its users/assets/folders ---'
DELETE FROM organizations WHERE id = '22222222-2222-2222-2222-222222222222';
SELECT count(*) AS should_be_zero_after_cascade FROM users
WHERE organization_id = '22222222-2222-2222-2222-222222222222';

\echo '--- Final row counts ---'
SELECT 'organizations' AS table_name, count(*) FROM organizations
UNION ALL SELECT 'users', count(*) FROM users
UNION ALL SELECT 'assets', count(*) FROM assets
UNION ALL SELECT 'folders', count(*) FROM folders
UNION ALL SELECT 'tags', count(*) FROM tags
UNION ALL SELECT 'processing_jobs', count(*) FROM processing_jobs
UNION ALL SELECT 'share_links', count(*) FROM share_links;
