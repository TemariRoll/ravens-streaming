# NFL Global Analytics Pipeline & Stadium Operations

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Kafka](https://img.shields.io/badge/Apache_Kafka-Streaming-black)
![InfluxDB](https://img.shields.io/badge/InfluxDB-Time_Series-22ADF6)
![Dash](https://img.shields.io/badge/Plotly_Dash-Dashboard-green)

An *end-to-end* Data pipeline designed to process real-time telemetry and business operations for all 32 NFL teams. The system simulates, ingests, transforms, and visualizes global data, implementing validation rules (ETL) to prevent hearing damage in stadiums.


## System Architecture

The project is fully orchestrated through containers and is divided into 4 main microservices:

1. **Producer (Data Source):** A Python script that generates simulated telemetry for all 32 NFL franchises across 4 global regions. It pushes data to Kafka every 2 seconds.
2. **Message Broker:** Apache Kafka and Zookeeper manage the real-time transmission of events under the `ravens-telemetry` topic.
3. **Consumer & ETL:** A processing engine that subscribes to Kafka, validates the data schema, and injects a business rule: **If stadium decibels exceed 115 dB, an EXTREME level alert is issued.** The clean, transformed data is then loaded into InfluxDB.
4. **Operations Dashboard:** A graphical interface built with Plotly and Dash that queries InfluxDB and displays real-time analytics (social mentions, jersey sales, and acoustic monitoring).


## Data Schema (JSON)

Every event generated and processed through the Kafka network follows this anatomy:

```json
{
  "team": "Baltimore Ravens",
  "player": "Lamar Jackson",
  "stadium": "M&T Bank Stadium",
  "region": "Latin America",
  "timestamp": "2026-04-22T14:00:00Z",
  "noise_db": 118.5,
  "jersey_sales": 12,
  "mentions": 450
}