-- AQI Pipeline schema
-- Run once: psql -U postgres -d aqi_pipeline -f sql/schema.sql
-- (create the database first: createdb -U postgres aqi_pipeline)

CREATE TABLE IF NOT EXISTS dim_city (
    city_id        SERIAL PRIMARY KEY,
    city_name      VARCHAR(100) NOT NULL,
    state_name     VARCHAR(100) NOT NULL,
    waqi_id        VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fact_aqi_reading (
    reading_id              BIGSERIAL PRIMARY KEY,
    city_id                 INTEGER NOT NULL REFERENCES dim_city(city_id),
    extracted_at            TIMESTAMP NOT NULL,
    station_reading_time    TIMESTAMP,
    overall_aqi             INTEGER,
    aqi_category             VARCHAR(50),
    pm25                    DOUBLE PRECISION,
    pm10                    DOUBLE PRECISION,
    no2                     DOUBLE PRECISION,
    so2                     DOUBLE PRECISION,
    co                      DOUBLE PRECISION,
    o3                      DOUBLE PRECISION,
    missing_pollutant_count INTEGER,
    dominant_pollutant      VARCHAR(20),
    is_data_quality_flag    BOOLEAN,
    ingestion_date          DATE,
    loaded_at               TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_city_time
    ON fact_aqi_reading (city_id, extracted_at DESC);

CREATE INDEX IF NOT EXISTS idx_fact_ingestion_date
    ON fact_aqi_reading (ingestion_date);

-- Prevent exact duplicate loads (same city, same extraction run)
CREATE UNIQUE INDEX IF NOT EXISTS uq_city_extracted
    ON fact_aqi_reading (city_id, extracted_at);
