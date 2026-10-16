# cbdoo-pipeline handover docs: index

Written on 2026-10-16 for the handover of Saad's work to CBDOO. This folder documents the
**whole** `cbdoo-pipeline` repository: the automated order-line design project and the live
packing station. The live station also has its own, deeper set in [../station/](../station/README.md);
these pages summarise it and link there instead of repeating it.

All facts are taken from files in this repo, its git history, the offline `_HANDOVER` package and
Saad's session notes. Paths are written relative to the repo root (for example
`software/cbdoo/api.py`). "Unverified" means no source confirmed it.

> **Before anything else:** the repo's default branch `main` is not the live code. Run
> `git checkout setup3/integration`. See [deploy.md](deploy.md#branches-and-versions).

## The files in this folder

| File | What it answers |
|---|---|
| [overview.md](overview.md) | What this is, for whom, what is live, who is who, the history from July to October 2026 |
| [architecture.md](architecture.md) | Components, runtime topology, data flows (Mermaid), external services, storage and data model, for the station and for the line design |
| [codebase.md](codebase.md) | Folder by folder and module by module, conventions, recipes for common changes, tests |
| [setup.md](setup.md) | A development machine from zero, Windows first |
| [deploy.md](deploy.md) | How code reaches the bench laptop: branches, build, Setup, install, verify, rollback; other deploy targets |
| [operations.md](operations.md) | Day-to-day running as numbered procedures, monitoring, backups, renewals, the feedback loop |
| [troubleshooting.md](troubleshooting.md) | Symptom, likely cause, how to confirm, fix |
| [configuration.md](configuration.md) | Every config file, key, env var, secret file and external account |
| [decisions.md](decisions.md) | Key design decisions and why, known limitations, open work |

No file was merged: the repo is large enough for the full set.

Related, outside this folder:

- [../../AGENTS.md](../../AGENTS.md): the short entry point (commands, map, gotchas, glossary).
- `HANDOVER.md` at the repo root, on branch `main` only (`git show main:HANDOVER.md`): Saad's
  handover of 2026-10-13, with the secrets inventory and open questions. Some of its status lines
  are superseded by these docs (for example the installed Setup and the Catherine link).
- [../station/README.md](../station/README.md): the station docs (hardware, operator guide, remote
  access, IT runbook, architecture, codebase, development, configuration, troubleshooting, FAQ).

## Reading order by role

### Manager (Michal, Lukas)

1. [overview.md](overview.md): what exists, what is live, what is only on paper.
2. [operations.md](operations.md): what has to happen every day and what to watch.
3. [../station/remote-access.md](../station/remote-access.md): how Catherine's link works and how to
   bring it back (the 2026-10-16 incident).
4. [../station/hardware.md](../station/hardware.md): how the tablet, scanner, pedal, cameras and
   printers connect to the laptop.
5. [configuration.md](configuration.md#external-accounts): which external accounts the station needs
   and whose name they are in today (several are Saad's personal accounts and must move).
6. [decisions.md](decisions.md#open-work): what is still open.

### Operator (packers at the bench)

1. [../station/operator-guide.md](../station/operator-guide.md) (the French one-page guide is
   `docs/EXPEDITION_OPERATOR_GUIDE_FR.md`).
2. [../station/faq.md](../station/faq.md).
3. [troubleshooting.md](troubleshooting.md) only for the "what you see" column.

### IT person on site (or by AnyDesk)

1. [../station/it-runbook.md](../station/it-runbook.md).
2. [operations.md](operations.md): restart, Catherine's link, keys, network, Setup install.
3. [deploy.md](deploy.md): building and installing a new Setup, rollback.
4. [troubleshooting.md](troubleshooting.md).

### Developer taking over

1. [overview.md](overview.md), then [architecture.md](architecture.md).
2. [setup.md](setup.md): get the tests green on your machine first.
3. [codebase.md](codebase.md), then [../station/codebase.md](../station/codebase.md) and
   [../station/development.md](../station/development.md).
4. [configuration.md](configuration.md) and [deploy.md](deploy.md).
5. [decisions.md](decisions.md) before changing anything that looks odd: most oddities are deliberate
   and dated in a code comment.
6. `feedback/TRACKER.md` (not in git): the live to-do list. The copy in the `_HANDOVER` zip stops on
   the morning of 2026-10-13; the current one (rows up to T47) is only in Saad's working copy. See
   `AGENTS.md`, "The offline package is a 13 October snapshot".

### AI coding agent

1. [../../AGENTS.md](../../AGENTS.md) (rules and gotchas are binding).
2. [codebase.md](codebase.md) for where things are, [configuration.md](configuration.md) for what must
   never be committed.
3. Read the module's own docstring and the dated comments before editing it: they record why each
   rule exists.
4. Run the tests listed in [setup.md](setup.md#4-run-the-tests) before and after any change.

## Who wrote what

The code, designs and these docs were produced by Saad Labri (GitHub `SaadLab06`) with Claude Code
between July and October 2026. All 157 commits on `setup3/integration` are his (authors "SaadLab06"
and "Saad Labri"). The first commit (ba5a0f8, 2026-09-09) imports all earlier design work in one go,
so July and August history is dated by the files themselves, not by git.
