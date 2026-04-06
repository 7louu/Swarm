## Troubleshooting Guide

### Common Issues

#### Charging Station Not Responding
- Verify power supply connection and circuit breaker status
- Check network connectivity (Ethernet/4G fallback)
- Restart the station via the management dashboard
- If unresponsive after restart, escalate to field support

#### Connector Locking Failures
- Inspect the connector for physical damage or debris
- Verify the vehicle's charge port is compatible (Type 2 / CCS / CHAdeMO)
- Attempt a soft reset of the station's connector module
- Log the incident with station ID and connector type

#### Payment Processing Errors
- Confirm the station is registered in the billing platform
- Check RFID card validity and account balance
- Verify network connectivity for OCPP backend communication
- If recurring, check gateway certificate expiration

### Diagnostic Commands
- `GET /api/v1/stations/{id}/status` -- returns real-time station health
- `POST /api/v1/stations/{id}/restart` -- triggers remote soft restart
- `GET /api/v1/stations/{id}/logs?last=100` -- retrieves recent event logs
