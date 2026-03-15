#!/usr/bin/env python3
"""HP MSA P2000 G3 monitoring script for Zabbix 7.x.

Usage: hp_msa.py <hostname> <username> <password>

Returns all discovery and statistics data as a single JSON object.
Designed to be used as a Zabbix external check with dependent items.
"""

import hashlib
import json
import re
import ssl
import sys
import urllib.request


def api_login(host, username, password, ctx):
    md5hash = hashlib.md5(f"{username}_{password}".encode()).hexdigest()
    url = f"https://{host}/api/login/{md5hash}"
    req = urllib.request.Request(url)
    req.add_header("dataType", "api")
    resp = urllib.request.urlopen(req, context=ctx, timeout=30)
    root = _parse_xml(resp.read().decode())
    for obj in root:
        if obj["name"] == "status":
            props = {p["name"]: p["text"] for p in obj["properties"]}
            if props.get("return-code") == "1":
                return props["response"]
            raise RuntimeError(f"Login failed: {props.get('response', 'unknown error')}")
    raise RuntimeError("Unexpected login response")


def api_get(host, endpoint, session_key, ctx):
    url = f"https://{host}/api/{endpoint}"
    req = urllib.request.Request(url)
    req.add_header("sessionKey", session_key)
    req.add_header("dataType", "api")
    resp = urllib.request.urlopen(req, context=ctx, timeout=30)
    return _parse_xml(resp.read().decode())


def api_logout(host, session_key, ctx):
    try:
        url = f"https://{host}/api/exit"
        req = urllib.request.Request(url)
        req.add_header("sessionKey", session_key)
        req.add_header("dataType", "api")
        urllib.request.urlopen(req, context=ctx, timeout=10)
    except Exception:
        pass


