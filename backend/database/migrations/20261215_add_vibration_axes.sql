-- Add Tullu's three independent ADXL345 acceleration RMS channels.
-- Safe for the existing database: preserves the legacy vibration column and data.
ALTER TABLE sensor_data
    ADD COLUMN vibration_x FLOAT NULL,
    ADD COLUMN vibration_y FLOAT NULL,
    ADD COLUMN vibration_z FLOAT NULL;
