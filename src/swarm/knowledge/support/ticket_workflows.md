## Ticket Workflows

### Ticket Priority Levels

| Priority | Response SLA | Resolution SLA | Criteria |
|----------|-------------|----------------|----------|
| Critical | 15 minutes  | 4 hours        | Station offline, safety concern, fleet blocked |
| High     | 1 hour      | 8 hours        | Degraded performance, intermittent failures |
| Medium   | 4 hours     | 24 hours       | Non-blocking issues, configuration requests |
| Low      | 24 hours    | 72 hours       | Feature requests, cosmetic issues, documentation |

### Escalation Path
1. **Level 1 (AI Agent)** -- Automated diagnostics, knowledge base lookup, guided troubleshooting
2. **Level 2 (Support Engineer)** -- Remote access, firmware updates, backend configuration
3. **Level 3 (Field Technician)** -- On-site hardware repair, component replacement
4. **Level 4 (Engineering)** -- Firmware bugs, design defects, manufacturer coordination

### Ticket Lifecycle
1. **Created** -- Ticket logged with initial classification
2. **Triaged** -- Priority assigned, routed to appropriate queue
3. **In Progress** -- Assigned to agent/technician, actively worked on
4. **Pending Customer** -- Awaiting additional information from customer
5. **Resolved** -- Fix applied and confirmed
6. **Closed** -- Customer confirmed resolution or auto-closed after 7 days
