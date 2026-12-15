-- Tullu three-axis vibration support.
-- Existing vibration column remains for backward compatibility.
ALTER TABLE sensor_data
    ADD COLUMN vibration_x FLOAT NULL,
    ADD COLUMN vibration_y FLOAT NULL,
    ADD COLUMN vibration_z FLOAT NULL;
