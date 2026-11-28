PRAGMA foreign_keys = ON;
CREATE TABLE member(member_id INTEGER PRIMARY KEY, channel TEXT NOT NULL);
CREATE TABLE enrollment(member_id INTEGER PRIMARY KEY REFERENCES member, program TEXT NOT NULL, start_day INTEGER NOT NULL);
CREATE TABLE eligibility(member_id INTEGER REFERENCES member, from_day INTEGER NOT NULL, until_day INTEGER NOT NULL CHECK(until_day>from_day), PRIMARY KEY(member_id,from_day));
CREATE TABLE engagement(event_id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES member, event_day INTEGER NOT NULL, kind TEXT NOT NULL);
CREATE TABLE period(age INTEGER PRIMARY KEY);
INSERT INTO period VALUES (0),(1),(2),(3),(4),(5);
