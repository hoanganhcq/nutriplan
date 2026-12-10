-- Apply manually to the selected MySQL database AFTER backup and schema review.
-- Baseline: origin/main schema. Do not run automatically during application startup.
-- Nullable, additive column: existing gram-based meals remain unchanged.
-- If already applied by migrate_e2e, do not run this statement again.
ALTER TABLE MEAL_ITEM ADD COLUMN reference_servings DECIMAL(6,2) NULL;
