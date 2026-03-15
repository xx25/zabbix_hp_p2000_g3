# HP MSA P2000 G3 Monitoring for Zabbix 7.x

Zabbix template and external script for monitoring HP MSA P2000 G3 (and compatible MSA series) storage systems via the built-in XML API.

## Features

- **Single API call** architecture — one master item collects all data, dependent items extract metrics via JSONPath preprocessing. No `zabbix_sender` needed.
- **Auto-discovery** (LLD) of controllers, virtual disks, volumes, physical disks, and sensors.
- **Metrics collected:**
  - System health
  - Controller IOPS, transfer rate, read/write operations, data read/written
  - Virtual disk health, status, IOPS, transfer rate
  - Volume health, IOPS, transfer rate
  - Physical disk health and status (per drive)
  - Sensor status and values (temperatures, voltages, currents, capacitor charge)
- **Triggers** for system/controller/vdisk/volume/disk health degradation and sensor alerts.
- **Graph prototypes** for controller, vdisk, and volume IOPS and transfer rates.

## Requirements

- Zabbix Server/Proxy 7.0+ (tested on 7.4)
- Python 3.6+ on the Zabbix server (no external packages required)
- Network access from Zabbix server to the HP MSA management interface (HTTPS, port 443)
- A user account on the HP MSA with API access

## Installation

1. **Copy the script** to the Zabbix external scripts directory:

   ```bash
   cp hp_msa.py /usr/lib/zabbix/externalscripts/
   chmod +x /usr/lib/zabbix/externalscripts/hp_msa.py
   ```

2. **Import the template** into Zabbix:

   Go to *Configuration > Templates > Import* and upload `template_hp_msa_p2000_g3.yaml`.

3. **Create a host** for your storage:

   - Set the host interface IP to the MSA management IP address.
   - Link the **HP MSA P2000 G3** template.
   - Set the host-level macros:
     - `{$MSA_USER}` — your MSA API username
     - `{$MSA_PASSWORD}` — your MSA API password

4. **Adjust timeout** if needed:

   The script makes ~10 sequential API calls and typically takes 8–10 seconds. Ensure the Zabbix server `Timeout` setting (or the item-level timeout) is at least 15 seconds. The template sets a 30-second item timeout by default.

## Template Macros

| Macro | Default | Description |
|-------|---------|-------------|
| `{$MSA_USER}` | `manage` | HP MSA API username |
| `{$MSA_PASSWORD}` | `!manage` | HP MSA API password |

Override these at the host level with your actual credentials.

## How It Works

```
hp_msa.py <hostname> <username> <password>
```

The script connects to the HP MSA XML API over HTTPS, authenticates using MD5 hash-based session login, queries all endpoints, and returns a single JSON object containing system info, component inventory, and performance statistics. Zabbix dependent items and LLD rules extract individual metrics using JSONPath preprocessing.

### API Endpoints Used

| Endpoint | Data |
|----------|------|
| `/api/login/<md5hash>` | Session authentication |
| `/api/show/system` | System name, health, serial |
| `/api/show/controllers` | Controller inventory and health |
| `/api/show/vdisks` | Virtual disk inventory and health |
| `/api/show/volumes` | Volume inventory and health |
| `/api/show/disks` | Physical disk inventory and health |
| `/api/show/sensor-status` | Temperature, voltage, current sensors |
| `/api/show/controller-statistics` | Controller performance metrics |
| `/api/show/vdisk-statistics` | Virtual disk performance metrics |
| `/api/show/volume-statistics` | Volume performance metrics |
| `/api/exit` | Session logout |

## Discovery Rules

| Rule | Discovered Entities | Item Prototypes |
|------|-------------------|-----------------|
| Controller discovery | Controllers (A, B) | Health, status, IOPS, transfer rate, reads, writes, data read/written |
| Virtual disk discovery | Vdisks | Health, status, IOPS, transfer rate |
| Volume discovery | Volumes | Health, IOPS, transfer rate |
| Disk discovery | Physical drives | Health, status |
| Sensor discovery | Temp/voltage/current sensors | Status, value, numeric value |

## Legacy Version

The `legacy/` directory contains the original Perl-based implementation by Emir Imamagic (2012) for Zabbix 2.x–3.x. It is kept for reference but is no longer maintained.

## License

Apache License 2.0 — see [LICENSE](LICENSE).

## Credits

- Original Perl script by Emir Imamagic ([Zabbix Forums thread](https://www.zabbix.com/forum/showthread.php?t=26572))
- Python rewrite and Zabbix 7.x template by dp
