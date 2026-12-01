mod confidence;
mod deployment;
mod diagnostics;
mod inventory;
mod model;
mod regression;
mod store;

use anyhow::{Context, Result};
use clap::{Parser, Subcommand};
use std::path::PathBuf;

#[derive(Debug, Parser)]
#[command(name = "cupik-reliabilityd", version, about = "CUPIK OS read-only reliability prototype")]
struct Cli {
    /// SQLite database path (used by snapshot/check).
    #[arg(long, global = true, default_value = "./cupik-reliability.sqlite")]
    db: PathBuf,

    #[command(subcommand)]
    command: Command,
}

#[derive(Debug, Subcommand)]
enum Command {
    /// Discover hardware and print the inventory as JSON; does not write to disk.
    Inventory,
    /// Discover hardware and persist a timestamped baseline snapshot.
    Snapshot,
    /// Compare current hardware and software with the most recent saved snapshot.
    Check {
        /// Show a readable Polish summary instead of JSON.
        #[arg(long)]
        summary: bool,
    },
    /// List baseline snapshots and previous checks as JSON.
    History,
}

fn main() -> Result<()> {
    let cli = Cli::parse();

    match cli.command {
        Command::Inventory => {
            let snapshot = inventory::collect()?;
            println!("{}", serde_json::to_string_pretty(&snapshot)?);
        }
        Command::Snapshot => {
            let snapshot = inventory::collect()?;
            let db = store::Store::open(&cli.db)
                .with_context(|| format!("opening database {}", cli.db.display()))?;
            let id = db.save_snapshot(&snapshot)?;
            println!("Saved snapshot #{id} to {}", cli.db.display());
            println!("Detected {} devices.", snapshot.devices.len());
        }
        Command::History => {
            let db = store::Store::open(&cli.db)?;
            println!("{}", serde_json::to_string_pretty(&db.history()?)?);
        }
        Command::Check { summary } => {
            let current = inventory::collect()?;
            let db = store::Store::open(&cli.db)
                .with_context(|| format!("opening database {}", cli.db.display()))?;
            let (baseline_id, previous) = db.latest_snapshot()?
                .context("no baseline exists; run `cupik-reliabilityd snapshot` first")?;
            let report = regression::compare(&previous, &current);
            db.save_check(baseline_id, &current, &report)?;
            if summary {
                print!("{}", report.summary_pl());
            } else {
                println!("{}", serde_json::to_string_pretty(&report)?);
            }
            if report.has_changes() {
                std::process::exit(2);
            }
        }
    }

    Ok(())
}
