## Error Codes Reference

### Hardware Errors (HW-xxx)
| Code   | Description                        | Severity | Action                              |
|--------|------------------------------------|----------|-------------------------------------|
| HW-001 | Overcurrent protection triggered   | Critical | Disconnect, inspect wiring, reset   |
| HW-002 | Ground fault detected              | Critical | Disable station, dispatch technician|
| HW-003 | Connector temperature exceeded     | High     | Reduce power output, inspect cable  |
| HW-004 | Ventilation fan failure            | Medium   | Schedule maintenance, monitor temps |
| HW-005 | Display module unresponsive        | Low      | Remote restart, firmware check      |

### Communication Errors (COM-xxx)
| Code    | Description                       | Severity | Action                              |
|---------|-----------------------------------|----------|-------------------------------------|
| COM-001 | OCPP backend connection lost      | High     | Check network, verify backend URL   |
| COM-002 | RFID reader timeout               | Medium   | Restart reader module, check antenna|
| COM-003 | Payment terminal offline          | High     | Restart terminal, check SIM card    |
| COM-004 | Firmware update failed            | Medium   | Retry update, verify file integrity |

### Software Errors (SW-xxx)
| Code   | Description                        | Severity | Action                              |
|--------|------------------------------------|----------|-------------------------------------|
| SW-001 | Session state mismatch             | Medium   | Force-end session, restart service  |
| SW-002 | Metering data inconsistency        | High     | Recalibrate meter, log for audit    |
| SW-003 | Authorization service timeout      | High     | Failover to offline whitelist       |
| SW-004 | Scheduled task execution failure   | Low      | Check cron config, verify resources |
