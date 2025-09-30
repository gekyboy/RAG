# Ticket Management System

## Overview

This directory manages tickets for the multi-agent RAG development system.

## Directory Structure

```
tickets/
├── aperti/          # Open tickets (OPEN, IN_PROGRESS, BLOCKED, TESTING)
├── chiusi/          # Closed tickets (CLOSED, VERIFIED)
└── README.md        # This file
```

## Ticket Format

### Filename Convention
```
[YYYY-MM-DD]-[AGENT]-[NUMBER]-[PRIORITY].md
```

**Examples:**
- `2025-09-30-BACKEND-001-CRITICAL.md`
- `2025-09-30-ENRICHMENT-003-HIGH.md`
- `2025-10-01-QA-012-MEDIUM.md`

### Components:
- **Date**: Creation date (YYYY-MM-DD)
- **Agent**: Target agent prefix (BACKEND, ENRICHMENT, RETRIEVAL, GENERATION, QA, DEVOPS, VERIFICATION)
- **Number**: Sequential number per agent (001, 002, ...)
- **Priority**: CRITICAL, HIGH, MEDIUM, LOW

## Ticket Template

```markdown
# [TICKET-ID] - Brief Title

**Created**: YYYY-MM-DD HH:MM:SS
**Agent**: [AGENT-NAME]
**Priority**: [CRITICAL|HIGH|MEDIUM|LOW]
**Status**: [OPEN|IN_PROGRESS|BLOCKED|TESTING|CLOSED]
**Estimated Effort**: [XS|S|M|L|XL]

---

## Description

Clear description of the work to be done.

## Context

Why is this needed? What problem does it solve?

## Acceptance Criteria

- [ ] Criterion 1
- [ ] Criterion 2
- [ ] Criterion 3

## Definition of Done

- [ ] Code executes without errors
- [ ] Tests pass (show pytest output)
- [ ] No regressions
- [ ] Type hints complete
- [ ] Diary updated
- [ ] Documentation updated
- [ ] Evidence attached

## Technical Details

### Affected Components
- `path/to/component1.py`
- `path/to/component2.py`

### Dependencies
- Ticket #XXX (if any)
- External dependency (if any)

### Test Commands
```bash
# Commands to verify completion
pytest tests/unit/test_xxx.py -v
```

## Implementation Notes

_Agent fills this during implementation_

## Test Evidence

_Agent attaches command outputs and results_

## Verification

**Verified By**: [AGENT-NAME]
**Verification Date**: YYYY-MM-DD
**Verification Notes**: Brief notes

---

## Status History

- YYYY-MM-DD HH:MM - OPEN (Created by CTO)
- YYYY-MM-DD HH:MM - IN_PROGRESS (Assigned to [AGENT])
- YYYY-MM-DD HH:MM - TESTING (Implementation complete, testing)
- YYYY-MM-DD HH:MM - CLOSED (Verified and approved)
```

## Ticket Lifecycle

### 1. Creation (CTO Only)
- CTO creates ticket in `aperti/`
- Sets priority and assigns to agent
- Defines acceptance criteria

### 2. Assignment
- Agent sees ticket in `aperti/`
- Agent updates AGENT_WORKSPACE.yaml
- Agent sets status to IN_PROGRESS
- Agent updates diary

### 3. Implementation
- Agent works on ticket
- Agent updates ticket with progress
- Agent runs tests continuously
- Agent follows Definition of Done

### 4. Testing
- Agent sets status to TESTING
- Agent runs full test suite
- Agent attaches evidence
- Agent updates ticket with results

### 5. Verification (Verification-Agent)
- Verification-Agent reviews work
- Runs E2E validation
- Checks Definition of Done
- Approves or rejects

### 6. Closure
- CTO moves ticket to `chiusi/`
- Agent updates AGENT_WORKSPACE.yaml
- Agent clears file locks
- Agent updates diary

## Priority Levels

### CRITICAL
- System is broken
- Blocking all work
- Immediate fix required
- Response time: < 1 hour

### HIGH
- Important feature
- Blocking some work
- Fix required soon
- Response time: < 4 hours

### MEDIUM
- Normal priority work
- Not blocking
- Planned work
- Response time: < 1 day

### LOW
- Nice to have
- Non-urgent
- Can be deferred
- Response time: < 1 week

## Effort Estimation

- **XS**: < 1 hour (small fix, typo)
- **S**: 1-4 hours (minor feature, bug fix)
- **M**: 4-8 hours (medium feature, refactoring)
- **L**: 1-2 days (major feature, complex fix)
- **XL**: 2+ days (architecture change, major refactoring)

## Status Values

- **OPEN**: Ticket created, not yet started
- **IN_PROGRESS**: Agent actively working
- **BLOCKED**: Work blocked by dependency
- **TESTING**: Implementation complete, testing in progress
- **CLOSED**: Work completed and verified

## Rules

1. **Only CTO creates tickets** - Agents NEVER create tickets
2. **One ticket per agent at a time** (unless CRITICAL)
3. **Maximum 3 concurrent tickets per agent**
4. **All tickets require verification** before closure
5. **Definition of Done is mandatory** - no exceptions
6. **Evidence is required** - screenshots, logs, outputs
7. **Update status frequently** - keep CTO informed

## Ticket Queries

### Find all open tickets
```bash
ls docs/governance/tickets/aperti/
```

### Find tickets by agent
```bash
ls docs/governance/tickets/aperti/*-BACKEND-*.md
```

### Find tickets by priority
```bash
ls docs/governance/tickets/aperti/*-CRITICAL.md
```

### Count open tickets
```bash
ls docs/governance/tickets/aperti/ | wc -l
```

## Example Ticket

See `docs/governance/tickets/EXAMPLE_TICKET.md` for a complete example (when created).

---

**Last Updated**: 2025-09-30
**Version**: 1.0
