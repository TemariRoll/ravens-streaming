import json, os, time
from datetime import datetime, timezone
from kafka import KafkaConsumer
from kafka.errors import NoBrokersAvailable
from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

KAFKA_BROKER  = os.getenv("KAFKA_BROKER",  "kafka:9092")
TOPIC         = os.getenv("KAFKA_TOPIC",   "ravens-telemetry")
INFLUX_URL    = os.getenv("INFLUX_URL",    "http://influxdb:8086")
INFLUX_TOKEN  = os.getenv("INFLUX_TOKEN",  "ravens-super-secret-token")
INFLUX_ORG    = os.getenv("INFLUX_ORG",    "ravens-analytics")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "gameday-stats")

def validate(event: dict) -> bool:
    required = ["team", "region", "noise_db", "jersey_sales"]
    return all(k in event for k in required)

def transform(event: dict) -> dict:
    if event["noise_db"] > 115.0:
        event["noise_alert"] = "EXTREMO"
    else:
        event["noise_alert"] = "Seguro"
    return event

def to_influx_point(event: dict) -> Point:
    return (
        Point("nfl_global_stats")
        .tag("team",      event["team"])
        .tag("player",    event["player"])
        .tag("stadium",   event["stadium"])
        .tag("region",    event["region"])
        .tag("alert",     event["noise_alert"])
        .field("noise_db", float(event["noise_db"]))
        .field("sales",    int(event["jersey_sales"]))
        .field("mentions", int(event["mentions"]))
        .time(datetime.now(timezone.utc), WritePrecision.NS)
    )

def connect_kafka():
    while True:
        try:
            return KafkaConsumer(TOPIC, bootstrap_servers=KAFKA_BROKER, value_deserializer=lambda m: json.loads(m.decode()), group_id="nfl-etl", auto_offset_reset="latest")
        except NoBrokersAvailable:
            time.sleep(5)

def connect_influx():
    while True:
        try:
            client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
            client.ping()
            return client.write_api(write_options=SYNCHRONOUS)
        except Exception:
            time.sleep(5)

def main():
    consumer  = connect_kafka()
    write_api = connect_influx()
    print("[CONSUMER] ETL de NFL iniciado...")
    for msg in consumer:
        event = msg.value
        if validate(event):
            event = transform(event)
            write_api.write(INFLUX_BUCKET, INFLUX_ORG, to_influx_point(event))
            if event["noise_alert"] == "EXTREMO":
                print(f"ALERTA: {event['stadium']} superó límite de ruido ({event['noise_db']} dB)")

if __name__ == "__main__":
    main()