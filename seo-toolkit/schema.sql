CREATE TABLE IF NOT EXISTS blog_posts (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    seo_title TEXT,
    excerpt TEXT NOT NULL,
    category TEXT NOT NULL,
    published_date DATE NOT NULL,
    author TEXT NOT NULL DEFAULT 'SEO Toolkit Editorial Team',
    image TEXT,
    image_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    content TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_blog_posts_category ON blog_posts(category);
CREATE INDEX IF NOT EXISTS idx_blog_posts_published_date ON blog_posts(published_date DESC);

ALTER TABLE blog_posts
ADD COLUMN IF NOT EXISTS seo_title TEXT;

ALTER TABLE blog_posts
ADD COLUMN IF NOT EXISTS image_metadata JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE TABLE IF NOT EXISTS seo_page_inventory (
    id SERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL UNIQUE,
    page_family TEXT NOT NULL,
    title TEXT NOT NULL,
    h1 TEXT NOT NULL,
    parent_path TEXT,
    publish_status TEXT NOT NULL DEFAULT 'draft',
    uniqueness_score NUMERIC(5,4) NOT NULL DEFAULT 0,
    module_count INTEGER NOT NULL DEFAULT 0,
    search_intent TEXT,
    eligibility_issues JSONB NOT NULL DEFAULT '[]'::jsonb,
    metrics_source TEXT NOT NULL DEFAULT 'generator',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seo_page_inventory_publish_status
        CHECK (publish_status IN ('draft', 'approved', 'indexed', 'noindex', 'pruned'))
);

CREATE INDEX IF NOT EXISTS idx_seo_page_inventory_family_status ON seo_page_inventory(page_family, publish_status);

CREATE TABLE IF NOT EXISTS seo_page_metrics (
    id SERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL REFERENCES seo_page_inventory(canonical_path) ON DELETE CASCADE,
    metric_date DATE NOT NULL,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    ctr NUMERIC(8,5),
    average_position NUMERIC(8,3),
    source TEXT NOT NULL DEFAULT 'search-console',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_seo_page_metrics UNIQUE (canonical_path, metric_date, source)
);

CREATE INDEX IF NOT EXISTS idx_seo_page_metrics_path_date ON seo_page_metrics(canonical_path, metric_date DESC);

CREATE TABLE IF NOT EXISTS seo_query_metrics (
    id BIGSERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL REFERENCES seo_page_inventory(canonical_path) ON DELETE CASCADE,
    search_query TEXT NOT NULL,
    metric_date DATE NOT NULL,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    ctr NUMERIC(8,5),
    average_position NUMERIC(8,3),
    source TEXT NOT NULL DEFAULT 'search-console-query',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_seo_query_metrics UNIQUE (canonical_path, search_query, metric_date, source)
);

CREATE INDEX IF NOT EXISTS idx_seo_query_metrics_path_date ON seo_query_metrics(canonical_path, metric_date DESC);
CREATE INDEX IF NOT EXISTS idx_seo_query_metrics_query_date ON seo_query_metrics(search_query, metric_date DESC);

CREATE TABLE IF NOT EXISTS contact_leads (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    message TEXT NOT NULL,
    page_family TEXT,
    landing_path TEXT,
    referrer TEXT,
    source TEXT NOT NULL DEFAULT 'website',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_contact_leads_created_at ON contact_leads(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_contact_leads_landing_path ON contact_leads(landing_path);

CREATE TABLE IF NOT EXISTS auto_article_generation_runs (
    id SERIAL PRIMARY KEY,
    week_start DATE NOT NULL UNIQUE,
    target_count INTEGER NOT NULL DEFAULT 4,
    generated_count INTEGER NOT NULL DEFAULT 0,
    generated_topic_keys JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS auto_article_topic_history (
    topic_key TEXT PRIMARY KEY,
    service_key TEXT NOT NULL,
    title TEXT NOT NULL,
    slug TEXT NOT NULL,
    published_post_id INTEGER REFERENCES blog_posts(id) ON DELETE SET NULL,
    generation_week DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_auto_article_topic_history_week ON auto_article_topic_history(generation_week DESC);
CREATE INDEX IF NOT EXISTS idx_auto_article_topic_history_service ON auto_article_topic_history(service_key, generation_week DESC);

CREATE TABLE IF NOT EXISTS article_backlog_manifest (
    id BIGSERIAL PRIMARY KEY,
    backlog_key TEXT NOT NULL UNIQUE,
    service_key TEXT NOT NULL,
    niche_slug TEXT NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'blog_article',
    article_family TEXT NOT NULL,
    primary_keyword TEXT NOT NULL,
    supporting_pain_point TEXT NOT NULL,
    tool_context TEXT,
    title TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    excerpt TEXT NOT NULL,
    category TEXT NOT NULL,
    content_html TEXT NOT NULL,
    quality_score INTEGER NOT NULL DEFAULT 0,
    review_required BOOLEAN NOT NULL DEFAULT TRUE,
    review_status TEXT NOT NULL DEFAULT 'pending',
    reviewer_name TEXT,
    reviewer_role TEXT,
    review_notes TEXT,
    reviewed_at TIMESTAMPTZ,
    publish_status TEXT NOT NULL DEFAULT 'draft',
    rollout_phase TEXT NOT NULL DEFAULT 'pilot',
    rollout_batch TEXT,
    planned_publish_date DATE,
    planned_publish_at TIMESTAMPTZ,
    planned_batch_sequence INTEGER,
    published_post_id INTEGER REFERENCES blog_posts(id) ON DELETE SET NULL,
    source_version TEXT NOT NULL DEFAULT 'article_backlog_v1',
    word_count INTEGER NOT NULL DEFAULT 0,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_article_backlog_manifest_review_status
        CHECK (review_status IN ('pending', 'approved', 'changes_requested', 'rejected')),
    CONSTRAINT chk_article_backlog_manifest_publish_status
        CHECK (publish_status IN ('draft', 'scheduled', 'published', 'archived'))
);

ALTER TABLE article_backlog_manifest
    ADD COLUMN IF NOT EXISTS planned_publish_date DATE;

ALTER TABLE article_backlog_manifest
    ADD COLUMN IF NOT EXISTS planned_publish_at TIMESTAMPTZ;

ALTER TABLE article_backlog_manifest
    ADD COLUMN IF NOT EXISTS planned_batch_sequence INTEGER;

CREATE INDEX IF NOT EXISTS idx_article_backlog_manifest_service_review ON article_backlog_manifest(service_key, review_status, publish_status);
CREATE INDEX IF NOT EXISTS idx_article_backlog_manifest_phase_quality ON article_backlog_manifest(rollout_phase, quality_score DESC, id ASC);
CREATE INDEX IF NOT EXISTS idx_article_backlog_manifest_publish_status ON article_backlog_manifest(publish_status, review_status, id ASC);
CREATE INDEX IF NOT EXISTS idx_article_backlog_manifest_planned_publish ON article_backlog_manifest(planned_publish_date, planned_batch_sequence);
CREATE INDEX IF NOT EXISTS idx_article_backlog_manifest_planned_publish_at ON article_backlog_manifest(planned_publish_at, planned_batch_sequence);

CREATE TABLE IF NOT EXISTS article_rollout_batches (
    batch_key TEXT PRIMARY KEY,
    phase TEXT NOT NULL,
    batch_sequence INTEGER NOT NULL,
    page_count INTEGER NOT NULL DEFAULT 0,
    planned_publish_date DATE NOT NULL,
    planned_publish_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'scheduled',
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_article_rollout_batches_phase
        CHECK (phase IN ('pilot', 'phase1', 'phase2', 'phase3')),
    CONSTRAINT chk_article_rollout_batches_status
        CHECK (status IN ('planned', 'scheduled', 'published', 'monitoring', 'blocked', 'passed', 'completed'))
);

CREATE INDEX IF NOT EXISTS idx_article_rollout_batches_planned_publish ON article_rollout_batches(planned_publish_date, batch_sequence);
ALTER TABLE article_rollout_batches
    ADD COLUMN IF NOT EXISTS planned_publish_at TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS idx_article_rollout_batches_planned_publish_at ON article_rollout_batches(planned_publish_at, batch_sequence);

CREATE TABLE IF NOT EXISTS seo_build_runs (
    id SERIAL PRIMARY KEY,
    trigger_source TEXT NOT NULL,
    validation_passed BOOLEAN NOT NULL DEFAULT FALSE,
    canonical_count INTEGER NOT NULL DEFAULT 0,
    sitemap_count INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_build_runs_created_at ON seo_build_runs(created_at DESC);

CREATE TABLE IF NOT EXISTS seo_request_events (
    id BIGSERIAL PRIMARY KEY,
    event_source TEXT NOT NULL DEFAULT 'api',
    event_type TEXT NOT NULL,
    request_method TEXT NOT NULL,
    request_path TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    request_time_ms NUMERIC(10,3),
    referrer TEXT,
    user_agent TEXT,
    ip_hash TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_request_events_type_created ON seo_request_events(event_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_seo_request_events_path_created ON seo_request_events(request_path, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_seo_request_events_status_created ON seo_request_events(status_code, created_at DESC);

CREATE TABLE IF NOT EXISTS seo_monitor_cursors (
    cursor_key TEXT PRIMARY KEY,
    cursor_value TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS seo_alerts (
    id SERIAL PRIMARY KEY,
    severity TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    canonical_path TEXT,
    message TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seo_alerts_severity
        CHECK (severity IN ('info', 'warning', 'critical'))
);

CREATE INDEX IF NOT EXISTS idx_seo_alerts_open ON seo_alerts(resolved_at, severity, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_seo_alerts_type_created ON seo_alerts(alert_type, created_at DESC);

CREATE TABLE IF NOT EXISTS seo_performance_audits (
    id SERIAL PRIMARY KEY,
    audited_url TEXT NOT NULL,
    strategy TEXT NOT NULL DEFAULT 'mobile',
    performance_score INTEGER,
    accessibility_score INTEGER,
    best_practices_score INTEGER,
    seo_score INTEGER,
    lcp_ms NUMERIC(12,3),
    cls NUMERIC(12,4),
    inp_ms NUMERIC(12,3),
    ttfb_ms NUMERIC(12,3),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_performance_audits_url_created ON seo_performance_audits(audited_url, created_at DESC);

CREATE TABLE IF NOT EXISTS seo_aeo_audits (
    id SERIAL PRIMARY KEY,
    audit_scope TEXT NOT NULL DEFAULT 'answer_surfaces',
    eligible_pages INTEGER NOT NULL DEFAULT 0,
    audited_pages INTEGER NOT NULL DEFAULT 0,
    structured_data_pages INTEGER NOT NULL DEFAULT 0,
    faq_schema_pages INTEGER NOT NULL DEFAULT 0,
    citation_pages INTEGER NOT NULL DEFAULT 0,
    entity_pages INTEGER NOT NULL DEFAULT 0,
    freshness_pages INTEGER NOT NULL DEFAULT 0,
    answer_ready_pages INTEGER NOT NULL DEFAULT 0,
    llms_txt_present BOOLEAN NOT NULL DEFAULT FALSE,
    llms_full_txt_present BOOLEAN NOT NULL DEFAULT FALSE,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_aeo_audits_created_at ON seo_aeo_audits(created_at DESC);

CREATE TABLE IF NOT EXISTS seo_geo_audits (
    id SERIAL PRIMARY KEY,
    audit_scope TEXT NOT NULL DEFAULT 'generative_engine_readiness',
    audited_pages INTEGER NOT NULL DEFAULT 0,
    answer_ready_pages INTEGER NOT NULL DEFAULT 0,
    structured_data_pages INTEGER NOT NULL DEFAULT 0,
    faq_schema_pages INTEGER NOT NULL DEFAULT 0,
    citation_pages INTEGER NOT NULL DEFAULT 0,
    entity_pages INTEGER NOT NULL DEFAULT 0,
    freshness_pages INTEGER NOT NULL DEFAULT 0,
    llms_txt_present BOOLEAN NOT NULL DEFAULT FALSE,
    llms_full_txt_present BOOLEAN NOT NULL DEFAULT FALSE,
    request_events_7d INTEGER NOT NULL DEFAULT 0,
    ai_referral_events_30d INTEGER NOT NULL DEFAULT 0,
    ai_crawler_events_30d INTEGER NOT NULL DEFAULT 0,
    tracked_ai_sources INTEGER NOT NULL DEFAULT 0,
    score INTEGER NOT NULL DEFAULT 0,
    max_score INTEGER NOT NULL DEFAULT 10,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_geo_audits_created_at ON seo_geo_audits(created_at DESC);

CREATE TABLE IF NOT EXISTS seo_vitals_measurements (
    id BIGSERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value NUMERIC(12,4) NOT NULL,
    metric_rating TEXT NOT NULL,
    user_agent TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_vitals_measurements_path_created ON seo_vitals_measurements(canonical_path, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_seo_vitals_measurements_metric_created ON seo_vitals_measurements(metric_name, created_at DESC);

CREATE TABLE IF NOT EXISTS seo_maintenance_runs (
    id BIGSERIAL PRIMARY KEY,
    trigger_source TEXT NOT NULL DEFAULT 'scheduled',
    status TEXT NOT NULL DEFAULT 'running',
    code_version TEXT,
    deployment_version TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    summary JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_seo_maintenance_runs_started ON seo_maintenance_runs(started_at DESC);

CREATE TABLE IF NOT EXISTS seo_maintenance_steps (
    id BIGSERIAL PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES seo_maintenance_runs(id) ON DELETE CASCADE,
    step_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    attempt INTEGER NOT NULL DEFAULT 1,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    output_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    code_version TEXT,
    deployment_version TEXT
);

CREATE INDEX IF NOT EXISTS idx_seo_maintenance_steps_run ON seo_maintenance_steps(run_id, started_at);
CREATE INDEX IF NOT EXISTS idx_seo_maintenance_steps_key ON seo_maintenance_steps(step_key, started_at DESC);

CREATE TABLE IF NOT EXISTS pseo_generation_manifest (
    id BIGSERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL UNIQUE,
    page_family TEXT NOT NULL,
    content_type TEXT NOT NULL,
    niche_slug TEXT NOT NULL,
    taxonomy_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    content_philosophy_version TEXT NOT NULL,
    title_template TEXT NOT NULL,
    quality_score INTEGER NOT NULL DEFAULT 0,
    quality_status TEXT NOT NULL DEFAULT 'blocked',
    quality_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    validation_errors JSONB NOT NULL DEFAULT '[]'::jsonb,
    review_required BOOLEAN NOT NULL DEFAULT FALSE,
    review_status TEXT NOT NULL DEFAULT 'not_required',
    review_route TEXT,
    reviewer_name TEXT,
    reviewer_role TEXT,
    reviewed_at TIMESTAMPTZ,
    rollout_batch TEXT NOT NULL DEFAULT 'legacy-foundation',
    publish_status TEXT NOT NULL DEFAULT 'draft',
    source_kind TEXT NOT NULL DEFAULT 'static-generator',
    citations_count INTEGER NOT NULL DEFAULT 0,
    internal_link_count INTEGER NOT NULL DEFAULT 0,
    word_count INTEGER NOT NULL DEFAULT 0,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pseo_generation_manifest_quality_status
        CHECK (quality_status IN ('approved', 'needs_review', 'blocked')),
    CONSTRAINT chk_pseo_generation_manifest_review_status
        CHECK (review_status IN ('not_required', 'pending', 'scheduled', 'approved', 'changes_requested', 'backfill_required')),
    CONSTRAINT chk_pseo_generation_manifest_publish_status
        CHECK (publish_status IN ('draft', 'approved', 'indexed', 'noindex', 'pruned'))
);

CREATE INDEX IF NOT EXISTS idx_pseo_generation_manifest_family_status ON pseo_generation_manifest(page_family, quality_status, publish_status);
CREATE INDEX IF NOT EXISTS idx_pseo_generation_manifest_niche ON pseo_generation_manifest(niche_slug, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_pseo_generation_manifest_batch ON pseo_generation_manifest(rollout_batch, updated_at DESC);

CREATE TABLE IF NOT EXISTS pseo_rollout_batches (
    batch_key TEXT PRIMARY KEY,
    phase TEXT NOT NULL,
    page_count INTEGER NOT NULL DEFAULT 0,
    published_at TIMESTAMPTZ,
    indexing_rate_14d NUMERIC(8,3),
    avg_ctr_14d NUMERIC(8,5),
    bounce_rate_14d NUMERIC(8,3),
    status TEXT NOT NULL DEFAULT 'planned',
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pseo_rollout_batches_status
        CHECK (status IN ('planned', 'published', 'monitoring', 'blocked', 'passed', 'completed'))
);

CREATE INDEX IF NOT EXISTS idx_pseo_rollout_batches_published_at ON pseo_rollout_batches(published_at DESC NULLS LAST, created_at DESC);

CREATE TABLE IF NOT EXISTS pseo_human_reviews (
    id BIGSERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL REFERENCES pseo_generation_manifest(canonical_path) ON DELETE CASCADE,
    reviewer_name TEXT NOT NULL,
    reviewer_role TEXT,
    expertise_area TEXT,
    decision TEXT NOT NULL,
    notes TEXT,
    failure_tags JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pseo_human_reviews_decision
        CHECK (decision IN ('approved', 'changes_requested', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_pseo_human_reviews_path_created ON pseo_human_reviews(canonical_path, created_at DESC);

CREATE TABLE IF NOT EXISTS pseo_feedback_events (
    id BIGSERIAL PRIMARY KEY,
    canonical_path TEXT NOT NULL,
    page_family TEXT,
    response TEXT NOT NULL,
    suggestion TEXT,
    user_agent TEXT,
    ip_hash TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pseo_feedback_events_response
        CHECK (response IN ('helpful', 'not_helpful'))
);

CREATE INDEX IF NOT EXISTS idx_pseo_feedback_events_path_created ON pseo_feedback_events(canonical_path, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_pseo_feedback_events_response_created ON pseo_feedback_events(response, created_at DESC);

CREATE TABLE IF NOT EXISTS seo_growth_runs (
    id BIGSERIAL PRIMARY KEY,
    run_mode TEXT NOT NULL DEFAULT 'autonomous',
    opportunities_count INTEGER NOT NULL DEFAULT 0,
    applied_override_count INTEGER NOT NULL DEFAULT 0,
    applied_page_count INTEGER NOT NULL DEFAULT 0,
    high_confidence_count INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seo_growth_runs_created_at ON seo_growth_runs(created_at DESC);

CREATE TABLE IF NOT EXISTS seo_growth_actions (
    id BIGSERIAL PRIMARY KEY,
    run_id BIGINT REFERENCES seo_growth_runs(id) ON DELETE SET NULL,
    canonical_path TEXT NOT NULL REFERENCES seo_page_inventory(canonical_path) ON DELETE CASCADE,
    search_query TEXT,
    action_type TEXT NOT NULL,
    action_status TEXT NOT NULL DEFAULT 'applied',
    priority_score NUMERIC(10,3) NOT NULL DEFAULT 0,
    proposed_value TEXT,
    evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seo_growth_actions_status
        CHECK (action_status IN ('planned', 'applied', 'skipped'))
);

CREATE INDEX IF NOT EXISTS idx_seo_growth_actions_path_created ON seo_growth_actions(canonical_path, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_seo_growth_actions_run_created ON seo_growth_actions(run_id, created_at DESC);

CREATE OR REPLACE FUNCTION normalize_blog_text(value TEXT)
RETURNS TEXT AS $$
BEGIN
    RETURN NULLIF(regexp_replace(BTRIM(COALESCE(value, '')), '\s+', ' ', 'g'), '');
END;
$$ LANGUAGE plpgsql IMMUTABLE;

CREATE OR REPLACE FUNCTION strip_blog_html(value TEXT)
RETURNS TEXT AS $$
BEGIN
    RETURN normalize_blog_text(
        regexp_replace(
            regexp_replace(
                regexp_replace(COALESCE(value, ''), '<script[\s\S]*?</script>', ' ', 'gi'),
                '<style[\s\S]*?</style>',
                ' ',
                'gi'
            ),
            '<[^>]+>',
            ' ',
            'g'
        )
    );
END;
$$ LANGUAGE plpgsql IMMUTABLE;

CREATE OR REPLACE FUNCTION contains_data_uri(value TEXT)
RETURNS BOOLEAN AS $$
BEGIN
    RETURN COALESCE(value, '') ~* 'data:image/';
END;
$$ LANGUAGE plpgsql IMMUTABLE;

CREATE OR REPLACE FUNCTION truncate_blog_meta_description(value TEXT, max_length INTEGER DEFAULT 158)
RETURNS TEXT AS $$
DECLARE
    normalized TEXT := normalize_blog_text(value);
    snippet TEXT;
    clipped TEXT;
BEGIN
    IF normalized IS NULL THEN
        RETURN NULL;
    END IF;

    IF char_length(normalized) <= max_length THEN
        RETURN normalized;
    END IF;

    snippet := LEFT(normalized, GREATEST(max_length - 3, 1));
    clipped := regexp_replace(snippet, '\s+\S*$', '');

    IF char_length(clipped) < FLOOR((max_length - 3) * 0.6) THEN
        clipped := snippet;
    END IF;

    RETURN RTRIM(clipped) || '...';
END;
$$ LANGUAGE plpgsql IMMUTABLE;

CREATE OR REPLACE FUNCTION normalize_blog_post_fields()
RETURNS TRIGGER AS $$
BEGIN
    NEW.title := normalize_blog_text(NEW.title);
    NEW.seo_title := normalize_blog_text(NEW.seo_title);
    NEW.excerpt := strip_blog_html(NEW.excerpt);
    NEW.category := LOWER(normalize_blog_text(NEW.category));
    NEW.author := COALESCE(normalize_blog_text(NEW.author), 'SEO Toolkit Editorial Team');
    NEW.image := normalize_blog_text(NEW.image);
    NEW.content := COALESCE(NEW.content, '');
    NEW.slug := LOWER(regexp_replace(COALESCE(NEW.slug, ''), '[^a-z0-9]+', '-', 'g'));
    NEW.slug := regexp_replace(NEW.slug, '(^-+|-+$)', '', 'g');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION validate_blog_post_seo()
RETURNS TRIGGER AS $$
DECLARE
    excerpt_meta TEXT;
BEGIN
    IF NEW.title IS NULL OR char_length(NEW.title) < 10 THEN
        RAISE EXCEPTION 'Post title must be at least 10 characters after normalization';
    END IF;

    IF NEW.title ~* '^(article|blog post|post|untitled|new post|sample post)$'
       OR NEW.title ~* '^tax([,&[:space:]]+.*)?article$' THEN
        RAISE EXCEPTION 'Post title is too generic for a canonical article page';
    END IF;

    IF NEW.seo_title IS NOT NULL THEN
        IF char_length(NEW.seo_title) > 66 THEN
            RAISE EXCEPTION 'SEO title must be 66 characters or fewer';
        END IF;

        IF NEW.seo_title ~* '^(article|blog post|post|untitled|new post|sample post)$'
           OR NEW.seo_title ~* '^tax([,&[:space:]]+.*)?article$' THEN
            RAISE EXCEPTION 'SEO title is too generic for a canonical article page';
        END IF;
    END IF;

    IF NEW.excerpt IS NULL OR char_length(NEW.excerpt) < 110 THEN
        RAISE EXCEPTION 'Excerpt must be at least 110 characters to support a high-quality meta description';
    END IF;

    excerpt_meta := truncate_blog_meta_description(NEW.excerpt, 158);
    IF excerpt_meta IS NULL OR char_length(excerpt_meta) < 110 THEN
        RAISE EXCEPTION 'Excerpt does not produce a strong enough meta description';
    END IF;

    IF excerpt_meta ~* '^(lorem ipsum|coming soon|write an excerpt|sample description|description here|read more)\b' THEN
        RAISE EXCEPTION 'Excerpt produces a generic meta description';
    END IF;

    IF NEW.category IS NULL OR NEW.category !~ '^[a-z0-9]+(?:-[a-z0-9]+)*$' THEN
        RAISE EXCEPTION 'Category must be a lowercase slug-like identifier';
    END IF;

    IF NEW.slug IS NULL OR char_length(NEW.slug) < 3 OR char_length(NEW.slug) > 120 OR NEW.slug !~ '^[a-z0-9]+(?:-[a-z0-9]+)*$' THEN
        RAISE EXCEPTION 'Slug must be 3-120 characters and contain only lowercase letters, numbers, and hyphens';
    END IF;

    IF NEW.image IS NOT NULL AND contains_data_uri(NEW.image) THEN
        RAISE EXCEPTION 'Featured image must be an HTTPS URL or a static asset path, not a data URI';
    END IF;

    IF NEW.content IS NULL OR BTRIM(NEW.content) = '' THEN
        RAISE EXCEPTION 'Content cannot be empty';
    END IF;

    IF contains_data_uri(NEW.content) THEN
        RAISE EXCEPTION 'Post content cannot contain inline data URI images';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION audit_blog_post_seo_issues()
RETURNS TABLE (
    post_id INTEGER,
    slug TEXT,
    field_name TEXT,
    issue TEXT
) AS $$
     SELECT issues.post_id, issues.slug, issues.field_name, issues.issue
     FROM (
          SELECT id AS post_id, slug, 'title' AS field_name, 'Post title must be at least 10 characters after normalization' AS issue
          FROM blog_posts
          WHERE normalize_blog_text(title) IS NULL OR char_length(normalize_blog_text(title)) < 10

          UNION ALL

          SELECT id AS post_id, slug, 'title' AS field_name, 'Post title is too generic for a canonical article page' AS issue
          FROM blog_posts
          WHERE normalize_blog_text(title) ~* '^(article|blog post|post|untitled|new post|sample post)$'
              OR normalize_blog_text(title) ~* '^tax([,&[:space:]]+.*)?article$'

          UNION ALL

          SELECT id AS post_id, slug, 'seo_title' AS field_name, 'SEO title must be 66 characters or fewer' AS issue
          FROM blog_posts
          WHERE normalize_blog_text(seo_title) IS NOT NULL AND char_length(normalize_blog_text(seo_title)) > 66

          UNION ALL

          SELECT id AS post_id, slug, 'seo_title' AS field_name, 'SEO title is too generic for a canonical article page' AS issue
          FROM blog_posts
          WHERE normalize_blog_text(seo_title) ~* '^(article|blog post|post|untitled|new post|sample post)$'
              OR normalize_blog_text(seo_title) ~* '^tax([,&[:space:]]+.*)?article$'

          UNION ALL

          SELECT id AS post_id, slug, 'excerpt' AS field_name, 'Excerpt must be at least 110 characters to support a high-quality meta description' AS issue
          FROM blog_posts
          WHERE strip_blog_html(excerpt) IS NULL OR char_length(strip_blog_html(excerpt)) < 110

          UNION ALL

          SELECT id AS post_id, slug, 'excerpt' AS field_name, 'Excerpt does not produce a strong enough meta description' AS issue
          FROM blog_posts
          WHERE truncate_blog_meta_description(strip_blog_html(excerpt), 158) IS NULL
              OR char_length(truncate_blog_meta_description(strip_blog_html(excerpt), 158)) < 110

          UNION ALL

          SELECT id AS post_id, slug, 'excerpt' AS field_name, 'Excerpt produces a generic meta description' AS issue
          FROM blog_posts
          WHERE truncate_blog_meta_description(strip_blog_html(excerpt), 158) ~* '^(lorem ipsum|coming soon|write an excerpt|sample description|description here|read more)\b'

          UNION ALL

          SELECT id AS post_id, slug, 'category' AS field_name, 'Category must be a lowercase slug-like identifier' AS issue
          FROM blog_posts
          WHERE normalize_blog_text(category) IS NULL
              OR LOWER(normalize_blog_text(category)) !~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'

          UNION ALL

          SELECT id AS post_id, slug, 'slug' AS field_name, 'Slug must be 3-120 characters and contain only lowercase letters, numbers, and hyphens' AS issue
          FROM blog_posts
          WHERE normalize_blog_text(slug) IS NULL
              OR char_length(normalize_blog_text(slug)) < 3
              OR char_length(normalize_blog_text(slug)) > 120
              OR LOWER(normalize_blog_text(slug)) !~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'

          UNION ALL

          SELECT id AS post_id, slug, 'image' AS field_name, 'Featured image must not use a data URI' AS issue
          FROM blog_posts
          WHERE contains_data_uri(image)

          UNION ALL

          SELECT id AS post_id, slug, 'content' AS field_name, 'Post content cannot contain inline data URI images' AS issue
          FROM blog_posts
          WHERE contains_data_uri(content)

          UNION ALL

          SELECT id AS post_id, slug, 'content' AS field_name, 'Content cannot be empty' AS issue
          FROM blog_posts
          WHERE content IS NULL OR BTRIM(content) = ''
     ) AS issues
     ORDER BY issues.post_id, issues.field_name, issues.issue;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION assert_blog_post_seo_integrity()
RETURNS VOID AS $$
DECLARE
    issue_summary TEXT;
BEGIN
    SELECT string_agg(format('[id=%s slug=%s field=%s] %s', post_id, COALESCE(slug, ''), field_name, issue), E'\n')
    INTO issue_summary
    FROM (
        SELECT *
        FROM audit_blog_post_seo_issues()
        LIMIT 25
    ) issues;

    IF issue_summary IS NOT NULL THEN
        RAISE EXCEPTION 'Existing blog post SEO integrity violations detected:%', E'\n' || issue_summary;
    END IF;
END;
$$ LANGUAGE plpgsql;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'chk_blog_posts_slug_format'
    ) THEN
        ALTER TABLE blog_posts
        ADD CONSTRAINT chk_blog_posts_slug_format
        CHECK (
            slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'
            AND char_length(slug) BETWEEN 3 AND 120
        );
    END IF;
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'chk_blog_posts_category_format'
    ) THEN
        ALTER TABLE blog_posts
        ADD CONSTRAINT chk_blog_posts_category_format
        CHECK (category ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$');
    END IF;
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'chk_blog_posts_seo_title_length'
    ) THEN
        ALTER TABLE blog_posts
        ADD CONSTRAINT chk_blog_posts_seo_title_length
        CHECK (seo_title IS NULL OR char_length(seo_title) <= 66);
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION set_updated_at_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_normalize_blog_post_fields ON blog_posts;
CREATE TRIGGER trg_normalize_blog_post_fields
BEFORE INSERT OR UPDATE ON blog_posts
FOR EACH ROW
EXECUTE FUNCTION normalize_blog_post_fields();

DROP TRIGGER IF EXISTS trg_validate_blog_post_seo ON blog_posts;
CREATE TRIGGER trg_validate_blog_post_seo
BEFORE INSERT OR UPDATE ON blog_posts
FOR EACH ROW
EXECUTE FUNCTION validate_blog_post_seo();

DROP TRIGGER IF EXISTS trg_set_blog_post_updated_at ON blog_posts;
CREATE TRIGGER trg_set_blog_post_updated_at
BEFORE UPDATE ON blog_posts
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_seo_page_inventory_updated_at ON seo_page_inventory;
CREATE TRIGGER trg_set_seo_page_inventory_updated_at
BEFORE UPDATE ON seo_page_inventory
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_seo_page_metrics_updated_at ON seo_page_metrics;
CREATE TRIGGER trg_set_seo_page_metrics_updated_at
BEFORE UPDATE ON seo_page_metrics
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_auto_article_generation_runs_updated_at ON auto_article_generation_runs;
CREATE TRIGGER trg_set_auto_article_generation_runs_updated_at
BEFORE UPDATE ON auto_article_generation_runs
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_article_backlog_manifest_updated_at ON article_backlog_manifest;
CREATE TRIGGER trg_set_article_backlog_manifest_updated_at
BEFORE UPDATE ON article_backlog_manifest
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_article_rollout_batches_updated_at ON article_rollout_batches;
CREATE TRIGGER trg_set_article_rollout_batches_updated_at
BEFORE UPDATE ON article_rollout_batches
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_pseo_generation_manifest_updated_at ON pseo_generation_manifest;
CREATE TRIGGER trg_set_pseo_generation_manifest_updated_at
BEFORE UPDATE ON pseo_generation_manifest
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

DROP TRIGGER IF EXISTS trg_set_pseo_rollout_batches_updated_at ON pseo_rollout_batches;
CREATE TRIGGER trg_set_pseo_rollout_batches_updated_at
BEFORE UPDATE ON pseo_rollout_batches
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();
