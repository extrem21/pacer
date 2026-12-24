CREATE TABLE trial (
  trial_id     int PRIMARY KEY,
  version      text NOT NULL,
  fault        text NOT NULL,
  machine_id   int  NOT NULL,  -- the machine that was slowed down
  injected_at  double precision NOT NULL,  -- seconds since the trial began
  flagged_at   double precision,  -- null if it was missed
  false_alarms int  NOT NULL
);

CREATE TABLE job_record (
  trial_id   int  NOT NULL REFERENCES trial,
  job_id     int  NOT NULL,
  job_type   text NOT NULL,
  machine_id int  NOT NULL,
  started_at double precision NOT NULL,
  ended_at   double precision NOT NULL CHECK (ended_at > started_at),
  PRIMARY KEY (trial_id, job_id)
);
CREATE INDEX ON job_record (job_type, machine_id);
