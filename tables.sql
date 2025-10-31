CREATE TABLE feeder_data (
    Sub_Station_Name VARCHAR(255),
    Circle_Name VARCHAR(255),
    Feeder_33Kv_Name VARCHAR(255),
    Feeder_11Kv_Name VARCHAR(255),
    DT_Name VARCHAR(255),
    Switch_Gear_Name VARCHAR(255),
    HT_Consumer_Name VARCHAR(255),
    Contract_Demand_KVA INT,
    Location VARCHAR(255),
    Codes VARCHAR(255),
    FM VARCHAR(255)
);


CREATE TABLE feeder_interruption (
    row_id INT AUTO_INCREMENT PRIMARY KEY,
    circle_name VARCHAR(255),
    intake_point VARCHAR(255),
    interruption_reason_code VARCHAR(500),
    feeder_name VARCHAR(255),
    start_timestamp DATETIME(6),
    end_timestamp DATETIME(6),
    outage_kwh DECIMAL(18,4),
    outage_kwh_restoration DECIMAL(18,4),
    affected_consumer_count BIGINT,
    total_consumer BIGINT,
    sub_reasons TEXT,
    remarks TEXT,
    duration_interruption_min INT GENERATED ALWAYS AS (TIMESTAMPDIFF(MINUTE, start_timestamp, end_timestamp)) STORED,
    created DATETIME(6),
    interruption_date DATE GENERATED ALWAYS AS (DATE(start_timestamp)) STORED,
    feeder_code VARCHAR(300),
    created_by VARCHAR(100),
    interruption_category VARCHAR(255)
) ;

CREATE TABLE power_generation (
    generation_date DATE,
    generation_kwh DECIMAL(18,8),
    auxilary_kwh DECIMAL(18,11),
    coal_consumption DECIMAL(18,2),
    heat_rate DECIMAL(18,8),
    row_id INT AUTO_INCREMENT PRIMARY KEY,
    created DATETIME(6),
    created_by VARCHAR(100)
);

CREATE TABLE source_outage (
    circle_name VARCHAR(255),
    utility_name VARCHAR(255),
    intake_point VARCHAR(255),
    failure_type VARCHAR(500),
    start_timestamp DATETIME(6),
    end_timestamp DATETIME(6),
    remarks TEXT,
    row_id INT AUTO_INCREMENT PRIMARY KEY,
    created DATETIME(6),
    source_bulk VARCHAR(500),
    outage_min INT GENERATED ALWAYS AS (TIMESTAMPDIFF(MINUTE, start_timestamp, end_timestamp)) VIRTUAL,
    created_by VARCHAR(100)
);

CREATE TABLE prepaid_billing (
    row_id INT AUTO_INCREMENT PRIMARY KEY,
    year VARCHAR(5),
    month VARCHAR(5),
    billing_mu DECIMAL(18,4),
    amount DECIMAL(18,2),
    created DATETIME(6)
);
