import json, time, random, os
from datetime import datetime, timezone
from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
TOPIC        = os.getenv("KAFKA_TOPIC",  "ravens-telemetry")
INTERVAL_SEC = 2

TEAMS = [
    {"team": "Arizona Cardinals", "player": "Trey McBride", "stadium": "State Farm Stadium"},
    {"team": "Atlanta Falcons", "player": "Bijan Robinson", "stadium": "Mercedes-Benz Stadium"},
    {"team": "Baltimore Ravens", "player": "Lamar Jackson", "stadium": "M&T Bank Stadium"},
    {"team": "Buffalo Bills", "player": "Josh Allen", "stadium": "Highmark Stadium"},
    {"team": "Carolina Panthers", "player": "Bryce Young", "stadium": "Bank of America Stadium"},
    {"team": "Chicago Bears", "player": "Caleb Williams", "stadium": "Soldier Field"},
    {"team": "Cincinnati Bengals", "player": "Joe Burrow", "stadium": "Paycor Stadium"},
    {"team": "Cleveland Browns", "player": "Myles Garrett", "stadium": "Cleveland Browns Stadium"},
    {"team": "Dallas Cowboys", "player": "Ceedee Lamb", "stadium": "AT&T Stadium"},
    {"team": "Denver Broncos", "player": "Patrick Surtain II", "stadium": "Empower Field at Mile High"},
    {"team": "Detroit Lions", "player": "Amon-Ra St. Brown", "stadium": "Ford Field"},
    {"team": "Green Bay Packers", "player": "Jordan Love", "stadium": "Lambeau Field"},
    {"team": "Houston Texans", "player": "C.J. Stroud", "stadium": "NRG Stadium"},
    {"team": "Indianapolis Colts", "player": "Jonathan Taylor", "stadium": "Lucas Oil Stadium"},
    {"team": "Jacksonville Jaguars", "player": "Trevor Lawrence", "stadium": "EverBank Stadium"},
    {"team": "Kansas City Chiefs", "player": "Patrick Mahomes", "stadium": "Arrowhead Stadium"},
    {"team": "Las Vegas Raiders", "player": "Maxx Crosby", "stadium": "Allegiant Stadium"},
    {"team": "Los Angeles Chargers", "player": "Justin Herbert", "stadium": "SoFi Stadium"},
    {"team": "Los Angeles Rams", "player": "Matthew Stafford", "stadium": "SoFi Stadium"},
    {"team": "Miami Dolphins", "player": "De'Von Achane", "stadium": "Hard Rock Stadium"},
    {"team": "Minnesota Vikings", "player": "Justin Jefferson", "stadium": "U.S. Bank Stadium"},
    {"team": "New England Patriots", "player": "Drake Maye", "stadium": "Gillette Stadium"},
    {"team": "New Orleans Saints", "player": "Alvin Kamara", "stadium": "Caesars Superdome"},
    {"team": "New York Giants", "player": "Jaxson Dart", "stadium": "MetLife Stadium"},
    {"team": "New York Jets", "player": "Breece Hall", "stadium": "MetLife Stadium"},
    {"team": "Philadelphia Eagles", "player": "Jalen Hurts", "stadium": "Lincoln Financial Field"},
    {"team": "Pittsburgh Steelers", "player": "T.J. Watt", "stadium": "Acrisure Stadium"},
    {"team": "San Francisco 49ers", "player": "Christian McCaffrey", "stadium": "Levi's Stadium"},
    {"team": "Seattle Seahawks", "player": "Jaxon Smith-njigba", "stadium": "Lumen Field"},
    {"team": "Tampa Bay Buccaneers", "player": "Chris Godwin", "stadium": "Raymond James Stadium"},
    {"team": "Tennessee Titans", "player": "Jeffery Simmons", "stadium": "Nissan Stadium"},
    {"team": "Washington Commanders", "player": "Jayden Daniels", "stadium": "Commanders Field"}
]

REGIONS = ["North America", "Latin America", "Europe", "Asia"]

def generate_event(franchise: dict, region: str) -> dict:
    return {
        "team": franchise["team"],
        "player": franchise["player"],
        "stadium": franchise["stadium"],
        "region": region,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "noise_db": round(random.uniform(90.0, 125.0), 1),
        "jersey_sales": random.randint(0, 15),
        "mentions": random.randint(10, 500)
    }

def connect() -> KafkaProducer:
    while True:
        try:
            p = KafkaProducer(
                bootstrap_servers=KAFKA_BROKER,
                value_serializer=lambda v: json.dumps(v).encode(),
                key_serializer=lambda k: k.encode(),
                acks="all", retries=3,
            )
            print(f"[PRODUCER] Conectado exitosamente a {KAFKA_BROKER}")
            return p
        except NoBrokersAvailable:
            time.sleep(5)

def main():
    producer = connect()
    print(f"[PRODUCER] Transmitiendo a '{TOPIC}'...\n")
    while True:
        for franchise in TEAMS:
            for region in REGIONS:
                event = generate_event(franchise, region)
                producer.send(TOPIC, key=franchise["team"], value=event)
        producer.flush()
        print(f"  → Batch de datos globales (32 equipos) enviado a Kafka")
        time.sleep(INTERVAL_SEC)

if __name__ == "__main__":
    main()