def _parse_xml(xml_text):
    """Minimal XML parser for HP MSA API responses - no external dependencies."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text)
    objects = []
    for obj in root.findall("OBJECT"):
        o = {"name": obj.get("name"), "properties": []}
        for prop in obj.findall("PROPERTY"):
            o["properties"].append({
                "name": prop.get("name"),
                "text": (prop.text or "").strip(),
            })
        objects.append(o)
    return objects


def _props_dict(obj):
    return {p["name"]: p["text"] for p in obj["properties"]}


def collect_system(host, sk, ctx):
    objects = api_get(host, "show/system", sk, ctx)
    for obj in objects:
        if obj["name"] == "system-information":
            p = _props_dict(obj)
            return {
                "name": p.get("system-name", ""),
                "health": p.get("health", ""),
                "health_numeric": p.get("health-numeric", ""),
                "product_id": p.get("product-id", ""),
                "serial": p.get("midplane-serial-number", ""),
            }
    return {}


def collect_controllers(host, sk, ctx):
    result = []
    for obj in api_get(host, "show/controllers", sk, ctx):
        if obj["name"] == "controllers":
            p = _props_dict(obj)
            result.append({
                "id": p.get("durable-id", ""),
                "controller_id": p.get("controller-id", ""),
                "serial": p.get("serial-number", ""),
                "status": p.get("status", ""),
                "status_numeric": p.get("status-numeric", ""),
                "health": p.get("health", ""),
                "health_numeric": p.get("health-numeric", ""),
                "disks": p.get("disks", ""),
                "vdisks": p.get("virtual-disks", ""),
                "cache_mb": p.get("cache-memory-size", ""),
                "ip": p.get("ip-address", ""),
            })
    return result


def collect_vdisks(host, sk, ctx):
    result = []
    for obj in api_get(host, "show/vdisks", sk, ctx):
        if obj["name"] == "virtual-disk":
            p = _props_dict(obj)
            result.append({
                "name": p.get("name", ""),
                "status": p.get("status", ""),
                "status_numeric": p.get("status-numeric", ""),
                "health": p.get("health", ""),
                "health_numeric": p.get("health-numeric", ""),
                "raidtype": p.get("raidtype", ""),
                "size_numeric": p.get("size-numeric", ""),
                "freespace_numeric": p.get("freespace-numeric", ""),
                "owner": p.get("owner", ""),
            })
    return result


def collect_volumes(host, sk, ctx):
    result = []
    for obj in api_get(host, "show/volumes", sk, ctx):
        if obj["name"] == "volume":
            p = _props_dict(obj)
            result.append({
                "name": p.get("volume-name", ""),
                "health": p.get("health", ""),
                "health_numeric": p.get("health-numeric", ""),
                "size_numeric": p.get("size-numeric", ""),
                "owner": p.get("owner", ""),
                "raidtype": p.get("raidtype", ""),
            })
    return result


def collect_disks(host, sk, ctx):
    result = []
    for obj in api_get(host, "show/disks", sk, ctx):
        if obj["name"] == "drive":
            p = _props_dict(obj)
            result.append({
                "id": p.get("durable-id", ""),
                "location": p.get("location", ""),
                "serial": p.get("serial-number", ""),
                "status": p.get("status", ""),
                "status_numeric": p.get("status-numeric", ""),
                "health": p.get("health", ""),
                "health_numeric": p.get("health-numeric", ""),
                "size_numeric": p.get("size-numeric", ""),
                "model": p.get("model", ""),
                "rpm": p.get("rpm", ""),
                "temperature_numeric": p.get("temperature-numeric", ""),
            })
    return result


def collect_sensors(host, sk, ctx):
    result = []
    for obj in api_get(host, "show/sensor-status", sk, ctx):
        if obj["name"] == "sensor":
            p = _props_dict(obj)
            raw_value = p.get("value", "")
            numeric = re.sub(r"[^\d.\-]", "", raw_value)
            result.append({
                "id": p.get("durable-id", ""),
                "name": p.get("sensor-name", ""),
                "status": p.get("status", ""),
                "status_numeric": p.get("status-numeric", ""),
                "value": raw_value,
                "value_numeric": numeric,
                "sensor_type": p.get("sensor-type", ""),
                "sensor_type_name": p.get("sensor-type-name", ""),
            })
    return result


def collect_stats(host, sk, ctx, endpoint, obj_name, id_field, lowercase_id=False):
    result = []
    for obj in api_get(host, endpoint, sk, ctx):
        if obj["name"] == obj_name:
            p = _props_dict(obj)
            raw_id = p.get(id_field, "")
            result.append({
                "id": raw_id.lower() if lowercase_id else raw_id,
                "iops": int(p.get("iops", "0")),
                "bytes_per_second": int(p.get("bytes-per-second-numeric", "0")),
                "reads": int(p.get("number-of-reads", "0")),
                "writes": int(p.get("number-of-writes", "0")),
                "data_read": int(p.get("data-read-numeric", "0")),
                "data_written": int(p.get("data-written-numeric", "0")),
            })
    return result


def main():
    if len(sys.argv) != 4:
        print(json.dumps({"error": "Usage: hp_msa.py <hostname> <username> <password>"}))
        sys.exit(1)

    host, username, password = sys.argv[1], sys.argv[2], sys.argv[3]

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    try:
        sk = api_login(host, username, password, ctx)
    except Exception as e:
        print(json.dumps({"error": f"Login failed: {e}"}))
        sys.exit(1)

    try:
        data = {
            "system": collect_system(host, sk, ctx),
            "controllers": collect_controllers(host, sk, ctx),
            "vdisks": collect_vdisks(host, sk, ctx),
            "volumes": collect_volumes(host, sk, ctx),
            "disks": collect_disks(host, sk, ctx),
            "sensors": collect_sensors(host, sk, ctx),
            "controller_stats": collect_stats(host, sk, ctx,
                "show/controller-statistics", "controller-statistics", "durable-id", lowercase_id=True),
            "vdisk_stats": collect_stats(host, sk, ctx,
                "show/vdisk-statistics", "vdisk-statistics", "name"),
            "volume_stats": collect_stats(host, sk, ctx,
                "show/volume-statistics", "volume-statistics", "volume-name"),
        }
        print(json.dumps(data))
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)
    finally:
        api_logout(host, sk, ctx)


if __name__ == "__main__":
    main()
