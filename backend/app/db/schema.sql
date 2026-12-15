CREATE TABLE IF NOT EXISTS SESSION (
    session_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS HOUSEHOLD (
    household_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    session_id INTEGER NOT NULL,
    name VARCHAR(100) NOT NULL,
    INDEX idx_household_session (session_id),
    FOREIGN KEY (session_id) REFERENCES SESSION(session_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ACCOUNT (
    account_id INT AUTO_INCREMENT PRIMARY KEY,
    household_id INT NOT NULL,
    username VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    display_name VARCHAR(100) NULL,
    email VARCHAR(255) NULL,
    phone_number VARCHAR(20) NULL UNIQUE,
    role VARCHAR(20) NOT NULL DEFAULT 'owner',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    failed_login_count INT NOT NULL DEFAULT 0,
    locked_until DATETIME NULL,
    last_login_at DATETIME NULL,
    policy_version_accepted VARCHAR(30) NULL,
    terms_accepted_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_account_username UNIQUE (username),
    CONSTRAINT uq_account_household UNIQUE (household_id),
    CONSTRAINT uq_account_email UNIQUE (email),
    CONSTRAINT fk_ACCOUNT_HOUSEHOLD FOREIGN KEY (household_id)
        REFERENCES HOUSEHOLD(household_id) ON DELETE CASCADE,
    CONSTRAINT chk_account_role CHECK (role IN ('owner','member'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS MEMBER (
    member_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    household_id INTEGER NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    age INTEGER,
    sex VARCHAR(20),
    weight_kg DECIMAL(5,2),
    height_cm DECIMAL(5,2),
    health_conditions TEXT,
    allergies TEXT,
    preferences TEXT,
    energy_target_kcal INTEGER,
    texture_requirements VARCHAR(20),
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    profile_version INTEGER NOT NULL DEFAULT 1,
    INDEX idx_member_household (household_id),
    FOREIGN KEY (household_id) REFERENCES HOUSEHOLD(household_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS FOOD_ITEM (
    vietfood_food_id VARCHAR(80) UNIQUE,
    food_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    category VARCHAR(50),
    kcal_per_100g DECIMAL(8,2),
    protein_per_100g DECIMAL(8,2),
    carb_per_100g DECIMAL(8,2),
    fat_per_100g DECIMAL(8,2),
    source_name VARCHAR(150),
    source_url TEXT,
    entity_type VARCHAR(20) NOT NULL DEFAULT 'DISH',
    aliases TEXT,
    default_portion_g DECIMAL(8,2),
    sugar_per_100g DECIMAL(8,2),
    fiber_per_100g DECIMAL(8,2),
    sodium_mg_per_100g DECIMAL(8,2),
    potassium_mg_per_100g DECIMAL(8,2),
    phosphorus_mg_per_100g DECIMAL(8,2),
    ingredients TEXT,
    allergen_codes TEXT,
    allergen_verified BOOLEAN NOT NULL DEFAULT FALSE,
    texture VARCHAR(20),
    cooking_effort VARCHAR(20),
    INDEX idx_food_item_category_food (category, food_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MEAL (
    meal_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    household_id INTEGER NOT NULL,
    created_by_member_id INTEGER,
    eaten_at DATETIME NOT NULL,
    image_path TEXT,
    status VARCHAR(30) DEFAULT 'pending',
    meal_type VARCHAR(30),
    revision INTEGER NOT NULL DEFAULT 1,
    image_count INTEGER NOT NULL DEFAULT 0,
    image_digests JSON,
    is_estimate BOOLEAN NOT NULL DEFAULT TRUE,
    warnings TEXT,
    recognition_json JSON,
    confirmed_at DATETIME,
    note TEXT,
    INDEX idx_meal_household_eaten_at (household_id, eaten_at),
    INDEX idx_meal_status_eaten (status, eaten_at),
    FOREIGN KEY (household_id) REFERENCES HOUSEHOLD(household_id),
    FOREIGN KEY (created_by_member_id) REFERENCES MEMBER(member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MEAL_REVISION_HISTORY (
    revision_id INT AUTO_INCREMENT PRIMARY KEY,
    meal_id INT NOT NULL,
    revision_no INT NOT NULL,
    action VARCHAR(30) NOT NULL,
    snapshot_json JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_MEAL_REVISION_MEAL FOREIGN KEY (meal_id)
        REFERENCES MEAL(meal_id) ON DELETE CASCADE,
    CONSTRAINT unique_meal_revision UNIQUE (meal_id, revision_no)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS MEAL_ITEM (
    meal_item_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    meal_id INTEGER NOT NULL,
    food_id INTEGER NOT NULL,
    estimated_weight_g DECIMAL(8,2),
    confirmed_weight_g DECIMAL(8,2),
    reference_servings DECIMAL(6,2),
    image_regions JSON,
    seasoning TEXT,
    confidence DECIMAL(4,3),
    INDEX idx_meal_item_meal (meal_id),
    FOREIGN KEY (meal_id) REFERENCES MEAL(meal_id),
    FOREIGN KEY (food_id) REFERENCES FOOD_ITEM(food_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS VISION_LABEL_FEEDBACK (
    recognition_id INT AUTO_INCREMENT PRIMARY KEY,
    meal_id INT NOT NULL,
    meal_item_id INT NULL UNIQUE,
    session_id INT NOT NULL,
    session_fingerprint CHAR(64) NULL,
    model_version CHAR(64) NOT NULL,
    class_id SMALLINT UNSIGNED NOT NULL,
    selected_at DATETIME NULL,
    review_after DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_food_id INT NULL,
    decision VARCHAR(20) NULL,
    INDEX idx_vision_feedback_review (decision, review_after),
    INDEX idx_vision_feedback_model (model_version, class_id, decision),
    FOREIGN KEY (meal_id) REFERENCES MEAL(meal_id) ON DELETE CASCADE,
    FOREIGN KEY (session_id) REFERENCES SESSION(session_id),
    CHECK (decision IS NULL OR decision IN ('accepted', 'needs_review'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ASSESSMENT (
    assessment_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    meal_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    suitability_level VARCHAR(30) NOT NULL,
    explanation TEXT,
    suggestion_text TEXT,
    created_at DATETIME NOT NULL,
    meal_revision INTEGER NOT NULL DEFAULT 1,
    profile_version INTEGER NOT NULL DEFAULT 1,
    ruleset_version VARCHAR(30),
    reasons TEXT,
    UNIQUE (meal_id, member_id),
    INDEX idx_assessment_member (member_id),
    FOREIGN KEY (meal_id) REFERENCES MEAL(meal_id),
    FOREIGN KEY (member_id) REFERENCES MEMBER(member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MENU_PLAN (
    menu_plan_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    member_id INTEGER NOT NULL,
    start_date DATE NOT NULL,
    duration_days INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(30) DEFAULT 'draft',
    revision INTEGER NOT NULL DEFAULT 1,
    validation_json TEXT,
    soft_score_json TEXT,
    generation_json TEXT,
    soft_score DECIMAL(5,2),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_menu_plan_member_start_date (member_id, start_date),
    FOREIGN KEY (member_id) REFERENCES MEMBER(member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MENU_ITEM (
    menu_item_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    menu_plan_id INTEGER NOT NULL,
    food_id INTEGER NOT NULL,
    meal_type VARCHAR(30) NOT NULL,
    portion_g DECIMAL(8,2),
    day_index TINYINT NOT NULL DEFAULT 1,
    locked BOOLEAN NOT NULL DEFAULT FALSE,
    INDEX idx_menu_item_menu_plan (menu_plan_id),
    FOREIGN KEY (menu_plan_id) REFERENCES MENU_PLAN(menu_plan_id),
    FOREIGN KEY (food_id) REFERENCES FOOD_ITEM(food_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MENU_PLAN_REVISION_HISTORY (
    menu_plan_id INTEGER NOT NULL,
    revision INTEGER NOT NULL,
    snapshot_json MEDIUMTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (menu_plan_id, revision),
    FOREIGN KEY (menu_plan_id) REFERENCES MENU_PLAN(menu_plan_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS CONSENT (
    household_id INTEGER NOT NULL,
    consent_type VARCHAR(50) NOT NULL,
    granted BOOLEAN NOT NULL,
    policy_version VARCHAR(30) NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (household_id, consent_type),
    FOREIGN KEY (household_id) REFERENCES HOUSEHOLD(household_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS CONSENT_HISTORY (
    consent_history_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    household_id INTEGER NOT NULL,
    consent_type VARCHAR(50) NOT NULL,
    granted BOOLEAN NOT NULL,
    policy_version VARCHAR(30) NOT NULL,
    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_consent_history_household (household_id, changed_at),
    FOREIGN KEY (household_id) REFERENCES HOUSEHOLD(household_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MEAL_MEMBER (
    meal_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (meal_id, member_id),
    INDEX idx_meal_member_member (member_id),
    FOREIGN KEY (meal_id) REFERENCES MEAL(meal_id),
    FOREIGN KEY (member_id) REFERENCES MEMBER(member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS NUTRITION_RULE (
    rule_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    rule_type VARCHAR(50) NOT NULL,
    subject VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    ruleset_version VARCHAR(30) NOT NULL,
    source_name VARCHAR(150) NOT NULL,
    source_url TEXT NOT NULL,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    INDEX idx_rule_active_verified (active, verified, rule_type, subject),
    UNIQUE KEY uq_rule_version (rule_type, subject, ruleset_version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS RULE_SOURCE (
    source_id INT AUTO_INCREMENT PRIMARY KEY,
    organization VARCHAR(200) NOT NULL,
    title VARCHAR(300) NOT NULL,
    published_year SMALLINT,
    applicability VARCHAR(300),
    source_url TEXT,
    updated_at DATE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS HEALTH_RULE (
    rule_id INT AUTO_INCREMENT PRIMARY KEY,
    rule_code VARCHAR(80) NOT NULL UNIQUE,
    condition_code VARCHAR(20) NOT NULL,
    nutrient VARCHAR(30) NOT NULL,
    scope VARCHAR(10) NOT NULL,
    operator VARCHAR(5) NOT NULL,
    threshold DECIMAL(10,2) NOT NULL,
    unit VARCHAR(10) NOT NULL,
    severity VARCHAR(10) NOT NULL,
    source_id INT,
    version VARCHAR(20) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    rationale TEXT,
    change_log TEXT,
    INDEX idx_health_rule_enabled_filter
        (enabled, condition_code, nutrient, scope),
    CONSTRAINT fk_HEALTH_RULE_SOURCE FOREIGN KEY (source_id)
        REFERENCES RULE_SOURCE(source_id) ON DELETE RESTRICT,
    CONSTRAINT chk_rule_severity CHECK (severity IN ('YELLOW', 'RED')),
    CONSTRAINT chk_rule_enabled_has_source
        CHECK (enabled = FALSE OR source_id IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS USAGE_EVENT (
    event_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    session_id INTEGER NOT NULL,
    study_session_id VARCHAR(64) NOT NULL,
    participant_id VARCHAR(5) NOT NULL,
    event_type VARCHAR(30) NOT NULL,
    task VARCHAR(30),
    occurred_at DATETIME(6) NOT NULL,
    meta_json JSON NOT NULL,
    received_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX idx_usage_event_session_time (session_id, occurred_at),
    INDEX idx_usage_event_study_task (study_session_id, participant_id, task, occurred_at),
    FOREIGN KEY (session_id) REFERENCES SESSION(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS DEMO_DATASET (
    dataset_key VARCHAR(64) PRIMARY KEY,
    household_id INTEGER UNIQUE,
    FOREIGN KEY (household_id) REFERENCES HOUSEHOLD(household_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS VISION_TRAINING_SAMPLE (
    sample_id INT AUTO_INCREMENT PRIMARY KEY,
    meal_id INT NOT NULL,
    session_id INT NOT NULL,
    household_id INT NOT NULL,
    provider_used VARCHAR(40) NOT NULL,
    model_version VARCHAR(80) NOT NULL,
    image_sha256 CHAR(64) NULL,
    image_relpath VARCHAR(255) NULL,
    label_relpath VARCHAR(255) NULL,
    verdict VARCHAR(30) NOT NULL,
    user_rating TINYINT UNSIGNED NOT NULL,
    annotations_json JSON NOT NULL,
    comment VARCHAR(500) NULL,
    exported_yolo_boxes INT NOT NULL DEFAULT 0,
    exported_portion_items INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_vision_sample_meal (meal_id, created_at),
    INDEX idx_vision_sample_verdict (verdict, provider_used),
    FOREIGN KEY (meal_id) REFERENCES MEAL(meal_id) ON DELETE CASCADE,
    FOREIGN KEY (session_id) REFERENCES SESSION(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS CONTINUOUS_LEARNING_LABEL (
    sample_id CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    annotation_json JSON NOT NULL,
    review_image MEDIUMBLOB NULL,
    review_status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    review_after DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at DATETIME NULL,
    review_model VARCHAR(80) NULL,
    review_reason VARCHAR(100) NULL,
    created_at DATETIME NOT NULL,
    needs_export BOOLEAN NOT NULL DEFAULT TRUE,
    INDEX idx_learning_export (needs_export),
    INDEX idx_learning_review (review_status, needs_export, review_after)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
