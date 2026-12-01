# Architecture decisions — v0.1

## Decision 001: read-only discovery first

The first milestone only reads Linux-provided inventory and writes its own local database. It must not mutate host state. This keeps the initial privilege and failure surface small.

## Decision 002: snapshots are evidence, not diagnoses

A device appearing or disappearing is a detected difference, not proof that an update caused a fault. v0.1 reports inventory deltas only. Later versions may attach test results and related system changes with explicit confidence levels.

## Decision 003: separate core from distribution adapters

The snapshot model and comparison engine do not call Fedora-specific tooling. A future adapter can collect deployment metadata from rpm-ostree/bootc without changing the inventory schema.

## Data sensitivity

Hostnames and hardware IDs may be identifying. Data remains local. The user controls database location and deletion.
