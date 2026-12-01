use crate::{model::Snapshot, regression::RegressionReport};
use serde::Serialize;
use anyhow::Result;
use rusqlite::{params, Connection, OptionalExtension};
use std::path::Path;

#[derive(Serialize)]
pub struct HistoryEntry {
    id: i64,
    kind: String,
    baseline_id: Option<i64>,
    captured_at: String,
    data: serde_json::Value,
}

pub struct Store {
    conn: Connection,
}

impl Store {
    pub fn open(path: &Path) -> Result<Self> {
        let conn = Connection::open(path)?;
        conn.pragma_update(None, "journal_mode", "WAL")?;
        conn.pragma_update(None, "foreign_keys", "ON")?;
        conn.execute_batch(
            "CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                captured_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_snapshots_captured_at
            ON snapshots(captured_at);
            CREATE TABLE IF NOT EXISTS checks (
                id INTEGER PRIMARY KEY,
                baseline_id INTEGER NOT NULL REFERENCES snapshots(id),
                captured_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );"
        )?;
        Ok(Self { conn })
    }

    pub fn save_snapshot(&self, snapshot: &Snapshot) -> Result<i64> {
        let payload = serde_json::to_string(snapshot)?;
        self.conn.execute(
            "INSERT INTO snapshots (captured_at, payload_json) VALUES (?1, ?2)",
            params![snapshot.captured_at.to_rfc3339(), payload],
        )?;
        Ok(self.conn.last_insert_rowid())
    }

    pub fn latest_snapshot(&self) -> Result<Option<(i64, Snapshot)>> {
        let row: Option<(i64, String)> = self.conn.query_row(
            "SELECT id, payload_json FROM snapshots ORDER BY id DESC LIMIT 1",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        ).optional()?;
        row.map(|(id, json)| Ok((id, serde_json::from_str(&json)?))).transpose()
    }

    pub fn save_check(&self, baseline_id: i64, current: &Snapshot, report: &RegressionReport) -> Result<()> {
        self.conn.execute(
            "INSERT INTO checks (baseline_id, captured_at, payload_json) VALUES (?1, ?2, ?3)",
            params![baseline_id, current.captured_at.to_rfc3339(), serde_json::to_string(report)?],
        )?;
        Ok(())
    }

    pub fn history(&self) -> Result<Vec<HistoryEntry>> {
        let mut query = self.conn.prepare(
            "SELECT id, 'snapshot' AS kind, NULL, captured_at, payload_json FROM snapshots
             UNION ALL
             SELECT id, 'check', baseline_id, captured_at, payload_json FROM checks
             ORDER BY captured_at, kind DESC, id",
        )?;
        let mut rows = query.query([])?;
        let mut history = Vec::new();
        while let Some(row) = rows.next()? {
            let payload: String = row.get(4)?;
            history.push(HistoryEntry {
                id: row.get(0)?,
                kind: row.get(1)?,
                baseline_id: row.get(2)?,
                captured_at: row.get(3)?,
                data: serde_json::from_str(&payload)?,
            });
        }
        Ok(history)
    }
}
