-- Fresh schema for LEMS. IDs of labs in the API are stable lab_code values.
CREATE TABLE IF NOT EXISTS users (
  user_id INTEGER PRIMARY KEY,
  username VARCHAR(48) NOT NULL UNIQUE,
  user_role VARCHAR(12) NOT NULL CHECK (user_role IN ('admin','teacher'))
);
CREATE TABLE IF NOT EXISTS labs (
  lab_id INTEGER PRIMARY KEY,
  lab_code VARCHAR(20) NOT NULL UNIQUE,
  lab_name VARCHAR(60) NOT NULL,
  building VARCHAR(60) NOT NULL
);
CREATE TABLE IF NOT EXISTS user_labs (
  user_id INTEGER NOT NULL,
  lab_id INTEGER NOT NULL,
  PRIMARY KEY (user_id,lab_id),
  FOREIGN KEY (user_id) REFERENCES users(user_id),
  FOREIGN KEY (lab_id) REFERENCES labs(lab_id)
);
CREATE TABLE IF NOT EXISTS devices (
  device_id VARCHAR(32) PRIMARY KEY,
  lab_id INTEGER NOT NULL,
  device_name VARCHAR(32) NOT NULL,
  enabled INTEGER NOT NULL CHECK (enabled IN (0,1)),
  FOREIGN KEY (lab_id) REFERENCES labs(lab_id)
);
CREATE TABLE IF NOT EXISTS metrics (
  metric_id INTEGER PRIMARY KEY,
  metric_code VARCHAR(32) NOT NULL UNIQUE,
  metric_name VARCHAR(32) NOT NULL,
  unit VARCHAR(16) NOT NULL
);
CREATE TABLE IF NOT EXISTS monitoring_tasks (
  task_id INTEGER PRIMARY KEY AUTO_INCREMENT,
  device_id VARCHAR(32) NOT NULL,
  metric_id INTEGER NOT NULL,
  interval_s INTEGER NOT NULL DEFAULT 60 CHECK (interval_s > 0),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  last_ms BIGINT,
  UNIQUE (device_id,metric_id),
  FOREIGN KEY (device_id) REFERENCES devices(device_id),
  FOREIGN KEY (metric_id) REFERENCES metrics(metric_id)
);
CREATE TABLE IF NOT EXISTS alarm_rules (
  rule_id INTEGER PRIMARY KEY AUTO_INCREMENT,
  task_id INTEGER NOT NULL UNIQUE,
  upper_limit DOUBLE NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  FOREIGN KEY (task_id) REFERENCES monitoring_tasks(task_id)
);
CREATE TABLE IF NOT EXISTS alarm_events (
  event_id INTEGER PRIMARY KEY AUTO_INCREMENT,
  rule_id INTEGER NOT NULL,
  triggered_at BIGINT NOT NULL,
  measured_value DOUBLE NOT NULL,
  threshold_at_event DOUBLE NOT NULL,
  recovered_at BIGINT,
  confirmed_by INTEGER,
  confirmed_at BIGINT,
  closed_by INTEGER,
  closed_at BIGINT,
  handling_note VARCHAR(500) NOT NULL DEFAULT '',
  UNIQUE (rule_id,triggered_at),
  FOREIGN KEY (rule_id) REFERENCES alarm_rules(rule_id),
  FOREIGN KEY (confirmed_by) REFERENCES users(user_id),
  FOREIGN KEY (closed_by) REFERENCES users(user_id),
  CHECK (measured_value > threshold_at_event),
  CHECK (recovered_at IS NULL OR recovered_at >= triggered_at),
  CHECK (confirmed_at IS NULL OR confirmed_at >= triggered_at),
  CHECK ((confirmed_at IS NULL) = (confirmed_by IS NULL)),
  CHECK ((closed_at IS NULL) = (closed_by IS NULL)),
  CHECK (closed_at IS NULL OR (recovered_at IS NOT NULL AND confirmed_at IS NOT NULL
      AND closed_at >= recovered_at AND closed_at >= confirmed_at AND LENGTH(TRIM(handling_note)) > 0))
);
