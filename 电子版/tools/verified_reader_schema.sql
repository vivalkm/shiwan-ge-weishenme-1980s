PRAGMA foreign_keys=ON;
PRAGMA application_id=1398233177;
PRAGMA user_version=1;
CREATE TABLE build_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE volume(
 id TEXT PRIMARY KEY, ordinal INTEGER NOT NULL UNIQUE CHECK(ordinal>0),
 stem TEXT NOT NULL UNIQUE, title TEXT NOT NULL, pdf_path TEXT NOT NULL,
 pdf_sha256 TEXT NOT NULL CHECK(length(pdf_sha256)=64), pdf_offset INTEGER NOT NULL,
 manifest_count INTEGER NOT NULL CHECK(manifest_count>0)
);
CREATE TABLE identity(
 id TEXT PRIMARY KEY, volume_id TEXT NOT NULL REFERENCES volume(id),
 ordinal INTEGER NOT NULL CHECK(ordinal>0), legacy_n INTEGER NOT NULL CHECK(legacy_n>0),
 eligible INTEGER NOT NULL CHECK(eligible IN(0,1)),
 UNIQUE(volume_id,ordinal), UNIQUE(volume_id,legacy_n), UNIQUE(id,eligible)
);
CREATE TABLE article(
 id TEXT PRIMARY KEY, eligible INTEGER NOT NULL DEFAULT 1 CHECK(eligible=1),
 title TEXT NOT NULL, author TEXT, start_page INTEGER NOT NULL CHECK(start_page>0),
 last_page INTEGER NOT NULL CHECK(last_page>=start_page),
 legacy_end_exclusive INTEGER NOT NULL, pdf_pages_json TEXT NOT NULL,
 inferred_folios_json TEXT NOT NULL, source_object TEXT NOT NULL,
 source_sha256 TEXT NOT NULL CHECK(length(source_sha256)=64),
 reviewed_content_sha256 TEXT NOT NULL CHECK(length(reviewed_content_sha256)=64),
 FOREIGN KEY(id,eligible) REFERENCES identity(id,eligible)
);
CREATE TABLE article_evidence(
 article_id TEXT NOT NULL REFERENCES article(id), ordinal INTEGER NOT NULL CHECK(ordinal>0),
 record_id TEXT NOT NULL UNIQUE, record_object TEXT NOT NULL,
 record_sha256 TEXT NOT NULL CHECK(length(record_sha256)=64),
 pdf_pages_json TEXT NOT NULL, PRIMARY KEY(article_id,ordinal)
);
CREATE TABLE block(
 article_id TEXT NOT NULL REFERENCES article(id), id TEXT NOT NULL,
 ordinal INTEGER NOT NULL CHECK(ordinal>0), kind TEXT NOT NULL, format TEXT NOT NULL,
 text TEXT NOT NULL, pdf_pages_json TEXT NOT NULL, PRIMARY KEY(article_id,id),
 UNIQUE(article_id,ordinal)
);
CREATE TABLE asset(
 path TEXT PRIMARY KEY, object_id TEXT NOT NULL,
 sha256 TEXT NOT NULL CHECK(length(sha256)=64), byte_count INTEGER NOT NULL CHECK(byte_count>0)
);
CREATE TABLE figure(
 article_id TEXT NOT NULL REFERENCES article(id), ordinal INTEGER NOT NULL CHECK(ordinal>0),
 kind TEXT NOT NULL CHECK(kind IN('block','context')), block_id TEXT,
 asset_path TEXT NOT NULL REFERENCES asset(path), caption TEXT,
 printed_page INTEGER, pdf_pages_json TEXT NOT NULL, ordinal_in_origin INTEGER NOT NULL,
 PRIMARY KEY(article_id,ordinal), FOREIGN KEY(article_id,block_id) REFERENCES block(article_id,id),
 CHECK((kind='block' AND block_id IS NOT NULL) OR (kind='context' AND block_id IS NULL))
);
CREATE VIEW reader_figure AS
 SELECT f.* FROM figure f WHERE f.kind='block' OR NOT EXISTS(
 SELECT 1 FROM figure b WHERE b.article_id=f.article_id AND b.kind='block' AND b.asset_path=f.asset_path);
CREATE TABLE scan_folio(
 volume_id TEXT NOT NULL REFERENCES volume(id), pdf_page INTEGER NOT NULL,
 candidate_printed INTEGER, observed_printed INTEGER, mapping_status TEXT NOT NULL, inclusion TEXT NOT NULL,
 PRIMARY KEY(volume_id,pdf_page)
);
CREATE TABLE scan_identity(
 volume_id TEXT NOT NULL,pdf_page INTEGER NOT NULL,
 article_id TEXT NOT NULL REFERENCES identity(id), PRIMARY KEY(volume_id,pdf_page,article_id),
 FOREIGN KEY(volume_id,pdf_page) REFERENCES scan_folio(volume_id,pdf_page)
);
CREATE TABLE link_suggestion(
 source_id TEXT NOT NULL REFERENCES article(id), ordinal INTEGER NOT NULL CHECK(ordinal>0),
 target_stem TEXT NOT NULL,target_printed INTEGER NOT NULL,legacy_title TEXT,
 status TEXT NOT NULL CHECK(status IN('unique_title','pending_editorial','title_mismatch','ambiguous',
 'outside_scope','missing_page','missing_volume')),
 destination_id TEXT REFERENCES article(id),
 review_reason TEXT NOT NULL,
 PRIMARY KEY(source_id,ordinal),
 CHECK((status='unique_title' AND destination_id IS NOT NULL) OR
 (status<>'unique_title' AND destination_id IS NULL))
);
CREATE TABLE link_candidate(
 source_id TEXT NOT NULL,link_ordinal INTEGER NOT NULL,ordinal INTEGER NOT NULL CHECK(ordinal>0),
 candidate_id TEXT NOT NULL REFERENCES article(id), reason TEXT NOT NULL,
 PRIMARY KEY(source_id,link_ordinal,ordinal),
 UNIQUE(source_id,link_ordinal,candidate_id),
 FOREIGN KEY(source_id,link_ordinal) REFERENCES link_suggestion(source_id,ordinal)
);
CREATE INDEX identity_order ON identity(volume_id,ordinal);
CREATE INDEX article_start ON article(start_page,last_page);
CREATE INDEX scan_printed ON scan_folio(volume_id,candidate_printed);
CREATE INDEX suggestion_status ON link_suggestion(status);


CREATE TABLE editorial_case(
 source_id TEXT PRIMARY KEY, source_eligible INTEGER NOT NULL CHECK(source_eligible IN(0,1)),
 legacy_target_stem TEXT NOT NULL REFERENCES volume(stem), legacy_target_printed INTEGER NOT NULL,
 recommendation_ordinal INTEGER, status TEXT NOT NULL CHECK(status IN('pending_editorial','excluded_source')),
 FOREIGN KEY(source_id,source_eligible) REFERENCES identity(id,eligible),
 FOREIGN KEY(source_id,recommendation_ordinal) REFERENCES link_suggestion(source_id,ordinal),
 CHECK((source_eligible=1 AND recommendation_ordinal IS NOT NULL AND status='pending_editorial') OR
       (source_eligible=0 AND recommendation_ordinal IS NULL AND status='excluded_source'))
);
CREATE TABLE editorial_case_candidate(
 source_id TEXT NOT NULL REFERENCES editorial_case(source_id), preference_order INTEGER NOT NULL CHECK(preference_order>0),
 candidate_id TEXT NOT NULL REFERENCES article(id), PRIMARY KEY(source_id,preference_order), UNIQUE(source_id,candidate_id)
);
