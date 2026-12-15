-- Tullu ESP32 telemetry migration.
-- Run once against the existing predictive_maintenance database.
-- Existing rows and legacy vibration column are preserved.
ALTER TABLE sensor_data
    ADD COLUMN vibration_x FLOAT NULL,
    ADD COLUMN vibration_y FLOAT NULL,
    ADD COLUMN vibration_z FLOAT NULL;
